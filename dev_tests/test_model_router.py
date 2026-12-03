#!/usr/bin/env python3
"""Friday's automatic model router (follow-up 31).

Product rules proven here:
  * Settings -> Keys & Connect is the ONLY source of models and keys:
    no built-in Gemini/Groq/Mistral model names, no .env loader, no
    environment-variable keys (chat, Tavily or embeddings).
  * Friday ranks the added models per step: fast ones for classify/chat,
    the strongest for planning/review, strong + tool calling for coding,
    vision models when images are attached; measured scores beat
    estimates; unhealthy models sink.
  * A failing model moves Friday on to the next best, with a short note
    in the progress messages.
  * With one model it still works and says plainly that reviews aren't
    independent.

No network: dispatch functions and model scores are stubbed.
"""

import copy
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import model_router as mr  # noqa: E402


def _e(id_, model, kind="generic_http", status="unknown", **extra):
    entry = {"id": id_, "name": id_.title(), "model": model, "check_kind": kind,
             "api_key": "k-" + id_, "base_url": "https://x/v1", "status": status}
    entry.update(extra)
    return entry


def _fixed_scores(table):
    """Patch model_rank so `table` {model: (percentile, source)} is the truth."""
    import model_rank

    def percentile(model, kind="text"):
        hit = table.get(model)
        return None if hit is None else hit[0]

    def score_for(model, kind="text", estimates=True):
        hit = table.get(model)
        return None if hit is None else (hit[0], hit[1])

    return mock.patch.multiple(model_rank, percentile=percentile, score_for=score_for)


class ProfileRankingTests(unittest.TestCase):
    def setUp(self):
        mr.reset_health()

    def test_fast_steps_prefer_light_models_and_strong_steps_prefer_strong(self):
        flash = _e("flash", "gemini-2.5-flash")
        pro = _e("pro", "gemini-2.5-pro")
        with _fixed_scores({"gemini-2.5-flash": (60, "aa"), "gemini-2.5-pro": (80, "aa")}):
            self.assertEqual(mr.rank("classify", [pro, flash])[0]["id"], "flash")
            self.assertEqual(mr.rank("voice", [pro, flash])[0]["id"], "flash")
            self.assertEqual(mr.rank("reasoning", [flash, pro])[0]["id"], "pro")
            self.assertEqual(mr.rank("planning", [flash, pro])[0]["id"], "pro")

    def test_fast_profile_still_weighs_quality(self):
        tiny = _e("tiny", "llama-3.2-1b")
        flash = _e("flash", "gemini-2.5-flash")
        with _fixed_scores({"llama-3.2-1b": (3, "aa"), "gemini-2.5-flash": (60, "aa")}):
            self.assertEqual(mr.rank("classify", [tiny, flash])[0]["id"], "flash")

    def test_coding_prefers_code_models_and_native_tools(self):
        general = _e("general", "some-chat-model")
        coder = _e("coder", "qwen3-coder")
        with _fixed_scores({}):
            self.assertEqual(mr.rank("coding", [general, coder])[0]["id"], "coder")
        native = _e("native", "some-chat-model", kind="groq")
        custom = _e("custom", "some-chat-model")
        with _fixed_scores({}):
            self.assertEqual(mr.rank("coding", [custom, native])[0]["id"], "native")

    def test_measured_beats_a_similar_estimate(self):
        measured = _e("measured", "model-a")
        estimated = _e("estimated", "model-b")
        with _fixed_scores({"model-a": (60, "aa"), "model-b": (64, "price")}):
            self.assertEqual(mr.rank("reasoning", [estimated, measured])[0]["id"],
                             "measured")

    def test_ties_keep_the_order_the_user_added(self):
        a, b, c = _e("a", "alpha-model"), _e("b", "beta-model"), _e("c", "gamma-model")
        with _fixed_scores({}):
            self.assertEqual([e["id"] for e in mr.rank("reasoning", [a, b, c])],
                             ["a", "b", "c"])

    def test_images_prefer_models_that_can_see(self):
        text_only = _e("oss", "openai/gpt-oss-120b")
        vision = _e("vis", "gpt-4o")
        with _fixed_scores({"openai/gpt-oss-120b": (70, "aa"), "gpt-4o": (50, "aa")}):
            self.assertEqual(mr.rank("voice", [text_only, vision])[0]["id"], "oss")
            self.assertEqual(
                mr.rank("voice", [text_only, vision], needs=("image_input",))[0]["id"],
                "vis")

    def test_non_chat_models_drop_out_unless_nothing_else(self):
        embed = _e("embed", "text-embedding-004")
        chat = _e("chat", "some-chat-model")
        with _fixed_scores({}):
            self.assertEqual([e["id"] for e in mr.rank("voice", [embed, chat])], ["chat"])
            self.assertEqual([e["id"] for e in mr.rank("voice", [embed])], ["embed"])


