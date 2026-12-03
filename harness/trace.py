"""JSONL trace per harness run: <memory dir>/traces/YYYY-MM-DD/<run>.jsonl

One line per event (run_start, model_call, tool_call, approval,
compaction, failover, budget_stop, run_end). Prompts and replies are NOT
stored -- only their sizes -- and secret-looking argument values are
masked. The newest MAX_TRACE_FILES files are kept.
Set FRIDAY_TRACE=0 to turn tracing off; FRIDAY_TRACE_DIR moves it.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid

MAX_TRACE_FILES = 300
_SECRET_KEY_RE = re.compile(r"pass|secret|token|api_?key|auth|cookie|credential", re.I)
_lock = threading.Lock()


def trace_root() -> str:
    override = os.environ.get("FRIDAY_TRACE_DIR")
    if override:
        return override
    try:
        import memory  # noqa: PLC0415
        base = memory.get_memory_dir()
    except Exception:  # noqa: BLE001
        base = os.environ.get("FRIDAY_MEMORY_PATH") or os.path.join(
            os.path.expanduser("~"), ".friday")
    return os.path.join(base, "traces")


def enabled() -> bool:
    return os.environ.get("FRIDAY_TRACE", "1").strip().lower() not in ("0", "false", "off", "no")


def redact(args):
    if isinstance(args, dict):
        return {k: ("***" if _SECRET_KEY_RE.search(str(k)) else redact(v))
                for k, v in args.items()}
    if isinstance(args, list):
        return [redact(v) for v in args]
    if isinstance(args, str) and len(args) > 400:
        return args[:400] + f"...(+{len(args) - 400} chars)"
    return args


class Trace:
    def __init__(self, surface: str = "chat"):
        self.run_id = time.strftime("%H%M%S") + "-" + uuid.uuid4().hex[:8]
        self.started = time.time()
        self.path = ""
        self._on = enabled()
        if self._on:
            try:
                day = os.path.join(trace_root(), time.strftime("%Y-%m-%d"))
                os.makedirs(day, exist_ok=True)
                self.path = os.path.join(day, f"{surface}-{self.run_id}.jsonl")
            except Exception:  # noqa: BLE001
                self._on = False

    def event(self, _event: str, **data):
        if not self._on:
            return
        row = {"t": round(time.time() - self.started, 3), "event": _event}
        row.update(data)
        try:
            line = json.dumps(row, ensure_ascii=False, default=str)
            with _lock, open(self.path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except Exception:  # noqa: BLE001 -- tracing never breaks a run
            pass

    def close(self):
        if self._on:
            _prune()


def _prune():
    try:
        root = trace_root()
        files = []
        for day in os.listdir(root):
            d = os.path.join(root, day)
            if os.path.isdir(d):
                files += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl")]
        if len(files) <= MAX_TRACE_FILES:
            return
        files.sort(key=lambda p: os.path.getmtime(p))
        for p in files[: len(files) - MAX_TRACE_FILES]:
            os.remove(p)
        for day in os.listdir(root):
            d = os.path.join(root, day)
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
    except Exception:  # noqa: BLE001
        pass
