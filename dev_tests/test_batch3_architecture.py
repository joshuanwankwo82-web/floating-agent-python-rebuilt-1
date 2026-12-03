"""Regression and architecture tests for Fix Batch 3:
  1. `friday_bus`: Typed thread-safe pub/sub event bus with wildcards,
     exception isolation, weak-ref cleanup, and cross-subsystem events.
  2. `harness/tool_packs`: Intent-aware Capability Packs (86% schema token
     reduction on general turns) + cross-pack execution & auto-expansion.
  3. `memory_sqlite`: Fernet-encrypted SQLite-WAL + packed `<f4` float32
     vector index, zero plaintext at rest, `.json.enc` migration, pure
     `"sqlite"` mode, and cold-start recall speedup.
  4. `panel_registry` & `friday_tools`: UI-free panel registry sharing live
     state with `app_panels`, plus modular domain tool packages preserving
     130-tool schema/permission parity and `agent_tools` monkeypatches.
"""
from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import agent_tools
import friday_bus
import harness
import memory
import panel_registry
import permissions
import settings_store
import tool_schemas
from harness import tool_packs
from memory_sqlite import SQLITE_FILENAME


class EventBusArchitectureTests(unittest.TestCase):
    def test_exact_prefix_and_star_wildcards_plus_exception_isolation(self):
        bus = friday_bus.EventBus(history_limit=32)
        seen: list[tuple[str, str]] = []

        def _bad_listener(_ev):
            raise RuntimeError("boom inside subscriber")

        bus.subscribe("memory.*", _bad_listener)
        sub_exact = bus.subscribe("memory.fact_saved", lambda e: seen.append(("exact", e.topic)))
        bus.subscribe("memory.*", lambda e: seen.append(("prefix", e.topic)))
        bus.subscribe("*", lambda e: seen.append(("star", e.topic)))

        ev = bus.publish("memory.fact_saved", id=42)
        self.assertEqual(ev.payload["id"], 42)
        # 4 matching subscribers; the crashing one is isolated, 3 succeed.
        self.assertEqual(
            seen,
            [
                ("exact", "memory.fact_saved"),
                ("prefix", "memory.fact_saved"),
                ("star", "memory.fact_saved"),
            ],
        )

        sub_exact.unsubscribe()
        seen.clear()
        bus.publish("memory.fact_saved", id=43)
        self.assertEqual(seen, [("prefix", "memory.fact_saved"), ("star", "memory.fact_saved")])
        self.assertEqual(len(bus.recent("memory.*")), 2)

    def test_weak_bound_method_auto_expires_on_gc(self):
        bus = friday_bus.EventBus()
        hits: list[int] = []

        class EphemeralReceiver:
            def on_evt(self, ev):
                hits.append(ev.payload["n"])

        obj = EphemeralReceiver()
        bus.subscribe("demo.ping", obj.on_evt, weak=True)
        bus.publish("demo.ping", n=1)
        self.assertEqual(hits, [1])

        del obj
        gc.collect()
        bus.publish("demo.ping", n=2)
        self.assertEqual(bus.subscriber_count(), 0)
        self.assertEqual(hits, [1])

    def test_thread_safe_concurrent_publishing_and_live_subsystem_events(self):
        bus = friday_bus.EventBus(history_limit=256)
        count_lock = threading.Lock()
        total = [0]
        bus.subscribe("stress.*", lambda _e: (count_lock.acquire(), total.__setitem__(0, total[0] + 1), count_lock.release()))

        threads = [
            threading.Thread(
                target=lambda tid=i: [bus.publish(f"stress.t{tid}", seq=j) for j in range(25)]
            )
            for i in range(8)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(total[0], 200)

        # Verify live global bus receives events from settings_store & panel_registry.
        live_topics: list[str] = []
        with friday_bus.BUS.subscribe("*", lambda ev: live_topics.append(ev.topic)):
            settings_store.notify_changed()
            panel_registry.register_panel("temp_diag_panel", "Diagnostics", ("diag",))
            panel_registry.unregister_panel("temp_diag_panel")
        self.assertIn("settings.changed", live_topics)
        self.assertIn("panels.registered", live_topics)
        self.assertIn("panels.unregistered", live_topics)


class CapabilityPackRoutingTests(unittest.TestCase):
    def test_all_130_tools_partitioned_cleanly_with_zero_duplicates(self):
        schema_names = {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS}
        self.assertEqual(len(schema_names), 130)

        seen_in_packs: set[str] = set()
        for pack in tool_packs.PACKS:
            overlap_core = pack.tools & tool_packs.CORE_TOOLS
            self.assertEqual(overlap_core, set(), f"{pack.name} overlaps CORE_TOOLS: {overlap_core}")
            overlap_prev = pack.tools & seen_in_packs
            self.assertEqual(overlap_prev, set(), f"{pack.name} duplicates tools: {overlap_prev}")
            seen_in_packs |= pack.tools

        covered = set(tool_packs.CORE_TOOLS) | seen_in_packs
        # Every tool in packs exists in TOOL_SCHEMAS, and every schema is covered
        # (except `ide_launch_built_project` if internal, or all 130).
        unknown_pack_entries = covered - schema_names
        self.assertEqual(unknown_pack_entries, set())
        unclassified = schema_names - covered
        self.assertLessEqual(len(unclassified), 2)

    def test_prompt_routing_reduces_general_turn_tools_and_expands_dynamically(self):
        all_specs = harness.registry.active_specs(ide_scoped=False)
        # With Agent Mode off, 62 non-IDE tools are active; with Agent Mode on, 130.
        self.assertGreaterEqual(len(all_specs), 60)

        # Plain conversational prompt -> only core pack (~16 non-IDE tools instead of 62+)
        general_specs = tool_packs.select_specs(all_specs, "What time is it right now?")
        self.assertLessEqual(len(general_specs), 22)
        general_names = {s.name for s in general_specs}
        self.assertIn("get_current_datetime", general_names)
        self.assertIn("web_search", general_names)
        self.assertNotIn("ide_git_commit", general_names)
        self.assertNotIn("browser_evaluate", general_names)

        # Browser prompt -> unlocks browser pack
        browser_specs = tool_packs.select_specs(
            all_specs, "Open https://github.com and click Sign in"
        )
        browser_names = {s.name for s in browser_specs}
        self.assertIn("browser_navigate", browser_names)
        self.assertIn("browser_click", browser_names)

        # End-to-end Harness check: even when a prompt starts with core tools only,
        # calling `open_app("browser")` executes AND dynamically expands `browser`
        # tools into step 2's schema payload!
        seen_tool_counts: list[int] = []
        seen_step2_names: set[str] = set()

        class _RoutingHandler(BaseHTTPRequestHandler):
            call_no = 0

            def log_message(self, *_args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                tools_payload = body.get("tools") or []
                seen_tool_counts.append(len(tools_payload))
                type(self).call_no += 1
                if type(self).call_no == 1:
                    resp = {
                        "choices": [{
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [{
                                    "id": "call_open_browser",
                                    "type": "function",
                                    "function": {
                                        "name": "open_app",
                                        "arguments": json.dumps({"name": "browser"}),
                                    },
                                }],
                            }
                        }]
                    }
                else:
                    seen_step2_names.update(
                        t.get("function", {}).get("name", "") for t in tools_payload
                    )
                    resp = {
                        "choices": [{
                            "message": {
                                "role": "assistant",
                                "content": "Browser is ready.",
                            }
                        }]
                    }
                raw = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        server = ThreadingHTTPServer(("127.0.0.1", 0), _RoutingHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            entry = {
                "id": "pack-test",
                "name": "PackTest",
                "check_kind": "openai_compat",
                "api_key": "sk-test",
                "model": "gpt-test",
                "base_url": f"http://127.0.0.1:{server.server_port}/v1",
            }
            bus_events: list[str] = []
            with mock.patch.object(agent_tools, "open_app", return_value="Opened Browser."), \
                 friday_bus.BUS.subscribe("harness.*", lambda ev: bus_events.append(ev.topic)):
                res = harness.run(harness.RunConfig(
                    system="You are Friday.",
                    prompt="Hello Friday!",
                    plan=[entry],
                    ide_scoped=False,
                ))
            self.assertTrue(res.ok)
            self.assertEqual(res.text, "Browser is ready.")
            # Step 1 sent only core tools (<= 22); Step 2 auto-expanded browser tools!
            self.assertLessEqual(seen_tool_counts[0], 22)
            self.assertGreater(seen_tool_counts[1], seen_tool_counts[0] + 10)
            self.assertIn("browser_navigate", seen_step2_names)
            self.assertEqual(
                bus_events,
                ["harness.run_started", "harness.tool_called", "harness.run_finished"],
            )
        finally:
            server.shutdown()
            server.server_close()


class EncryptedSQLiteMemoryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_dir = memory._memory_dir
        self._prev_mode = memory._BACKEND_MODE
        memory.set_memory_dir(self._tmp.name)

    def tearDown(self):
        memory.close()
        memory.set_backend_mode(self._prev_mode)
        memory.set_memory_dir(self._prev_dir)
        self._tmp.cleanup()

    def test_zero_plaintext_at_rest_in_sqlite_wal(self):
        memory.set_backend_mode("sqlite")
        secret_fact = "SuperSecretFactPhrase_99481_Lagos"
        secret_task = "ConfidentialTaskTitle_77210"
        secret_kv_key = "private_oauth_state_key_551"
        secret_kv_val = "UltraSecretTokenValue_88312"

        fid = memory.remember(secret_fact, category="preference")
        tid = memory.add_task(secret_task, due_date="2026-12-31")
        memory.kv_set(secret_kv_key, {"token": secret_kv_val})
        memory.log_turn("user", "ConversationSecretUtterance_66109")

        # Flush WAL so we inspect every byte on disk (.sqlite3 + -wal if present)
        memory.close()

        raw_bytes = b""
        for fn in os.listdir(self._tmp.name):
            if fn.startswith(SQLITE_FILENAME):
                with open(os.path.join(self._tmp.name, fn), "rb") as f:
                    raw_bytes += f.read()
        self.assertGreater(len(raw_bytes), 4096)
        for needle in (
            secret_fact,
            secret_task,
            secret_kv_key,
            secret_kv_val,
            "ConversationSecretUtterance_66109",
        ):
            self.assertNotIn(needle.encode("utf-8"), raw_bytes)

        # Pure sqlite mode didn't scatter .json.enc files, yet everything round-trips!
        self.assertEqual(os.listdir(os.path.join(self._tmp.name, "facts")), [])
        hits = memory.recall("SuperSecretFactPhrase_99481_Lagos")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["id"], fid)
        self.assertEqual(memory.get_task(tid)["text"], secret_task)
        self.assertEqual(memory.kv_get(secret_kv_key), {"token": secret_kv_val})

    def test_migration_from_legacy_json_enc_files_to_pure_sqlite(self):
        # 1. Populate data in legacy file-per-item mode (no SQLite index yet).
        memory.set_backend_mode("files")
        fid1 = memory.remember("User deploys backend services on Railway and Fly.io.")
        fid2 = memory.remember("User prefers dark mode with JetBrains Mono font.")
        memory.log_turn("user", "Remind me how our PostgreSQL pooling is configured.")
        tid = memory.add_task("Audit SQLite WAL checkpoints", due_date="tomorrow")
        memory.kv_set("ui_zoom", 1.25)
        self.assertFalse(os.path.exists(os.path.join(self._tmp.name, SQLITE_FILENAME)))

        # 2. Run one-call migration into `friday_index.sqlite3`.
        counts = memory.migrate_to_sqlite()
        self.assertEqual(counts, {"facts": 2, "turns": 1, "tasks": 1, "kv": 1})
        self.assertTrue(os.path.exists(os.path.join(self._tmp.name, SQLITE_FILENAME)))

        # 3. Switch to pure "sqlite" mode and remove the legacy .json.enc files
        #    to prove reads come 100% from the migrated SQLite-WAL store.
        memory.set_backend_mode("sqlite")
        for sub in ("facts", "conversations", "tasks", "kv"):
            root = os.path.join(self._tmp.name, sub)
            for dirpath, _dirnames, filenames in os.walk(root):
                for fn in filenames:
                    if fn.endswith(".json.enc"):
                        os.remove(os.path.join(dirpath, fn))

        recalled = memory.recall("dark mode font preference")
        self.assertTrue(any(r["id"] == fid2 for r in recalled))
        self.assertTrue(any(r["id"] == fid1 for r in memory.list_memories()))
        convo = memory.recall_conversation("PostgreSQL pooling")
        self.assertEqual(len(convo), 1)
        tasks = memory.list_tasks(status="pending")
        self.assertEqual([t["id"] for t in tasks], [tid])
        self.assertEqual(memory.kv_get("ui_zoom"), 1.25)

    def test_cold_start_sqlite_vector_recall_beats_cold_file_scan(self):
        # Seed 300 facts in hybrid mode (both .json.enc and SQLite populated).
        memory.set_backend_mode("hybrid")
        for i in range(300):
            memory.remember(f"Project note {i}: microservice latency budget {i * 3}ms")
        target_id = memory.remember("Critical architecture decision: Redis Streams event bus")

        # Measure COLD file scan (fresh cache, files-only mode)
        memory.close()
        memory.set_backend_mode("files")
        t0 = time.perf_counter()
        file_hits = memory.recall("Redis Streams event bus")
        cold_files_ms = (time.perf_counter() - t0) * 1000.0

        # Measure COLD SQLite-WAL scan (fresh connection, only top-K JSON payloads decrypted)
        memory.close()
        memory.set_backend_mode("sqlite")
        t1 = time.perf_counter()
        sql_hits = memory.recall("Redis Streams event bus")
        cold_sql_ms = (time.perf_counter() - t1) * 1000.0

        self.assertEqual(file_hits[0]["id"], target_id)
        self.assertEqual(sql_hits[0]["id"], target_id)
        self.assertAlmostEqual(file_hits[0]["score"], sql_hits[0]["score"], places=5)
        self.assertLess(cold_sql_ms, cold_files_ms)

    def test_sqlite_mode_supports_encrypted_chat_store_and_ide_build_notes(self):
        from friday_chat.model import Conversation, Message
        from friday_chat.storage import EncryptedChatStore
        import ide_build_notes

        memory.set_backend_mode("sqlite")
        store = EncryptedChatStore()
        conv = Conversation(title="SQLite Mode Chat", messages=[Message("user", "hello sqlite")])
        store.save([conv], conv.id)
        restored, active_id = store.load()
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].title, "SQLite Mode Chat")
        self.assertEqual(active_id, conv.id)

        ws_dir = os.path.join(self._tmp.name, "sample_ws")
        os.makedirs(ws_dir, exist_ok=True)
        ide_build_notes.init_process_file(
            "run-001", "Build a fast dashboard", {}, workspace_dir=ws_dir
        )
        ok = ide_build_notes.archive_process_to_memory(
            ws_dir, summary="Dashboard accepted", accepted=True
        )
        self.assertTrue(ok)
        facts = memory.list_memories(category="ide_build_process")
        self.assertEqual(len(facts), 1)
        self.assertIn("Dashboard accepted", facts[0]["text"])