class HealthTests(unittest.TestCase):
    def setUp(self):
        mr.reset_health()

    def test_failed_check_sinks_a_model(self):
        good = _e("good", "model-a", status="connected")
        bad = _e("bad", "model-a", status="error")
        with _fixed_scores({}):
            self.assertEqual(mr.rank("reasoning", [bad, good])[0]["id"], "good")

    def test_recent_failure_sinks_and_success_restores(self):
        first, second = _e("first", "model-a"), _e("second", "model-a")
        with _fixed_scores({}):
            mr.record_failure("first", "429")
            self.assertEqual(mr.rank("reasoning", [first, second])[0]["id"], "second")
            mr.record_success("first")
            self.assertEqual(mr.rank("reasoning", [first, second])[0]["id"], "first")


class PickTests(unittest.TestCase):
    def test_pick_honours_exclude_and_rotates_after(self):
        self.assertEqual(mr.pick(["a", "b", "c"], exclude={"a"}), ("b", False))
        self.assertEqual(mr.pick(["a", "b", "c"], after="a"), ("b", False))
        self.assertEqual(mr.pick(["a", "b"], after="b"), ("a", False))

    def test_pick_flags_degraded_when_independence_is_impossible(self):
        self.assertEqual(mr.pick(["a"], exclude={"a"}), ("a", True))
        self.assertEqual(mr.pick([], exclude={"a"}), (None, True))


class ActScriptRoutingTests(unittest.TestCase):
    """call_model / next_provider over a stubbed Settings store."""

    def setUp(self):
        import act_script
        import settings_store
        self.act = act_script
        self.store = settings_store
        mr.reset_health()
        self._load = settings_store.load
        self._dispatch = act_script._DISPATCH
        self.notes = []
        act_script.set_route_note_sink(self.notes.append)

    def tearDown(self):
        self.store.load = self._load
        self.act._DISPATCH = self._dispatch
        self.act.set_route_note_sink(None)
        mr.reset_health()

    def _install(self, entries, behaviour):
        data = {fac: [] for fac in self.store.FACULTIES}
        data["Thinking"] = entries
        self.store.load = lambda: copy.deepcopy(data)
        self.calls = []

        def dispatch(entry, system, user, model):
            self.calls.append((entry["id"], model))
            return behaviour(entry, model)
        self.act._DISPATCH = {"generic_http": dispatch}

    def test_failure_moves_to_the_next_best_with_a_progress_note(self):
        def behaviour(entry, model):
            if entry["id"] == "first":
                raise RuntimeError("HTTP 429 rate limit")
            return "answer from second"
        self._install([_e("first", "model-a"), _e("second", "model-b")], behaviour)
        with _fixed_scores({}):
            result = self.act.call_model("reasoning", "first", "sys", "usr")
        self.assertTrue(result.ok)
        self.assertEqual(result.provider, "second")
        self.assertEqual(self.calls, [("first", "model-a"), ("second", "model-b")])
        self.assertTrue(any("First didn't answer" in n and "switched to Second" in n
                            for n in self.notes), self.notes)
        self.assertEqual(mr.recent_failures("first"), 1)

    def test_each_entry_is_called_with_its_own_model_only(self):
        def behaviour(entry, model):
            raise RuntimeError("model retired")
        self._install([_e("only", "my-model")], behaviour)
        with _fixed_scores({}):
            result = self.act.call_model("reasoning", "only", "sys", "usr")
        self.assertFalse(result.ok)
        self.assertEqual(self.calls, [("only", "my-model")])

    def test_one_model_still_works_and_says_reviews_are_not_independent(self):
        self._install([_e("solo", "model-a")], lambda e, m: "fine")
        with _fixed_scores({}):
            self.assertTrue(self.act._single_model_notice())
            reviewer, degraded = self.act.next_provider(
                "reasoning", after="solo", exclude={"solo"})
        self.assertEqual((reviewer, degraded), ("solo", True))
        self.assertTrue(any("aren't independent" in n for n in self.notes), self.notes)

    def test_reviewer_differs_from_producer_with_two_models(self):
        self._install([_e("a", "model-a"), _e("b", "model-b")], lambda e, m: "x")
        with _fixed_scores({}):
            self.assertFalse(self.act._single_model_notice())
            reviewer, degraded = self.act.next_provider("reasoning", exclude={"a"})
        self.assertEqual((reviewer, degraded), ("b", False))

    def test_no_models_gives_the_settings_message(self):
        self._install([], lambda e, m: "x")
        result = self.act.call_model("reasoning", None, "sys", "usr")
        self.assertFalse(result.ok)
        self.assertIn("Keys & Connect", result.error)

    def test_step_lines_name_the_model(self):
        self._install([_e("first", "model-a")], lambda e, m: "x")
        self.assertEqual(self.act._step_model_label({"provider": "first"}), "First")
        self.assertEqual(self.act._step_model_label({}), "")


