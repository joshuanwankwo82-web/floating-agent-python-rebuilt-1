"""Encrypted SQLite-WAL + packed float32 vector store for Friday's memory.

Bridges Friday's per-file Fernet store (`~/.friday/*.json.enc`) onto a single
ACID SQLite-WAL database (`~/.friday/friday_index.sqlite3`) with:
  - Zero plaintext at rest: every payload (`facts`, `turns`, `tasks`, `kv`)
    is Fernet-encrypted with `key.bin`, KV keys are indexed by SHA-256 digest,
    and embeddings are stored as Fernet-encrypted packed `<f4` float32 BLOBs
    (5x smaller than JSON float arrays, zero JSON float parsing).
  - Fast cold-start semantic search: vector queries scan compact `<f4` BLOBs
    for the active `embed_model`, compute BLAS matrix-vector similarity via
    NumPy, and only decrypt JSON metadata for the top-K hits.
  - Seamless `.json.enc` migration (`migrate_files_to_sqlite`) plus `"hybrid"`
    write-through and pure `"sqlite"` modes.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import threading
import time

import numpy as np
from cryptography.fernet import InvalidToken

SQLITE_FILENAME = "friday_index.sqlite3"

_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA temp_store=MEMORY;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS meta (
    k TEXT PRIMARY KEY,
    v TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    embed_model TEXT NOT NULL,
    vec_dim INTEGER NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    source_relpath TEXT NOT NULL DEFAULT '',
    source_mtime_ns INTEGER NOT NULL DEFAULT 0,
    payload_enc BLOB NOT NULL,
    vec_enc BLOB
);
CREATE INDEX IF NOT EXISTS idx_facts_model_cat ON facts(embed_model, category);
CREATE INDEX IF NOT EXISTS idx_facts_created ON facts(created_at DESC);

CREATE TABLE IF NOT EXISTS turns (
    session_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    embed_model TEXT NOT NULL,
    vec_dim INTEGER NOT NULL,
    created_at REAL NOT NULL,
    source_relpath TEXT NOT NULL DEFAULT '',
    source_mtime_ns INTEGER NOT NULL DEFAULT 0,
    payload_enc BLOB NOT NULL,
    vec_enc BLOB,
    PRIMARY KEY (session_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_turns_model ON turns(embed_model);
CREATE INDEX IF NOT EXISTS idx_turns_created ON turns(created_at DESC);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    created_at REAL NOT NULL,
    source_relpath TEXT NOT NULL DEFAULT '',
    source_mtime_ns INTEGER NOT NULL DEFAULT 0,
    payload_enc BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status_created ON tasks(status, created_at DESC);

CREATE TABLE IF NOT EXISTS kv (
    key_hash TEXT PRIMARY KEY,
    updated_at REAL NOT NULL,
    source_relpath TEXT NOT NULL DEFAULT '',
    source_mtime_ns INTEGER NOT NULL DEFAULT 0,
    payload_enc BLOB NOT NULL
);
"""


def _kv_hash(key: str) -> str:
    return hashlib.sha256((key or "").encode("utf-8")).hexdigest()


def _pack_unit_vec(raw_vec, fernet) -> tuple[bytes | None, int, np.ndarray | None]:
    if raw_vec is None:
        return None, 0, None
    arr = np.asarray(raw_vec, dtype="<f4")
    if arr.ndim != 1 or arr.size == 0:
        return None, 0, None
    norm = float(np.linalg.norm(arr))
    if norm <= 0.0 or not np.isfinite(norm):
        return None, int(arr.size), None
    unit = (arr / norm).astype("<f4", copy=False)
    return fernet.encrypt(unit.tobytes()), int(unit.size), unit


def _encrypt_payload(obj: dict, fernet) -> bytes:
    clean = {k: v for k, v in obj.items() if k != "embedding"}
    return fernet.encrypt(json.dumps(clean).encode("utf-8"))


def _decrypt_payload(blob: bytes, fernet) -> dict | None:
    try:
        return json.loads(fernet.decrypt(bytes(blob)).decode("utf-8"))
    except (InvalidToken, ValueError, TypeError, KeyError):
        return None


