#!/usr/bin/env python3
"""A completed build must never surface as "(empty response)".

Regression for a real incident: an IDE build turn (write requirements,
install attempts) ended with the model returning a completely empty
final message, and the chat panel displayed the literal placeholder
"(empty response)" -- no summary, no explanation, no next step.

Since Follow-up 33 every model runs through ONE harness
(harness/loop.py), so both coordinates of the fix are proven there,
for every provider at once:

  1. Recovery: an empty final message is not accepted as an answer --
     the model gets at most two explicit "your last message was empty,
     close out properly" notes, and its summary becomes the reply.
  2. Honest fallback: if even the recovery comes back empty, the reply
     is built from the REAL tool results of the turn -- counts, tool
     names, the last returned line -- and says plainly that the closing
     reply was empty and how to proceed. Its opening words are what
     the IDE chat's auto-continue (agent_overlay._is_empty_model_reply)
     looks for.

Run:
    QT_QPA_PLATFORM=offscreen python3 dev_tests/test_empty_final_reply.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("FRIDAY_TRACE", "0")

import harness  # noqa: E402
from _harness_fakes import call, reply, scripted  # noqa: E402


class RecoveryTests(unittest.TestCase):
    """The harness nudges an empty final reply into a real summary."""

    def setUp(self):
        import agent_tools
        self.at = agent_tools
        self._orig = agent_tools.TOOL_FUNCTIONS.get("ide_write_file")
        agent_tools.TOOL_FUNCTIONS["ide_write_file"] = lambda **kw: "Wrote game.py"
        agent_tools.set_ide_task_step_handler(None)

    def tearDown(self):
        if self._orig:
            self.at.TOOL_FUNCTIONS["ide_write_file"] = self._orig

    def _run(self, replies, ide_scoped=True):
        with scripted(replies) as model:
            r = harness.run(harness.RunConfig(
                system="sys", prompt="build a game", plan=[{"id": "m", "name": "M"}],
                ide_scoped=ide_scoped, budget=harness.Budget.ide()))
        return r, model.seen

    def test_empty_final_is_nudged_into_a_real_summary(self):
        r, seen = self._run([
            reply("writing the game first", call("ide_write_file", path="game.py",
                                                 content="x")),
            reply(""),                              # <- the failure mode
            reply("All set: game.py is written."),  # <- the recovery
        ])
        self.assertTrue(r.ok)
        self.assertEqual(r.text, "All set: game.py is written.")
        self.assertEqual(len(seen), 3)
        nudge = seen[2][1][-1]
        self.assertEqual(nudge[0], "note")
        self.assertIn("came back completely empty", nudge[1])
        self.assertIn("anything still blocked", nudge[1])

    def test_repeat_empty_recovery_uses_transcript_fallback(self):
        r, seen = self._run([
            reply("", call("ide_write_file", path="game.py", content="x")),
            reply(""), reply(""), reply(""),
        ])
        self.assertEqual(len(seen), 4)  # exactly two nudges, no more
        self.assertTrue(r.ok)
        self.assertIn("closing reply came back empty", r.text)
        self.assertIn("1 action", r.text)
        self.assertIn("ide_write_file", r.text)
        self.assertIn("Wrote game.py", r.text)
        self.assertNotIn("(empty response)", r.text)
        import agent_overlay
        self.assertTrue(agent_overlay._is_empty_model_reply(r.text),
                        "the IDE auto-continue must recognize this reply")

    def test_barely_empty_turn_gets_the_plain_fallback(self):
        r, seen = self._run([reply(""), reply(""), reply("")])
        import agent_overlay
        self.assertEqual(r.text, agent_overlay.EMPTY_REPLY_FALLBACK_NO_TRANSCRIPT)
        self.assertIn("without any text", r.text)
        self.assertTrue(agent_overlay._is_empty_model_reply(r.text))

    def test_non_empty_final_never_triggers_a_nudge(self):
        r, seen = self._run([
            reply("", call("ide_write_file", path="game.py", content="x")),
            reply("The game is built."),
        ])
        self.assertEqual(r.text, "The game is built.")
        self.assertEqual(len(seen), 2)

    def test_chat_surface_gets_the_same_recovery(self):
        r, seen = self._run([reply(""), reply("Here you go.")], ide_scoped=False)
        self.assertEqual(r.text, "Here you go.")
        self.assertIn("completely empty", seen[1][1][-1][1])


class SharedConstantTests(unittest.TestCase):
    def test_agent_overlay_and_harness_agree_on_the_empty_text(self):
        import agent_overlay
        from harness import loop
        self.assertEqual(agent_overlay.EMPTY_REPLY_FALLBACK_NO_TRANSCRIPT,
                         loop.EMPTY_REPLY_TEXT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