class NoBuiltInsTests(unittest.TestCase):
    def test_act_script_has_no_builtin_models_or_env_loader(self):
        import act_script
        for name in ("GEMINI_MODEL", "GEMINI_FALLBACK_MODELS", "GROQ_MODEL",
                     "GROQ_FALLBACK_MODELS", "MISTRAL_MODEL", "MISTRAL_FALLBACK_MODELS",
                     "_BUILTIN_FALLBACK_MODELS", "_load_env_file", "ROLE_FACULTY"):
            self.assertFalse(hasattr(act_script, name), name)

    def test_agent_overlay_has_no_builtin_models_or_env_loader(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "agent_overlay.py")
        with open(path, encoding="utf-8") as f:
            source = f.read()
        for name in ("GEMINI_MODEL =", "FALLBACK_MODELS =", "GROQ_MODEL =",
                     "MISTRAL_MODEL =", "def _load_env_file", "_load_env_file()"):
            self.assertNotIn(name, source)

    def test_default_settings_never_read_environment_keys(self):
        import settings_store
        env = {"TAVILY_API_KEY": "env-t", "GEMINI_API_KEY": "env-g",
               "MISTRAL_API_KEY": "env-m", "GROQ_API_KEY": "env-q"}
        with mock.patch.dict(os.environ, env):
            data = settings_store._default_data()
        keys = {e.get("api_key") for entries in data.values() for e in entries}
        self.assertFalse(keys & set(env.values()), keys)

    def test_settings_checks_need_the_entrys_own_model(self):
        """No built-in model for a Check: an entry without a model name is
        reported, never pinged with a substitute model."""
        import types
        import settings_checks
        fake_groq = types.ModuleType("groq")
        created = []

        class _Groq:
            def __init__(self, api_key=None, **kw):
                created.append(api_key)
        fake_groq.Groq = _Groq
        with mock.patch.dict(sys.modules, {"groq": fake_groq}):
            ok, detail = settings_checks.check_groq(
                {"api_key": "k", "model": "", "check_kind": "groq"})
        self.assertFalse(ok)
        self.assertIn("model name", detail.lower())

class AIWorkerFallbackTests(unittest.TestCase):
    """The real AIWorker turn: the best model fails, the next answers, and
    a short note goes to the Chat panel's progress feed (routeNote)."""

    def test_chat_turn_switches_models_with_a_note(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(sys.argv)
        import act_script
        import agent_overlay as ov
        import memory
        mr.reset_health()
        ov._provider_last_connectivity_failure.clear()
        first = _e("first", "model-a", kind="groq")
        second = _e("second", "model-b", kind="groq")
        worker = ov.AIWorker("hello there", parent=None, chat_surface=True)
        notes, out = [], {}
        worker.routeNote.connect(notes.append)
        worker.succeeded.connect(lambda t: out.setdefault("ok", t))
        worker.failed.connect(lambda t: out.setdefault("err", t))

        def attempt(turn):
            if turn.entry["id"] == "first":
                return False, None, "⏳ Groq rate limit hit."
            return True, "hi from second", None
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from _harness_fakes import per_entry
        with mock.patch.object(act_script, "region_pool", lambda role: [first, second]), \
                per_entry(attempt), \
                mock.patch.object(memory, "build_context_block", lambda q: ""), \
                mock.patch.object(worker, "_load_environment_context", lambda: None):
            worker.run()
        self.assertEqual(out.get("ok"), "hi from second", out)
        self.assertEqual(worker.answered_by, "Second")
        self.assertTrue(any("First didn't answer" in n and "switched to Second" in n
                            for n in notes), notes)
        self.assertEqual(mr.recent_failures("first"), 1)
        mr.reset_health()


if __name__ == "__main__":
    unittest.main(verbosity=1)