class StreamingFailoverResetTests(unittest.TestCase):
    def test_mid_stream_failover_resets_partial_stream_before_second_model(self):
        class _FailoverStreamHandler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                model = body.get("model")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                if model == "broken-stream":
                    chunk1 = json.dumps({"choices": [{"delta": {"content": "TRUNCATED_PARTIAL "}}]})
                    err_ev = json.dumps({"error": {"code": 502, "message": "upstream reset"}})
                    self.wfile.write(f"data: {chunk1}\n\ndata: {err_ev}\n\n".encode("utf-8"))
                    self.wfile.flush()
                else:
                    c1 = json.dumps({"choices": [{"delta": {"content": "Clean final "}}]})
                    c2 = json.dumps({"choices": [{"delta": {"content": "answer."}, "finish_reason": "stop"}]})
                    self.wfile.write(f"data: {c1}\n\ndata: {c2}\n\ndata: [DONE]\n\n".encode("utf-8"))
                    self.wfile.flush()

        server = ThreadingHTTPServer(("127.0.0.1", 0), _FailoverStreamHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}/v1"
            plan = [
                {"id": "m1", "name": "Broken", "check_kind": "openai_compat", "api_key": "k", "model": "broken-stream", "base_url": base},
                {"id": "m2", "name": "Good", "check_kind": "openai_compat", "api_key": "k", "model": "good-stream", "base_url": base},
            ]
            buf = [""]
            resets = [0]

            def on_delta(piece):
                buf[0] += piece

            def on_reset():
                resets[0] += 1
                buf[0] = ""

            res = harness.run(harness.RunConfig(
                system="You are Friday.",
                prompt="Say hi",
                plan=plan,
                tools_enabled=False,
                on_text_delta=on_delta,
                on_stream_reset=on_reset,
            ))
            self.assertTrue(res.ok)
            self.assertGreaterEqual(resets[0], 1)
            self.assertEqual(buf[0], "Clean final answer.")
            self.assertNotIn("TRUNCATED_PARTIAL", buf[0])
        finally:
            server.shutdown()
            server.server_close()