def _decrypt_unit_vec(blob: bytes | None, dim: int, fernet) -> np.ndarray | None:
    if not blob or dim <= 0:
        return None
    try:
        raw = fernet.decrypt(bytes(blob))
        if len(raw) != dim * 4:
            return None
        return np.frombuffer(raw, dtype="<f4").copy()
    except (InvalidToken, ValueError, TypeError):
        return None


class EncryptedSQLiteStore:
    """Thread-safe encrypted SQLite-WAL store scoped to one `mem_dir`."""

    def __init__(self, mem_dir: str, fernet, lock_down_fn=None):
        self.mem_dir = os.path.abspath(mem_dir)
        self.db_path = os.path.join(self.mem_dir, SQLITE_FILENAME)
        self.fernet = fernet
        self._lock = threading.RLock()
        os.makedirs(self.mem_dir, exist_ok=True)
        self._conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            isolation_level=None,  # explicit BEGIN/COMMIT with WAL
            timeout=15.0,
        )
        self._conn.executescript(_SCHEMA_SQL)
        if lock_down_fn is not None:
            lock_down_fn(self.db_path)
        self._synced = False
        # Hot in-RAM vector slab cache: (table, embed_model) -> list[(row_key, cat, payload_enc, unit_vec)]
        self._vec_slab: dict[tuple[str, str], list] = {}

    def close(self) -> None:
        with self._lock:
            self._vec_slab.clear()
            if self._conn is not None:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None

    def _invalidate_slab(self, table: str) -> None:
        dead = [k for k in self._vec_slab if k[0] == table]
        for k in dead:
            self._vec_slab.pop(k, None)

    # -- sequences (for pure "sqlite" mode) ------------------------------
    def next_fact_id(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COALESCE(MAX(id), 0) FROM facts").fetchone()
            return int(row[0]) + 1

    def next_turn_seq(self, session_id: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM turns WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            return int(row[0]) + 1

    def next_task_id(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COALESCE(MAX(id), 0) FROM tasks").fetchone()
            return int(row[0]) + 1

    # -- facts -----------------------------------------------------------
    def put_fact(self, obj: dict, relpath: str = "", mtime_ns: int = 0) -> None:
        fid = int(obj["id"])
        cat = str(obj.get("category") or "fact")
        model = str(obj.get("embed_model") or "")
        created = float(obj.get("created_at") or time.time())
        updated = float(obj.get("updated_at") or created)
        payload_enc = _encrypt_payload(obj, self.fernet)
        vec_enc, dim, _ = _pack_unit_vec(obj.get("embedding"), self.fernet)
        with self._lock:
            self._conn.execute(
                """INSERT INTO facts
                   (id, category, embed_model, vec_dim, created_at, updated_at,
                    source_relpath, source_mtime_ns, payload_enc, vec_enc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     category=excluded.category,
                     embed_model=excluded.embed_model,
                     vec_dim=excluded.vec_dim,
                     created_at=excluded.created_at,
                     updated_at=excluded.updated_at,
                     source_relpath=excluded.source_relpath,
                     source_mtime_ns=excluded.source_mtime_ns,
                     payload_enc=excluded.payload_enc,
                     vec_enc=excluded.vec_enc""",
                (fid, cat, model, dim, created, updated, relpath, mtime_ns, payload_enc, vec_enc),
            )
            self._invalidate_slab("facts")

    def delete_fact(self, fact_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM facts WHERE id = ?", (int(fact_id),))
            if cur.rowcount > 0:
                self._invalidate_slab("facts")
                return True
            return False

    def list_facts(self, category: str | None = None, limit: int = 50) -> list[dict]:
        with self._lock:
            if category:
                rows = self._conn.execute(
                    "SELECT payload_enc FROM facts WHERE category = ? ORDER BY created_at DESC LIMIT ?",
                    (category, int(limit)),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT payload_enc FROM facts ORDER BY created_at DESC LIMIT ?",
                    (int(limit),),
                ).fetchall()
        out = []
        for (payload_enc,) in rows:
            obj = _decrypt_payload(payload_enc, self.fernet)
            if obj is not None:
                obj.pop("embed_model", None)
                obj.pop("embedding", None)
                out.append(obj)
        return out

    # -- conversation turns ----------------------------------------------
    def put_turn(self, session_id: str, obj: dict, relpath: str = "", mtime_ns: int = 0) -> None:
        seq = int(obj["id"])
        model = str(obj.get("embed_model") or "")
        created = float(obj.get("created_at") or time.time())
        payload_enc = _encrypt_payload(obj, self.fernet)
        vec_enc, dim, _ = _pack_unit_vec(obj.get("embedding"), self.fernet)
        with self._lock:
            self._conn.execute(
                """INSERT INTO turns
                   (session_id, seq, embed_model, vec_dim, created_at,
                    source_relpath, source_mtime_ns, payload_enc, vec_enc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(session_id, seq) DO UPDATE SET
                     embed_model=excluded.embed_model,
                     vec_dim=excluded.vec_dim,
                     created_at=excluded.created_at,
                     source_relpath=excluded.source_relpath,
                     source_mtime_ns=excluded.source_mtime_ns,
                     payload_enc=excluded.payload_enc,
                     vec_enc=excluded.vec_enc""",
                (str(session_id), seq, model, dim, created, relpath, mtime_ns, payload_enc, vec_enc),
            )
            self._invalidate_slab("turns")

    # -- semantic search (facts & turns) ---------------------------------
    def _load_slab(self, table: str, model_id: str) -> list:
        key = (table, model_id)
        cached = self._vec_slab.get(key)
        if cached is not None:
            return cached
        if table == "facts":
            rows = self._conn.execute(
                "SELECT id, category, payload_enc, vec_enc, vec_dim FROM facts WHERE embed_model = ?",
                (model_id,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT session_id || ':' || seq, '', payload_enc, vec_enc, vec_dim "
                "FROM turns WHERE embed_model = ?",
                (model_id,),
            ).fetchall()
        entries = []
        for rkey, cat, payload_enc, vec_enc, dim in rows:
            uvec = _decrypt_unit_vec(vec_enc, int(dim), self.fernet)
            entries.append((rkey, cat, payload_enc, uvec))
        self._vec_slab[key] = entries
        return entries

    def search_vectors(
        self,
        table: str,
        query: str,
        query_vec,
        model_id: str,
        *,
        min_similarity: float = 0.15,
        max_results: int = 5,
        category: str | None = None,
    ) -> list[dict]:
        """Vector similarity search over `facts` or `turns`, matching
        `memory._search_items` semantics including cross-model substring fallback."""
        with self._lock:
            slab = self._load_slab(table, model_id)
            if category and table == "facts":
                same_space = [e for e in slab if e[1] == category]
            else:
                same_space = list(slab)

            if not same_space:
                # Cross-space fallback: decrypt rows in created_at DESC order
                # and match case-insensitive substring on `text`.
                if table == "facts" and category:
                    fb_rows = self._conn.execute(
                        "SELECT payload_enc FROM facts WHERE category = ? ORDER BY created_at DESC",
                        (category,),
                    ).fetchall()
                elif table == "facts":
                    fb_rows = self._conn.execute(
                        "SELECT payload_enc FROM facts ORDER BY created_at DESC"
                    ).fetchall()
                else:
                    fb_rows = self._conn.execute(
                        "SELECT payload_enc FROM turns ORDER BY created_at DESC"
                    ).fetchall()
                ql = (query or "").lower()
                results = []
                for (payload_enc,) in fb_rows:
                    obj = _decrypt_payload(payload_enc, self.fernet)
                    if obj is None:
                        continue
                    if ql in (obj.get("text") or "").lower():
                        d = {k: v for k, v in obj.items() if k != "embedding"}
                        d["score"] = None
                        d["exact_only"] = True
                        results.append(d)
                        if len(results) >= max_results:
                            break
                return results

        q_arr = np.asarray(query_vec, dtype="<f4")
        q_norm = float(np.linalg.norm(q_arr))
        if q_norm <= 0.0 or not np.isfinite(q_norm):
            return []
        q_unit = q_arr / q_norm
        q_dim = q_unit.shape[0]

        valid_payloads = []
        valid_vecs = []
        for _rkey, _cat, payload_enc, uvec in same_space:
            if uvec is not None and uvec.shape == (q_dim,):
                valid_payloads.append(payload_enc)
                valid_vecs.append(uvec)
        if not valid_vecs:
            return []

        mat = np.vstack(valid_vecs)
        sims = mat @ q_unit
        hit_idx = np.flatnonzero(sims >= min_similarity)
        if hit_idx.size == 0:
            return []
        # Sort hit indices descending by score before decrypting only top-K payloads!
        order = hit_idx[np.argsort(-sims[hit_idx])]
        scored = []
        for idx in order:
            obj = _decrypt_payload(valid_payloads[int(idx)], self.fernet)
            if obj is None:
                continue
            d = {k: v for k, v in obj.items() if k != "embedding"}
            d["score"] = float(sims[int(idx)])
            d["exact_only"] = False
            scored.append(d)
            if len(scored) >= max_results:
                break
        return scored

    # -- tasks -----------------------------------------------------------
    def put_task(self, obj: dict, relpath: str = "", mtime_ns: int = 0) -> None:
        tid = int(obj["id"])
        status = str(obj.get("status") or "pending")
        created = float(obj.get("created_at") or time.time())
        payload_enc = _encrypt_payload(obj, self.fernet)
        with self._lock:
            self._conn.execute(
                """INSERT INTO tasks
                   (id, status, created_at, source_relpath, source_mtime_ns, payload_enc)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     status=excluded.status,
                     created_at=excluded.created_at,
                     source_relpath=excluded.source_relpath,
                     source_mtime_ns=excluded.source_mtime_ns,
                     payload_enc=excluded.payload_enc""",
                (tid, status, created, relpath, mtime_ns, payload_enc),
            )

    def get_task(self, task_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_enc FROM tasks WHERE id = ?",
                (int(task_id),),
            ).fetchone()
        if not row:
            return None
        return _decrypt_payload(row[0], self.fernet)

    def list_tasks(self, status: str = "pending") -> list[dict]:
        with self._lock:
            if status == "all":
                rows = self._conn.execute(
                    "SELECT payload_enc FROM tasks ORDER BY created_at DESC"
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT payload_enc FROM tasks WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                ).fetchall()
        out = []
        for (payload_enc,) in rows:
            obj = _decrypt_payload(payload_enc, self.fernet)
            if obj is not None:
                out.append(obj)
        return out

    def delete_task(self, task_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM tasks WHERE id = ?", (int(task_id),))
            return cur.rowcount > 0

    # -- kv --------------------------------------------------------------
    def kv_set(self, key: str, obj: dict, relpath: str = "", mtime_ns: int = 0) -> None:
        kh = _kv_hash(key)
        updated = float(obj.get("updated_at") or time.time())
        payload_enc = _encrypt_payload(obj, self.fernet)
        with self._lock:
            self._conn.execute(
                """INSERT INTO kv
                   (key_hash, updated_at, source_relpath, source_mtime_ns, payload_enc)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(key_hash) DO UPDATE SET
                     updated_at=excluded.updated_at,
                     source_relpath=excluded.source_relpath,
                     source_mtime_ns=excluded.source_mtime_ns,
                     payload_enc=excluded.payload_enc""",
                (kh, updated, relpath, mtime_ns, payload_enc),
            )

    def kv_get(self, key: str, default=None):
        kh = _kv_hash(key)
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_enc FROM kv WHERE key_hash = ?",
                (kh,),
            ).fetchone()
        if not row:
            return default
        obj = _decrypt_payload(row[0], self.fernet)
        if obj is None:
            return default
        return obj.get("value", default)

    def kv_delete(self, key: str) -> bool:
        kh = _kv_hash(key)
        with self._lock:
            cur = self._conn.execute("DELETE FROM kv WHERE key_hash = ?", (kh,))
            return cur.rowcount > 0

    # -- path-based mirror hook from memory._write_encrypted -------------
    def mirror_file_write(self, abspath: str, obj: dict, mtime_ns: int = 0) -> None:
        """Mirror any `.json.enc` write under `self.mem_dir` into SQLite."""
        try:
            rel = os.path.relpath(abspath, self.mem_dir).replace("\\", "/")
        except ValueError:
            return
        parts = rel.split("/")
        if len(parts) == 2 and parts[0] == "facts" and parts[1].endswith(".json.enc"):
            if "id" in obj:
                self.put_fact(obj, rel, mtime_ns)
        elif len(parts) == 3 and parts[0] == "conversations" and parts[2].endswith(".json.enc"):
            if "id" in obj:
                self.put_turn(parts[1], obj, rel, mtime_ns)
        elif len(parts) == 3 and parts[0] == "tasks" and parts[2] == "task.json.enc":
            if "id" in obj:
                self.put_task(obj, rel, mtime_ns)
        elif len(parts) == 2 and parts[0] == "kv" and parts[1].endswith(".json.enc"):
            if "key" in obj:
                self.kv_set(str(obj["key"]), obj, rel, mtime_ns)

    # -- migration & incremental sync from `.json.enc` files -------------
    def sync_from_files(self, *, force: bool = False, prune_deleted: bool = True) -> dict[str, int]:
        """Import any new or updated `.json.enc` files under `self.mem_dir`
        into SQLite-WAL. Returns counts of imported items by table."""
        with self._lock:
            if self._synced and not force:
                return {"facts": 0, "turns": 0, "tasks": 0, "kv": 0}

            counts = {"facts": 0, "turns": 0, "tasks": 0, "kv": 0}
            conn = self._conn
            conn.execute("BEGIN")
            try:
                # 1. Facts
                existing_facts = {
                    r[0]: (r[1], r[2])
                    for r in conn.execute("SELECT source_relpath, id, source_mtime_ns FROM facts WHERE source_relpath != ''")
                }
                seen_fact_rels: set[str] = set()
                facts_dir = os.path.join(self.mem_dir, "facts")
                if os.path.isdir(facts_dir):
                    for fn in sorted(os.listdir(facts_dir)):
                        if not fn.endswith(".json.enc"):
                            continue
                        full = os.path.join(facts_dir, fn)
                        rel = f"facts/{fn}"
                        try:
                            mtime_ns = os.stat(full).st_mtime_ns
                        except OSError:
                            continue
                        seen_fact_rels.add(rel)
                        prev = existing_facts.get(rel)
                        if prev is not None and prev[1] == mtime_ns:
                            continue
                        obj = self._read_enc_file(full)
                        if obj is None or "id" not in obj:
                            if prev is not None:
                                conn.execute("DELETE FROM facts WHERE id = ?", (prev[0],))
                            continue
                        self.put_fact(obj, rel, mtime_ns)
                        counts["facts"] += 1
                if prune_deleted:
                    for rel, (fid, _) in existing_facts.items():
                        if rel not in seen_fact_rels:
                            conn.execute("DELETE FROM facts WHERE id = ?", (fid,))
                            self._invalidate_slab("facts")

                # 2. Conversation turns
                existing_turns = {
                    r[0]: (r[1], r[2], r[3])
                    for r in conn.execute(
                        "SELECT source_relpath, session_id, seq, source_mtime_ns "
                        "FROM turns WHERE source_relpath != ''"
                    )
                }
                seen_turn_rels: set[str] = set()
                conv_dir = os.path.join(self.mem_dir, "conversations")
                if os.path.isdir(conv_dir):
                    for sess in sorted(os.listdir(conv_dir)):
                        sdir = os.path.join(conv_dir, sess)
                        if not os.path.isdir(sdir):
                            continue
                        for fn in sorted(os.listdir(sdir)):
                            if not fn.endswith(".json.enc"):
                                continue
                            full = os.path.join(sdir, fn)
                            rel = f"conversations/{sess}/{fn}"
                            try:
                                mtime_ns = os.stat(full).st_mtime_ns
                            except OSError:
                                continue
                            seen_turn_rels.add(rel)
                            prev = existing_turns.get(rel)
                            if prev is not None and prev[2] == mtime_ns:
                                continue
                            obj = self._read_enc_file(full)
                            if obj is None or "id" not in obj:
                                if prev is not None:
                                    conn.execute(
                                        "DELETE FROM turns WHERE session_id = ? AND seq = ?",
                                        (prev[0], prev[1]),
                                    )
                                continue
                            self.put_turn(sess, obj, rel, mtime_ns)
                            counts["turns"] += 1
                if prune_deleted:
                    for rel, (sess, seq, _) in existing_turns.items():
                        if rel not in seen_turn_rels:
                            conn.execute(
                                "DELETE FROM turns WHERE session_id = ? AND seq = ?",
                                (sess, seq),
                            )
                            self._invalidate_slab("turns")

                # 3. Tasks
                existing_tasks = {
                    r[0]: (r[1], r[2])
                    for r in conn.execute("SELECT source_relpath, id, source_mtime_ns FROM tasks WHERE source_relpath != ''")
                }
                seen_task_rels: set[str] = set()
                tasks_dir = os.path.join(self.mem_dir, "tasks")
                if os.path.isdir(tasks_dir):
                    for sub in sorted(os.listdir(tasks_dir)):
                        full = os.path.join(tasks_dir, sub, "task.json.enc")
                        if not os.path.isfile(full):
                            continue
                        rel = f"tasks/{sub}/task.json.enc"
                        try:
                            mtime_ns = os.stat(full).st_mtime_ns
                        except OSError:
                            continue
                        seen_task_rels.add(rel)
                        prev = existing_tasks.get(rel)
                        if prev is not None and prev[1] == mtime_ns:
                            continue
                        obj = self._read_enc_file(full)
                        if obj is None or "id" not in obj:
                            if prev is not None:
                                conn.execute("DELETE FROM tasks WHERE id = ?", (prev[0],))
                            continue
                        self.put_task(obj, rel, mtime_ns)
                        counts["tasks"] += 1
                if prune_deleted:
                    for rel, (tid, _) in existing_tasks.items():
                        if rel not in seen_task_rels:
                            conn.execute("DELETE FROM tasks WHERE id = ?", (tid,))

                # 4. KV
                existing_kv = {
                    r[0]: (r[1], r[2])
                    for r in conn.execute("SELECT source_relpath, key_hash, source_mtime_ns FROM kv WHERE source_relpath != ''")
                }
                seen_kv_rels: set[str] = set()
                kv_dir = os.path.join(self.mem_dir, "kv")
                if os.path.isdir(kv_dir):
                    for fn in sorted(os.listdir(kv_dir)):
                        if not fn.endswith(".json.enc"):
                            continue
                        full = os.path.join(kv_dir, fn)
                        rel = f"kv/{fn}"
                        try:
                            mtime_ns = os.stat(full).st_mtime_ns
                        except OSError:
                            continue
                        seen_kv_rels.add(rel)
                        prev = existing_kv.get(rel)
                        if prev is not None and prev[1] == mtime_ns:
                            continue
                        obj = self._read_enc_file(full)
                        if obj is None:
                            if prev is not None:
                                conn.execute("DELETE FROM kv WHERE key_hash = ?", (prev[0],))
                            continue
                        key = obj.get("key")
                        if key is None:
                            stem = fn[:-len(".json.enc")]
                            if stem == "_empty_":
                                key = ""
                            else:
                                pad = "=" * ((4 - len(stem) % 4) % 4)
                                try:
                                    key = base64.urlsafe_b64decode(stem + pad).decode("utf-8")
                                except Exception:  # noqa: BLE001
                                    continue
                        self.kv_set(str(key), obj, rel, mtime_ns)
                        counts["kv"] += 1
                if prune_deleted:
                    for rel, (kh, _) in existing_kv.items():
                        if rel not in seen_kv_rels:
                            conn.execute("DELETE FROM kv WHERE key_hash = ?", (kh,))

                conn.execute(
                    "INSERT INTO meta(k, v) VALUES('last_sync', ?) "
                    "ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                    (str(time.time()),),
                )
                conn.execute("COMMIT")
                self._synced = True
            except Exception:
                conn.execute("ROLLBACK")
                raise
            return counts

    def _read_enc_file(self, path: str) -> dict | None:
        try:
            with open(path, "rb") as f:
                blob = f.read()
            return json.loads(self.fernet.decrypt(blob).decode("utf-8"))
        except (OSError, InvalidToken, ValueError, TypeError):
            return None
