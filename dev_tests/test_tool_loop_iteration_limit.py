"""Regression test for the tool-use step ceiling -- now the harness Budget.

Triggered by a real, reported failure: asking the IDE's embedded "Friday
AI Chat" panel (ide_scoped=True) to "build me a frontend code of an
ecommerce website" returned "Reached the tool-call limit before
finishing" -- the old hardcoded max_iterations=5 was nowhere near enough
for a genuine multi-file build (fetch a skill doc, read/list the
workspace, then a create+write pair per file).

Since Follow-up 33 the per-provider loops (Gemini/Groq/Mistral and the
text bridge) are gone; every model runs through harness/loop.py, whose
limits live in harness.Budget. Covers:

  A. Budget.chat() / Budget.ide() -- both comfortably higher than the old
     5, and the IDE ceiling substantially higher than the chat one.
  B. The loop itself -- stops the instant the model returns a plain-text
     answer, executes every call and feeds the result back, and only
     closes out at the limit if the cap is actually hit (with tools OFF
     for that close-out, and an honest summary when it is empty).
  C. AIWorker hands the IDE budget to IDE runs and the chat budget to
     everything else -- proven from the real RunConfig it builds.
  D. The exact reported scenario end to end: a 12-round "build an
     ecommerce site" run fails under a 5-step cap and succeeds under the
     IDE budget.

    QT_QPA_PLATFORM=offscreen python3 dev_tests/test_tool_loop_iteration_limit.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("FRIDAY_TRACE", "0")

from PySide6.QtWidgets import QApplication  # noqa: E402

import agent_overlay as ov  # noqa: E402
import agent_tools  # noqa: E402
import harness  # noqa: E402
from _harness_fakes import call, reply, scripted  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


WRITES = []
_orig_write = agent_tools.TOOL_FUNCTIONS.get("ide_write_file")
agent_tools.TOOL_FUNCTIONS["ide_write_file"] = (
    lambda **kw: WRITES.append(kw.get("path")) or f"Wrote {kw.get('path')}")


def _run(replies, budget, ide_scoped=True):
    with scripted(replies) as model:
        r = harness.run(harness.RunConfig(
            system="sys", prompt="build me an ecommerce frontend",
            plan=[{"id": "m", "name": "M"}], ide_scoped=ide_scoped, budget=budget))
    return r, model.seen


def part_a_budgets():
    print("\n--- Part A: Budget ceilings ---")
    chat, ide = harness.Budget.chat(), harness.Budget.ide()
    check("chat budget is comfortably higher than the old hardcoded 5", chat.max_steps > 5)
    check("IDE budget is substantially higher than chat (build work needs more "
          "round trips)", ide.max_steps >= chat.max_steps * 2 and ide.max_steps >= 20)
    check("IDE budget also allows far more tool calls and time",
          ide.max_tool_calls > chat.max_tool_calls and ide.max_seconds > chat.max_seconds)


def part_b_loop_mechanics():
    print("\n--- Part B: loop mechanics ---")
    WRITES.clear()
    r, seen = _run([reply("Here is your answer.")], harness.Budget(max_steps=5))
    check("a plain-text reply ends the run at once (1 model call)",
          r.ok and r.text == "Here is your answer." and len(seen) == 1)

    WRITES.clear()
    r, seen = _run([reply("", call("ide_write_file", path="a.html", content="x")),
                    reply("Built a.html.")], harness.Budget(max_steps=5))
    check("a call is executed and its result is fed back",
          WRITES == ["a.html"] and r.text == "Built a.html."
          and "Wrote a.html" in seen[1][1][1][3][0])

    WRITES.clear()
    forever = [reply("", call("ide_write_file", path=f"f{i}.html", content="x"))
               for i in range(3)] + [reply("Stopped: f0-f2 written, more left.")]
    r, seen = _run(forever, harness.Budget(max_steps=3))
    check("at the cap the run closes out with tools OFF",
          r.stop_reason == "step" and seen[-1][2] is True)
    check("...and the model's honest close-out is the reply",
          r.text == "Stopped: f0-f2 written, more left." and WRITES == ["f0.html", "f1.html",
                                                                         "f2.html"])

    WRITES.clear()
    forever = [reply("", call("ide_write_file", path=f"g{i}.html", content="x"))
               for i in range(3)] + [reply("")]
    r, _ = _run(forever, harness.Budget(max_steps=3))
    check("an empty close-out still gets a truthful summary of what ran",
          "ide_write_file" in r.text and "step limit" in r.text)


def part_c_worker_budgets():
    print("\n--- Part C: AIWorker picks the right budget ---")
    QApplication.instance() or QApplication(sys.argv)
    ide = ov.AIWorker("build it", parent=None, ide_scoped=True)
    chat = ov.AIWorker("hello", parent=None, chat_surface=True)
    for w in (ide, chat):
        w._system_prompt = lambda: "sys"
        w._harness_plan = lambda: []
    cfg_ide = ide._harness_config()
    cfg_chat = chat._harness_config()
    check("IDE runs get Budget.ide()", cfg_ide.budget.max_steps == harness.Budget.ide().max_steps
          and cfg_ide.surface == "ide" and cfg_ide.ide_scoped)
    check("Chat runs get Budget.chat()",
          cfg_chat.budget.max_steps == harness.Budget.chat().max_steps
          and cfg_chat.surface == "chat" and not cfg_chat.ide_scoped)


def part_d_reported_scenario():
    print("\n--- Part D: the reported ecommerce build ---")
    files = ["index.html", "style.css", "app.js", "cart.js", "product.html", "cart.html",
             "checkout.html", "data.json", "README.md", "favicon.svg", "about.html"]

    def script():
        return ([reply("", call("ide_get_dev_skill"))]
                + [reply(f"Writing {f}", call("ide_write_file", path=f, content="x"))
                   for f in files]
                + [reply("The ecommerce frontend is built: 11 files.")])

    agent_tools.TOOL_FUNCTIONS.setdefault("ide_get_dev_skill", lambda **kw: "skill")
    WRITES.clear()
    r_old, _ = _run(script(), harness.Budget(max_steps=5))
    check("under the OLD cap of 5 this realistic build does not finish",
          r_old.stop_reason == "step" and len(WRITES) < len(files))
    WRITES.clear()
    r_new, seen = _run(script(), harness.Budget.ide())
    check("under the IDE budget the same build completes with the model's own reply",
          r_new.ok and r_new.text == "The ecommerce frontend is built: 11 files."
          and WRITES == files)
    check("...using exactly the 13 model calls the script needed", len(seen) == 13)


if __name__ == "__main__":
    try:
        part_a_budgets()
        part_b_loop_mechanics()
        part_c_worker_budgets()
        part_d_reported_scenario()
    finally:
        if _orig_write:
            agent_tools.TOOL_FUNCTIONS["ide_write_file"] = _orig_write
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.exit(1 if n_fail else 0)