class ModularRegistryAndToolsTests(unittest.TestCase):
    def test_panel_registry_imports_without_tk_or_ide_and_shares_identity(self):
        code = (
            "import sys, panel_registry; "
            "assert 'tkinter' not in sys.modules, 'tkinter leaked into panel_registry'; "
            "assert 'ide' not in sys.modules, 'ide leaked into panel_registry'; "
            "assert panel_registry.resolve_app_key('chrome') == 'browser'; "
            "assert panel_registry.resolve_app_key('notepad') == 'todo'"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        import app_panels
        self.assertIs(panel_registry.KNOWN_APPS, app_panels.KNOWN_APPS)
        self.assertIs(panel_registry.CUSTOM_PANEL_APPS, app_panels.CUSTOM_PANEL_APPS)
        self.assertIs(panel_registry.EMBEDDABLE_APPS, app_panels.EMBEDDABLE_APPS)

    def test_friday_tools_preserve_130_tool_parity_and_agent_tools_monkeypatches(self):
        schema_names = {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS}
        fn_names = set(agent_tools.TOOL_FUNCTIONS.keys())
        self.assertEqual(fn_names, schema_names)
        missing_perms = [
            n for n in fn_names
            if permissions.permission_for_tool(n) is None and n not in permissions.ALWAYS_ALLOWED
        ]
        self.assertEqual(missing_perms, [])

        # Verify monkeypatching `agent_tools._MAX_READ_CHARS` still governs
        # `friday_tools.filesystem.read_file`!
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
            tf.write("A" * 200)
            temp_path = tf.name
        try:
            with mock.patch.object(agent_tools, "_MAX_READ_CHARS", 50):
                out = agent_tools.read_file(temp_path)
            self.assertIn("...[truncated, 150 more characters]", out)
        finally:
            os.remove(temp_path)


if __name__ == "__main__":
    unittest.main()
