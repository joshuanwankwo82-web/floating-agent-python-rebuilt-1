#!/usr/bin/env python3
"""Friday uses the shared connections in the Settings panel.

Two product rules the chat agent must obey, proven against the REAL
run() chain:

  1. "The API added in the Settings panel is what Friday calls with."
     The router (model_router.py) ranks every chat model in Settings for
     the turn -- the "coding" role for the IDE's chat panel, "voice" for
     the circle and Chat -- and every entry, Gemini/Groq/Mistral and
     custom "+ Add model" alike, runs through the ONE harness
     (harness/, Follow-up 33) with tools scoped to the active surface.
     No environment-variable provider is used.

  2. "Follow-ups keep the previous task."
     The IDE chat panel constructs a fresh AIWorker per message, so
     memory context (recent turns + recall) must load for ide-scoped
     workers too -- otherwise a follow-up like "continue" arrives with
     zero context and Friday visibly forgets the task it was doing.

No network: providers/creates are stubbed; memory is the in-process
ring plus local fixtures, same harness style as the other dev_tests.
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("FRIDAY_TRACE", "0")

from PySide6.QtWidgets import QApplication

import agent_overlay as ov
import act_script
import agent_tools
import memory
import settings_store
from _harness_fakes import per_entry


def _app():
    return QApplication.instance() or QApplication(sys.argv)


def _worker(prompt="do the thing", ide_scoped=False):
    return ov.AIWorker(prompt, parent=None, ide_scoped=ide_scoped)


def _run(w):
    out = {}
    w.succeeded.connect(lambda t: out.setdefault("ok", t))
    w.failed.connect(lambda e: out.setdefault("err", e))
    w.run()  # synchronous call, same as the other suites' run-level parts
    return out


class RegionRoutingTests(unittest.TestCase):
    """Which task preference each surface requests from the shared pool."""

    def setUp(self):
        _app()
        ov._provider_last_connectivity_failure.clear()

    def _plan_role(self, worker):
        roles = []
        with mock.patch.object(
                act_script, "region_pool",
                lambda role: roles.append(role) or []):
            plan = worker._settings_pool_plan()
            assert plan == []
        return roles

    def test_ide_chat_draws_from_coding_region(self):
        roles = self._plan_role(_worker(ide_scoped=True))
        self.assertEqual(roles, ["coding"])

    def test_circle_chat_draws_from_voice_region(self):
        roles = self._plan_role(_worker(ide_scoped=False))
        self.assertEqual(roles, ["voice"])

    def test_ide_worker_reads_live_coding_settings_on_each_turn(self):
        first = {"id": "coding-a", "name": "First coding key",
                 "check_kind": "groq", "api_key": "key-a", "model": "model-a"}
        second = {"id": "coding-b", "name": "Updated coding key",
                  "check_kind": "groq", "api_key": "key-b", "model": "model-b"}
        empty = {faculty: [] for faculty in settings_store.FACULTIES}
        before = dict(empty, Coding=[first], Voice=[])
        after = dict(empty, Coding=[second], Voice=[first])
        worker = _worker(ide_scoped=True)
        with mock.patch.object(settings_store, "load",
                               side_effect=[before, after]):
            first_plan = worker._settings_pool_plan()
            second_plan = worker._settings_pool_plan()
        self.assertEqual(first_plan, [first])
        # Settings are read fresh every turn; the bucket a model sits in
        # no longer matters -- the router ranks every chat model together.
        self.assertEqual(sorted(e["id"] for e in second_plan),
                         ["coding-a", "coding-b"])

    def test_plan_includes_builtin_kind_entries(self):
        entry = {"id": "custom-1", "name": "My Groq", "check_kind": "groq",
                 "api_key": "panel-key", "model": "mix-9", "base_url": ""}
        with mock.patch.object(act_script, "region_pool", lambda role: [entry]):
            plan = _worker(ide_scoped=True)._settings_pool_plan()
        self.assertEqual(plan, [entry])

    def test_duplicate_panel_entries_are_collapsed_once(self):
        """with the env tier gone there's nothing to dedup against env;
        identical (kind, key, model) panel entries still collapse inside
        one reply's plan so the same credential isn't dialed twice."""
        entry = {"id": "custom-1", "name": "My Groq", "check_kind": "groq",
                 "api_key": "same-key", "model": "mix-9", "base_url": ""}
        dup = dict(entry, id="custom-2")
        with mock.patch.object(act_script, "region_pool", lambda role: [entry, dup]):
            plan = _worker(ide_scoped=True)._settings_pool_plan()
        self.assertEqual(plan, [entry])

    def test_custom_generic_entries_are_in_the_shared_ide_plan(self):
        entry = {"id": "custom-9", "name": "OpenRouter", "check_kind": "generic_http",
                 "api_key": "sk-x", "model": "some/model", "base_url": "https://x/v1"}
        with mock.patch.object(act_script, "region_pool", lambda role: [entry]):
            plan = _worker(ide_scoped=True)._settings_pool_plan()
        self.assertEqual(plan, [entry])

    def _post_capture(self, reply_text):
        import requests
        sent = []

        class _Resp:
            status_code = 200
            headers = {}

            def json(self):
                return {"choices": [{"message": {"role": "assistant",
                                                 "content": reply_text}}]}

        def _fake(url, json=None, headers=None, timeout=None):
            sent.append((url, json))
            return _Resp()
        return mock.patch.object(requests, "post", _fake), sent

    def test_ide_worker_sends_generic_models_through_the_harness_with_ide_tools(self):
        entry = {"id": "custom-9", "name": "OpenRouter",
                 "check_kind": "generic_http", "api_key": "sk-x",
                 "model": "some/model", "base_url": "https://x/v1"}
        worker = _worker("create a file", ide_scoped=True)
        patch, sent = self._post_capture("created it")
        with mock.patch.object(act_script, "region_pool", lambda role: [entry]), \
                mock.patch.object(ov, "_ide_act_script_protocol",
                                  return_value=(False, "")), \
                mock.patch.object(memory, "build_context_block", lambda q: ""), patch:
            out = _run(worker)
        self.assertEqual(out.get("ok"), "created it")
        url, body = sent[0]
        self.assertEqual(url, "https://x/v1/chat/completions")
        self.assertEqual(body["model"], "some/model")
        names = [t["function"]["name"] for t in body.get("tools", [])]
        self.assertTrue(names, "a generic model gets NATIVE tools now")
        self.assertTrue(all(n.startswith("ide_") for n in names), names)

    def test_summarize_only_never_executes_generic_tool_markup(self):
        entry = {"id": "custom-9", "name": "OpenRouter",
                 "check_kind": "generic_http", "api_key": "sk-x",
                 "model": "some/model", "base_url": "https://x/v1"}
        worker = _worker("summarize", ide_scoped=False)
        worker._summarize_only = True
        worker._harness_plan = lambda: [entry]
        patch, sent = self._post_capture(
            'summary only <tool_call>{"name": "web_search", "arguments": '
            '{"query": "x"}}</tool_call>')
        with patch, mock.patch.object(agent_tools, "call_tool",
                                      side_effect=AssertionError(
                                          "summary must not execute tools")):
            result = worker._run_harness()
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "summary only")
        self.assertNotIn("tools", sent[0][1])


class RunChainTests(unittest.TestCase):
    """run() uses the shared pool for every surface."""

    def setUp(self):
        _app()
        ov._provider_last_connectivity_failure.clear()

    def _panel(self, entries):
        return mock.patch.object(act_script, "region_pool", lambda role: entries)

    def test_ide_can_use_a_model_previously_matched_to_voice(self):
        voice_entry = {"id": "voice-only", "name": "Voice key",
                       "check_kind": "groq", "api_key": "voice-key",
                       "model": "voice-model"}
        worker = _worker(ide_scoped=True)
        with self._panel([voice_entry]), \
                per_entry(lambda t: (True, "shared model answer", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(worker)
        self.assertEqual(out.get("ok"), "shared model answer")

    def test_circle_can_use_a_model_previously_matched_to_coding(self):
        coding_entry = {"id": "coding-only", "name": "Coding key",
                        "check_kind": "groq", "api_key": "coding-key",
                        "model": "coding-model"}
        worker = _worker(ide_scoped=False)
        with self._panel([coding_entry]), \
                per_entry(lambda t: (True, "shared model answer", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(worker)
        self.assertEqual(out.get("ok"), "shared model answer")

    def test_panel_key_is_attempted_first_and_succeeds(self):
        entry = {"id": "custom-1", "name": "My Groq", "check_kind": "groq",
                 "api_key": "panel-key", "model": "mix-9", "base_url": ""}
        w = _worker(ide_scoped=True)
        seen = []
        with self._panel([entry]), \
                mock.patch.object(ov, "_ide_act_script_protocol",
                                  return_value=(False, "")), \
                per_entry(lambda t: seen.append((t.entry["api_key"], t.entry["model"]))
                          or (True, "built it!", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(w)
        self.assertEqual(out.get("ok"), "built it!")
        self.assertEqual(seen, [("panel-key", "mix-9")])
        self.assertNotIn("err", out)

    def test_panel_failure_moves_on_to_the_next_panel_entry_in_order(self):
        """No env tier exists anymore: a failing panel entry is recorded
        and the harness moves on to the NEXT panel entry in order."""
        entry1 = {"id": "custom-1", "name": "My Groq", "check_kind": "groq",
                  "api_key": "panel-key-1", "model": "m1", "base_url": ""}
        entry2 = {"id": "custom-2", "name": "My Mistral", "check_kind": "mistral",
                  "api_key": "panel-key-2", "model": "m2", "base_url": ""}
        w = _worker(ide_scoped=False)
        order = []

        def _answer(turn):
            order.append(turn.entry["id"])
            if turn.entry["id"] == "custom-1":
                return False, None, "⚠️ My Groq: down."
            return True, "second panel answer", None

        with self._panel([entry1, entry2]), per_entry(_answer), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(w)
        self.assertEqual(out.get("ok"), "second panel answer")
        self.assertEqual(order, ["custom-1", "custom-2"])

    def test_gate_does_not_short_circuit_with_coding_only_config(self):
        entry = {"id": "custom-1", "name": "My Mistral", "check_kind": "mistral",
                 "api_key": "coding-key", "model": "m", "base_url": ""}
        w = _worker(ide_scoped=True)
        with mock.patch.object(act_script, "region_pool",
                               lambda role: [entry] if role == "coding" else []), \
                per_entry(lambda t: (True, "coding done", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(w)
        self.assertEqual(out.get("ok"), "coding done")
        self.assertNotIn("No API key found", out.get("err", ""))

    def test_a_failing_key_is_dialed_once_per_turn(self):
        """The plan dedupes by (kind, key, model): a key that already
        failed this turn is never re-tried dressed as another entry."""
        entry = {"id": "custom-1", "name": "My Groq", "check_kind": "groq",
                 "api_key": "panel-key", "model": "m", "base_url": ""}
        twin = dict(entry, id="custom-1b", name="Same key again")
        w = _worker(ide_scoped=False)
        calls = []
        with self._panel([entry, twin]), \
                per_entry(lambda t: calls.append(t.entry["id"]) or (False, None, "⚠️ down.")), \
                mock.patch.object(memory, "build_context_block", lambda q: ""):
            out = _run(w)
        self.assertEqual(calls, ["custom-1"])
        self.assertIn("down", out.get("err", ""))


class PlanRegionTests(unittest.TestCase):
    """The whole plan (ranked + last-resort) is region-aware per surface."""

    def setUp(self):
        _app()

    def _roles(self, worker):
        roles = []
        with mock.patch.object(act_script, "region_pool",
                               lambda role, *a: roles.append(role) or []):
            worker._harness_plan()
        return set(roles)

    def test_ide_plan_draws_from_coding_region(self):
        self.assertEqual(self._roles(_worker(ide_scoped=True)), {"coding"})

    def test_circle_plan_draws_from_voice_region(self):
        self.assertEqual(self._roles(_worker(ide_scoped=False)), {"voice"})


class ContinuityTests(unittest.TestCase):
    """A follow-up message keeps the previous task in view."""

    def setUp(self):
        _app()
        ov._provider_last_connectivity_failure.clear()
        memory._clear_recent_turns()

    def tearDown(self):
        memory._clear_recent_turns()

    _PANEL = {"id": "panel-gemini", "name": "Gemini", "check_kind": "gemini",
              "api_key": "panel-key", "model": "gemini-x", "base_url": ""}

    def test_ide_turn_sees_the_previous_exchange(self):
        memory.remember_recent_turn("user", "build me a snake game")
        memory.remember_recent_turn("friday", "Wrote snake.py (214 lines).")
        w = _worker("continue", ide_scoped=True)
        prompts = []
        with mock.patch.object(act_script, "region_pool",
                               lambda role: [self._PANEL] if role == "coding" else []), \
                per_entry(lambda t: prompts.append(t.system)
                          or (True, "Continuing the snake game now.", None)), \
                mock.patch.object(memory, "embed_text", side_effect=Exception("offline")), \
                mock.patch.object(agent_tools, "get_environment_snapshot",
                                  side_effect=lambda: ""):
            out = _run(w)
        self.assertEqual(out.get("ok"), "Continuing the snake game now.")
        self.assertEqual(len(prompts), 1)
        self.assertIn("build me a snake game", prompts[0])
        self.assertIn("Wrote snake.py", prompts[0])

    def test_ide_turn_still_skips_the_screen_snapshot(self):
        w = _worker("continue", ide_scoped=True)
        with mock.patch.object(act_script, "region_pool",
                               lambda role: [self._PANEL] if role == "coding" else []), \
                per_entry(lambda t: (True, "ok", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""), \
                mock.patch.object(agent_tools, "get_environment_snapshot",
                                  side_effect=AssertionError(
                                      "screen snapshot must not run for IDE turns")):
            out = _run(w)
        self.assertEqual(out.get("ok"), "ok")

    def test_circle_turn_still_gets_its_screen_snapshot(self):
        w = _worker("what's open?", ide_scoped=False)
        snapshots = []
        with mock.patch.object(act_script, "region_pool",
                               lambda role: [self._PANEL] if role == "voice" else []), \
                per_entry(lambda t: (True, "ok", None)), \
                mock.patch.object(memory, "build_context_block", lambda q: ""), \
                mock.patch.object(agent_tools, "get_environment_snapshot",
                                  side_effect=lambda: snapshots.append(True) or "screen state"):
            out = _run(w)
        self.assertEqual(out.get("ok"), "ok")
        self.assertEqual(snapshots, [True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
