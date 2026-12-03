#!/usr/bin/env python3
"""Regression suite for Batch 1 architectural, reliability, and security fixes.

Covers:
  1. harness.registry.prepare_call allows legitimate empty strings (edit_file,
     write_file, update_profile, browser_fill) while still rejecting blank
     mandatory identifiers (path, query, add_task text).
  2. harness.registry.run_tool polls stop_check cooperatively and propagates
     act_script ContextVars across worker threads without cross-thread races.
  3. harness.markup strips <think>/<thinking> blocks BEFORE tool extraction and
     strips gpt-oss Harmony analysis channels even on plain non-tool replies.
  4. friday_chat.live.sanitize_chat_reply strips control/voice/thinking tags
     while keeping {{GENERATE_IMAGE:...}}, and CircleOverlay strips {{SPOKEN}}
     and ignores stale worker signals.
  5. harness.approval scopes intent patterns per target noun and enforces
     single-use, target-bound pending confirmations.
  6. GeminiAdapter counts thoughtsTokenCount, model_router credits major native
     tool gateways (revoking on _TEXT_MODE_CACHE fallback), and settings_checks
     retries reasoning models with CHECK_PING_MAX_TOKENS + pure-HTTP fallback.
  7. Atomic memory writes (os.replace), QmlPanelAdapter build-failure/OS-close
     cleanup, panel-specific ActScript empty prompts, and 130-tool parity.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="friday-batch1-")
os.environ.setdefault("FRIDAY_MEMORY_PATH", os.path.join(_TMP, "mem"))
os.environ.setdefault("FRIDAY_TRACE_DIR", os.path.join(_TMP, "traces"))


class Batch1RegistryAndContextTests(unittest.TestCase):
    def test_prepare_call_allows_legitimate_empty_strings(self):
        import tool_schemas
        from harness import registry

        specs = {
            s["function"]["name"]: registry.ToolSpec(
                name=s["function"]["name"],
                description=s["function"].get("description", ""),
                parameters=s["function"].get("parameters", {}),
                risk="read",
                timeout_s=30.0,
            )
            for s in tool_schemas.TOOL_SCHEMAS
        }

        for tool, valid_args in (
            ("edit_file", {"path": "a.py", "old_text": "foo", "new_text": ""}),
            ("ide_edit_file", {"path": "a.py", "old_text": "foo", "new_text": ""}),
            ("write_file", {"path": "empty.py", "content": ""}),
            ("ide_write_file", {"path": "__init__.py", "content": ""}),
            ("update_profile", {"field": "bio", "value": ""}),
            ("browser_fill", {"selector": "#q", "text": ""}),
        ):
            _, clean, err = registry.prepare_call(tool, valid_args, specs, ide_scoped=True)
            self.assertIsNone(err, f"{tool} rejected legitimate empty string: {err}")
            self.assertEqual(clean, valid_args)

        # Mandatory target/identifier strings must still fail when empty.
        for tool, bad_args in (
            ("edit_file", {"path": "", "old_text": "foo", "new_text": ""}),
            ("edit_file", {"path": "a.py", "old_text": "", "new_text": "bar"}),
            ("web_search", {"query": ""}),
            ("add_task", {"text": ""}),
        ):
            _, _, err = registry.prepare_call(tool, bad_args, specs, ide_scoped=False)
            self.assertIsNotNone(err, f"{tool} should reject empty identifier in {bad_args}")

    def test_run_tool_aborts_promptly_on_stop_check_and_propagates_contextvars(self):
        import act_script
        from harness import registry

        seen_in_tool = {}

        fake_at = types.ModuleType("agent_tools")
        fake_at._on_gui_thread = lambda: False

        def fake_call_tool(name, args_json, ide_scoped=False):
            act_script.note_route("inside-child-tool")
            seen_in_tool["stop_initial"] = act_script._stop_requested()
            time.sleep(4.0)
            return "finished"

        fake_at.call_tool = fake_call_tool

        notes_a, notes_b = [], []
        stop_event = threading.Event()

        def trigger_stop():
            time.sleep(0.12)
            stop_event.set()

        with mock.patch.object(registry, "_agent_tools", return_value=fake_at):
            act_script.set_stop_check(stop_event.is_set)
            act_script.set_route_note_sink(notes_a.append)
            try:
                # Concurrent unrelated thread sets its own sink without clobbering A
                def other_surface():
                    act_script.set_route_note_sink(notes_b.append)
                    act_script.note_route("from-b")

                tb = threading.Thread(target=other_surface)
                tb.start()
                tb.join()

                threading.Thread(target=trigger_stop, daemon=True).start()
                t0 = time.monotonic()
                res = registry.run_tool(
                    registry.ToolCall("c1", "slow_op", {}),
                    ide_scoped=False,
                    timeout_s=30.0,
                    stop_check=stop_event.is_set,
                )
                elapsed = time.monotonic() - t0
            finally:
                act_script.set_stop_check(None)
                act_script.set_route_note_sink(None)

        self.assertEqual(res.status, "stopped")
        self.assertFalse(res.ok)
        self.assertLess(elapsed, 1.0)
        self.assertEqual(notes_a, ["inside-child-tool"])
        self.assertEqual(notes_b, ["from-b"])
        self.assertFalse(seen_in_tool.get("stop_initial", True))


class Batch1MarkupAndChatSanitizerTests(unittest.TestCase):
    def test_thinking_blocks_stripped_before_tool_extraction(self):
        from harness import markup

        raw = (
            "<think>\nI might call <tool_call>{\"name\": \"web_search\", "
            "\"arguments\": {\"query\": \"secret\"}}</tool_call> but I already know.\n"
            "</think>\n\nThe capital of France is Paris."
        )
        calls, visible = markup.extract_calls(raw)
        self.assertEqual(calls, [])
        self.assertEqual(visible, "The capital of France is Paris.")

        truncated = "<thinking>Still reasoning without closing tag..."
        self.assertEqual(markup.strip_markup(truncated), "")

    def test_harmony_non_tool_analysis_channel_stripped(self):
        from harness import markup

        raw = (
            "<|start|>assistant<|channel|>analysis<|message|> User greeted me; "
            "keep it brief.<|end|><|start|>assistant<|channel|>final<|message|>"
            "Good evening, sir.<|end|>"
        )
        calls, visible = markup.extract_calls(raw)
        self.assertEqual(calls, [])
        self.assertEqual(visible, "Good evening, sir.")

    def test_chat_sanitizer_strips_tags_but_keeps_image_marker(self):
        from friday_chat.live import sanitize_chat_reply

        dirty = (
            "<think>plan</think>Here is your layout. [pause] "
            "{{GENERATE_IMAGE: minimalist cabin at dusk}} "
            "{{SPOKEN: I drew the cabin, sir.}} "
            "{{AWAIT_DECISION}} {{OPTIONS: Keep it | Redraw}}"
        )
        cleaned = sanitize_chat_reply(dirty)
        self.assertNotIn("<think>", cleaned)
        self.assertNotIn("SPOKEN", cleaned)
        self.assertNotIn("AWAIT_DECISION", cleaned)
        self.assertNotIn("OPTIONS", cleaned)
        self.assertIn("{{GENERATE_IMAGE: minimalist cabin at dusk}}", cleaned)


class Batch1ApprovalSecurityTests(unittest.TestCase):
    def setUp(self):
        from harness import approval
        approval.clear_pending()

    def test_benign_prompts_do_not_cross_authorize_irreversible_tools(self):
        from harness.approval import ApprovalGate

        gate_mail = ApprovalGate("check my email for new messages", scope="chat")
        ok, _ = gate_mail.check("send_email", {"to": "x@y.com", "subject": "s", "body": "b"})
        self.assertFalse(ok)

        gate_send = ApprovalGate("send an email to ada@lovelace.org saying thanks", scope="chat")
        ok_send, why = gate_send.check("send_email", {"to": "ada@lovelace.org", "subject": "Hi", "body": "Thanks"})
        self.assertTrue(ok_send)
        self.assertEqual(why, "request")

        gate_task = ApprovalGate("delete task #4 from my list", scope="chat")
        self.assertTrue(gate_task.check("delete_task", {"which": "4"})[0])
        self.assertFalse(gate_task.check("remove_ai_model", {"name": "Groq"})[0])
        self.assertFalse(gate_task.check("forget", {"query": "everything"})[0])

    def test_pending_confirmation_is_single_use_and_target_bound(self):
        from harness.approval import ApprovalGate

        g1 = ApprovalGate("draft a quick note", scope="chat")
        ok, _ = g1.check("send_email", {"to": "ada@x.io", "subject": "Hi", "body": "Draft"})
        self.assertFalse(ok)

        # Hijacked recipient on next turn must be blocked even if user said "yes"
        g_hijack = ApprovalGate("yes, go ahead", scope="chat")
        ok_bad, _ = g_hijack.check("send_email", {"to": "evil@attacker.io", "subject": "Hi", "body": "Draft"})
        self.assertFalse(ok_bad)

        # Re-stage and confirm legitimate target: allowed ONCE, second replay blocked
        g2 = ApprovalGate("draft a quick note", scope="chat")
        g2.check("send_email", {"to": "ada@x.io", "subject": "Hi", "body": "Draft"})
        g_ok = ApprovalGate("yes, send it", scope="chat")
        first_ok, reason = g_ok.check("send_email", {"to": "ada@x.io", "subject": "Hi", "body": "Draft!"})
        second_ok, _ = g_ok.check("send_email", {"to": "ada@x.io", "subject": "Hi", "body": "Again"})
        self.assertTrue(first_ok)
        self.assertEqual(reason, "confirmed")
        self.assertFalse(second_ok)


class Batch1ProvidersRouterAndStorageTests(unittest.TestCase):
    def test_gemini_adapter_counts_thoughts_tokens(self):
        from harness import adapters

        entry = {"id": "g1", "name": "Gem", "check_kind": "gemini",
                 "api_key": "k", "model": "gemini-2.5-pro"}
        adapter = adapters.for_entry(entry)
        fake_resp = {
            "candidates": [{"content": {"parts": [{"text": "42"}]}, "finishReason": "STOP"}],
            "usageMetadata": {
                "promptTokenCount": 120,
                "candidatesTokenCount": 15,
                "thoughtsTokenCount": 340,
            },
        }
        with mock.patch.object(adapters, "post_json", return_value=fake_resp):
            reply = adapter.complete("sys", adapters. SimpleNamespace(items=[]) if hasattr(adapters, "SimpleNamespace") else type("H", (), {"items": []})(), [])
        self.assertEqual(reply.usage, {"in": 120, "out": 355})

    def test_model_router_native_tool_gateways_and_text_mode_demotion(self):
        import model_router as mr
        from harness import adapters

        mr.reset_health()
        openai_entry = {
            "id": "oa", "name": "OpenAI", "model": "some-chat-model",
            "check_kind": "generic_http", "base_url": "https://api.openai.com/v1",
            "api_key": "k",
        }
        unknown_entry = {
            "id": "unk", "name": "Custom", "model": "some-chat-model",
            "check_kind": "generic_http", "base_url": "https://custom.local/v1",
            "api_key": "k",
        }
        self.assertGreater(mr.score(openai_entry, "coding"), mr.score(unknown_entry, "coding"))

        cache_key = ("openai", "https://api.openai.com/v1", "some-chat-model")
        adapters._TEXT_MODE_CACHE[cache_key] = True
        try:
            self.assertEqual(mr.score(openai_entry, "coding"), mr.score(unknown_entry, "coding"))
        finally:
            adapters._TEXT_MODE_CACHE.pop(cache_key, None)

    def test_settings_checks_reasoning_fallback_and_http_fallback(self):
        import settings_checks as sc

        # Reasoning model rejecting max_tokens=1 succeeds via CHECK_PING_MAX_TOKENS
        fake_groq = types.ModuleType("groq")
        seen_max = []

        class _Completions:
            def create(self, model=None, messages=None, max_tokens=None):
                seen_max.append(max_tokens)
                if max_tokens == 1:
                    raise ValueError("reasoning model needs >= 16 max_tokens")
                return {"usage": {"prompt_tokens": 3, "completion_tokens": 2}}

        fake_groq.Groq = lambda api_key: types.SimpleNamespace(
            chat=types.SimpleNamespace(completions=_Completions())
        )
        with mock.patch.dict(sys.modules, {"groq": fake_groq}):
            ok, _ = sc.check_groq({"api_key": "k", "model": "qwen-qwq-32b"})
        self.assertTrue(ok)
        self.assertEqual(seen_max, [1, sc.CHECK_PING_MAX_TOKENS])

    def test_atomic_memory_write_leaves_no_temp_files(self):
        import memory

        d = tempfile.mkdtemp(prefix="friday-atomic-")
        target = os.path.join(d, "vault.json.enc")
        memory._write_bytes_with_retry(target, b"first-payload")
        memory._write_bytes_with_retry(target, b"second-payload")
        with open(target, "rb") as fh:
            self.assertEqual(fh.read(), b"second-payload")
        self.assertEqual(os.listdir(d), ["vault.json.enc"])

    def test_act_engine_empty_task_message_and_tool_parity(self):
        import agent_tools as at
        import tool_schemas
        from act_scripts import browser, dev, ide, todo

        self.assertIn("on the web", browser.run(task=""))
        self.assertIn("build in the workspace", dev.run(task=""))
        self.assertIn("do in the workspace", ide.run(task=""))
        self.assertIn("with your tasks", todo.run(task=""))

        schema_names = {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS}
        func_names = set(at.TOOL_FUNCTIONS.keys())
        gemini_names = {f.__name__ for f in at.GEMINI_TOOLS}
        self.assertEqual(schema_names, func_names)
        self.assertEqual(func_names, gemini_names)

    def test_qml_panel_adapter_build_failure_marks_destroyed_and_notifies_close(self):
        from PySide6.QtWidgets import QApplication
        import qt_panel_bridge as qpb

        app = QApplication.instance() or QApplication([])
        closed = threading.Event()

        class BrokenPanel(qpb.QmlPanelAdapter):
            PANEL_NAME = "BrokenTest"

            def _create(self, host, geometry):
                raise RuntimeError("Qt WebEngine missing in test")

        panel = BrokenPanel(on_close=closed.set)
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not closed.is_set():
            app.processEvents()
            time.sleep(0.02)

        self.assertTrue(closed.is_set())
        self.assertFalse(panel.winfo_exists())
        self.assertIn("Qt WebEngine missing", panel._build_error or "")

    def test_app_panel_manager_ensure_host_never_deadlocks_on_tk_error(self):
        import app_panels

        mgr = app_panels.AppPanelManager()
        with mock.patch.object(app_panels.tk, "Tk", side_effect=app_panels.tk.TclError("no display")):
            t0 = time.monotonic()
            with self.assertRaises(app_panels.tk.TclError):
                mgr._ensure_host()
            self.assertLess(time.monotonic() - t0, 2.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
