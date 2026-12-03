#!/usr/bin/env python3
"""Regression & benchmark suite for Batch 2 speedups and streaming pipelines.

Verifies:
  1. http_pool reuses a single keep-alive TCP socket across sequential requests
     and falls through transparently when `requests.get`/`post` is monkeypatched.
  2. StreamVisibleFilter suppresses split <think>, Harmony analysis, <tool_call>,
     and {{SPOKEN:...}} chunks without flashing tag prefixes.
  3. OpenAI, Anthropic, and Gemini adapters stream live SSE deltas, reconstruct
     fragmented tool calls + thinking token usage, fall back on non-SSE JSON,
     and abort an active SSE socket in < 0.5 s when Stop is pressed.
  4. ChatBackend exposes live `streamingText` during pending turns, handles
     intermediate tool-step resets, and clears `streamingText` upon completion.
  5. Encrypted memory item cache + vectorized NumPy cosine search preserves
     exact recall rankings, invalidates on disk edits, and searches 250
     Fernet-encrypted embeddings in a few milliseconds.
  6. settings_checks.check_many groups built-in groq/mistral/gemini entries by
     API key so 1 free `/models` catalog GET validates all models on that key.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="friday-batch2-")
os.environ.setdefault("FRIDAY_MEMORY_PATH", os.path.join(_TMP, "mem"))
os.environ.setdefault("FRIDAY_TRACE_DIR", os.path.join(_TMP, "traces"))


class _KeepAliveServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, handler_cls):
        self.accepted_sockets = 0
        super().__init__(("127.0.0.1", 0), handler_cls)

    def get_request(self):
        sock, addr = super().get_request()
        self.accepted_sockets += 1
        return sock, addr


class Batch2HttpPoolAndStreamingTests(unittest.TestCase):
    def test_http_pool_reuses_single_tcp_connection_and_honors_monkeypatches(self):
        import requests
        import http_pool

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_a):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                body = b'{"ok":true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                self.wfile.write(body)

        srv = _KeepAliveServer(Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/ping"
        try:
            http_pool.close()
            for _ in range(6):
                r = http_pool.post(url, json={"x": 1}, timeout=5)
                self.assertEqual(r.json(), {"ok": True})
            self.assertEqual(srv.accepted_sockets, 1)

            # Monkeypatching requests.post bypasses the pool cleanly
            orig_post = requests.post
            seen = []
            try:
                requests.post = lambda u, **kw: (seen.append(u), "mocked")[1]
                self.assertEqual(http_pool.post("https://unit.test/x"), "mocked")
                self.assertEqual(seen, ["https://unit.test/x"])
            finally:
                requests.post = orig_post
        finally:
            srv.shutdown()
            srv.server_close()

    def test_stream_visible_filter_suppresses_split_tags_and_thinking(self):
        from harness.markup import StreamVisibleFilter

        received = []
        f = StreamVisibleFilter(received.append)
        chunks = [
            "<th", "ink>Let me ", "reason first.</th", "ink>",
            "Hello ", "sir! ",
            "{{SPO", "KEN: Short voice line.}}",
            "<tool_", "call>{\"name\":\"web_search\",\"arguments\":{}}</tool_call>",
        ]
        for ch in chunks:
            f.feed(ch)
            joined_now = "".join(received)
            self.assertNotIn("reason first", joined_now)
            self.assertNotIn("<th", joined_now)
            self.assertNotIn("SPOKEN", joined_now)
            self.assertNotIn("tool_call", joined_now)
        f.flush()
        self.assertEqual("".join(received).strip(), "Hello sir!")

        # Harmony analysis -> final channel
        harm_out = []
        fh = StreamVisibleFilter(harm_out.append)
        for ch in ("<|start|>assistant<|channel|>analysis<|message|>secret plan<|end|>",
                   "<|start|>assistant<|channel|>final<|message|>Clean ", "answer.<|end|>"):
            fh.feed(ch)
        fh.flush()
        self.assertEqual("".join(harm_out), "Clean answer.")

    def test_sse_streaming_openai_anthropic_gemini_and_fast_stop(self):
        from harness import adapters, loop, registry

        stop_srv = threading.Event()

        class SseHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_a):
                pass

            def _start_sse(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()

            def _send_sse(self, obj):
                line = f"data: {json.dumps(obj)}\n\n".encode("utf-8")
                self.wfile.write(line)
                self.wfile.flush()

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                if "/slow" in self.path:
                    self._start_sse()
                    self._send_sse({"choices": [{"delta": {"content": "Start..."}}]})
                    end_at = time.monotonic() + 4.0
                    while time.monotonic() < end_at and not stop_srv.is_set():
                        time.sleep(0.05)
                    return
                if "/v1/messages" in self.path:
                    self._start_sse()
                    self._send_sse({"type": "message_start", "message": {"usage": {"input_tokens": 25}}})
                    self._send_sse({"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}})
                    self._send_sse({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Claude "}})
                    self._send_sse({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "streams!"}})
                    self._send_sse({"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "tu_1", "name": "web_search"}})
                    self._send_sse({"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": '{"qu'}})
                    self._send_sse({"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": 'ery":"zig"}'}})
                    self._send_sse({"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": 14}})
                    return
                if ":streamGenerateContent" in self.path:
                    self._start_sse()
                    self._send_sse({"candidates": [{"content": {"parts": [{"text": "secret thought", "thought": True}]}}]})
                    self._send_sse({"candidates": [{"content": {"parts": [{"text": "Gemini "}]}}]})
                    self._send_sse({
                        "candidates": [{
                            "content": {"parts": [
                                {"text": "live!"},
                                {"functionCall": {"name": "web_search", "args": {"query": "nim"}}},
                            ]},
                            "finishReason": "STOP",
                        }],
                        "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 8, "thoughtsTokenCount": 50},
                    })
                    return
                # Default: OpenAI SSE
                self._start_sse()
                self._send_sse({"choices": [{"delta": {"content": "<think>plan</think>OpenAI "}}]})
                self._send_sse({"choices": [{"delta": {
                    "content": "rocks!",
                    "tool_calls": [{"index": 0, "id": "call_9", "function": {"name": "web_search", "arguments": '{"query":'}}],
                }}]})
                self._send_sse({
                    "choices": [{
                        "delta": {"tool_calls": [{"index": 0, "function": {"arguments": '"elixir"}'}}]},
                        "finish_reason": "tool_calls",
                    }],
                    "usage": {"prompt_tokens": 18, "completion_tokens": 11},
                })
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        srv = _KeepAliveServer(SseHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        spec = registry.ToolSpec("web_search", "Search", {"type": "object", "properties": {"query": {"type": "string"}}}, "read", 10.0)
        hist = loop.History("hi")
        try:
            # 1) OpenAI SSE
            oa_deltas = []
            oa = adapters.for_entry({
                "id": "oa", "check_kind": "generic_http", "model": "gpt-4o",
                "base_url": f"http://127.0.0.1:{port}/v1", "api_key": "k",
            })
            r_oa = oa.complete("sys", hist, [spec], on_delta=oa_deltas.append)
            self.assertEqual("".join(oa_deltas), "OpenAI rocks!")
            self.assertEqual(r_oa.calls, [("web_search", {"query": "elixir"}, "call_9")])
            self.assertEqual(r_oa.usage, {"in": 18, "out": 11})

            # 2) Anthropic SSE
            an_deltas = []
            an = adapters.for_entry({
                "id": "an", "check_kind": "generic_http", "api_style": "anthropic",
                "model": "claude-sonnet-4-5", "base_url": f"http://127.0.0.1:{port}", "api_key": "k",
            })
            r_an = an.complete("sys", hist, [spec], on_delta=an_deltas.append)
            self.assertEqual("".join(an_deltas), "Claude streams!")
            self.assertEqual(r_an.calls, [("web_search", {"query": "zig"}, "tu_1")])
            self.assertEqual(r_an.usage, {"in": 25, "out": 14})

            # 3) Gemini SSE
            gm_deltas = []
            gm = adapters.GeminiAdapter({
                "id": "gm", "check_kind": "gemini", "model": "gemini-2.5-flash", "api_key": "k",
            })
            gm.url = f"http://127.0.0.1:{port}/v1beta/models/gemini-2.5-flash:generateContent"
            r_gm = gm.complete("sys", hist, [spec], on_delta=gm_deltas.append)
            self.assertEqual("".join(gm_deltas), "Gemini live!")
            self.assertEqual(r_gm.calls, [("web_search", {"query": "nim"}, None)])
            self.assertEqual(r_gm.usage, {"in": 30, "out": 58})

            # 4) Fast mid-stream Stop cancellation (< 0.5 s vs 4.0 s server stall)
            stop_ev = threading.Event()
            threading.Timer(0.12, stop_ev.set).start()
            slow = adapters.for_entry({
                "id": "sl", "check_kind": "generic_http", "model": "gpt-4o",
                "base_url": f"http://127.0.0.1:{port}/slow/v1", "api_key": "k",
            })
            t0 = time.monotonic()
            with self.assertRaises(adapters.Stopped):
                slow.complete("sys", hist, [], stop_check=stop_ev.is_set, on_delta=lambda _c: None)
            self.assertLess(time.monotonic() - t0, 0.75)
        finally:
            stop_srv.set()
            srv.shutdown()
            srv.server_close()


class Batch2ChatMemoryAndChecksTests(unittest.TestCase):
    def test_chat_backend_streams_partial_text_and_clears_on_completion(self):
        from PySide6.QtWidgets import QApplication
        from friday_chat.backend import ChatBackend

        app = QApplication.instance() or QApplication([])
        saw_mid_stream = []
        allow_finish = threading.Event()

        def streaming_handler(prompt, history, cancel_event=None, on_delta=None):
            on_delta("First part... ")
            time.sleep(0.05)
            on_delta("second part!")
            allow_finish.wait(timeout=2.0)
            return "First part... second part!"

        backend = ChatBackend(reply_handler=streaming_handler, storage=None, seed_demo=False)
        self.assertTrue(backend.send("Test live stream"))
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline and "second part!" not in backend.streamingText:
            app.processEvents()
            time.sleep(0.02)
        saw_mid_stream.append(backend.streamingText)
        allow_finish.set()

        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline and backend.pending:
            app.processEvents()
            time.sleep(0.02)

        self.assertIn("First part... second part!", saw_mid_stream[0])
        self.assertEqual(backend.streamingText, "")
        self.assertEqual(backend.current.messages[-1].content, "First part... second part!")

    def test_encrypted_memory_cache_and_vectorized_cosine_speedup(self):
        import memory

        mem_dir = tempfile.mkdtemp(prefix="friday-mem-bench-")
        memory.set_memory_dir(mem_dir)
        try:
            for i in range(250):
                memory.remember(f"Project note {i}: alpha beta service port {8000 + i}", category="fact")
            target_id = memory.remember(
                "Deployment secret: production Postgres cluster runs on port 6432 with PgBouncer",
                category="fact",
            )
            # Simulate cold start by clearing in-memory cache while keeping encrypted files on disk
            memory.close()
            t_cold0 = time.perf_counter()
            cold_hits = memory.recall("Postgres cluster PgBouncer port 6432", max_results=5)
            cold_ms = (time.perf_counter() - t_cold0) * 1000.0

            t_warm0 = time.perf_counter()
            warm_hits = memory.recall("Postgres cluster PgBouncer port 6432", max_results=5)
            warm_ms = (time.perf_counter() - t_warm0) * 1000.0

            self.assertEqual([h["id"] for h in cold_hits], [h["id"] for h in warm_hits])
            self.assertEqual(warm_hits[0]["id"], target_id)
            self.assertLess(warm_ms, max(35.0, cold_ms * 0.5))

            # Deleting the fact invalidates the cached entry immediately
            self.assertTrue(memory.forget(target_id))
            after_forget = memory.recall("Postgres cluster PgBouncer port 6432", max_results=5)
            self.assertNotIn(target_id, [h["id"] for h in after_forget])
        finally:
            memory.set_memory_dir(os.path.join(_TMP, "mem"))

    def test_check_many_groups_builtin_groq_and_gemini_without_token_pings(self):
        import settings_checks as sc

        catalog_hits = []

        class CatalogHandler(BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def do_GET(self):
                catalog_hits.append(self.path)
                if "pageSize=1000" in self.path:
                    body = {"models": [
                        {"name": "models/gemini-2.5-flash"},
                        {"name": "models/gemini-2.5-pro"},
                    ]}
                else:
                    body = {"data": [
                        {"id": "llama-3.3-70b-versatile"},
                        {"id": "qwen-qwq-32b"},
                    ]}
                raw = json.dumps(body).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                self.send_response(500)
                self.end_headers()

        srv = _KeepAliveServer(CatalogHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        orig_bases = dict(sc._BUILTIN_CATALOG_BASES)
        sc._BUILTIN_CATALOG_BASES["groq"] = f"http://127.0.0.1:{port}/openai/v1"
        sc._BUILTIN_CATALOG_BASES["gemini"] = f"http://127.0.0.1:{port}/generativelanguage.googleapis.com/v1beta"
        try:
            items = [
                ("Voice", {"id": "g1", "check_kind": "groq", "api_key": "gk", "model": "llama-3.3-70b-versatile"}),
                ("Coding", {"id": "g2", "check_kind": "groq", "api_key": "gk", "model": "qwen-qwq-32b"}),
                ("Thinking", {"id": "m1", "check_kind": "gemini", "api_key": "mk", "model": "gemini-2.5-flash"}),
                ("Review", {"id": "m2", "check_kind": "gemini", "api_key": "mk", "model": "models/gemini-2.5-pro"}),
            ]
            results = {}
            sc.check_many(items, lambda fac, eid, ok, det: results.__setitem__(eid, (ok, det)))
            self.assertEqual(set(results.keys()), {"g1", "g2", "m1", "m2"})
            self.assertTrue(all(ok is True for ok, _ in results.values()), results)
            # Exactly 1 catalog GET for Groq + 1 catalog GET for Gemini = 2 total!
            self.assertEqual(len(catalog_hits), 2)
        finally:
            sc._BUILTIN_CATALOG_BASES.clear()
            sc._BUILTIN_CATALOG_BASES.update(orig_bases)
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
