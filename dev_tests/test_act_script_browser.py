#!/usr/bin/env python3
"""The Browser Act Script (follow-up 32).

Product rules proven here:
  * Friday picks the task kind (Look up / Research and compare / Do on a
    site / Check a web page) and the effort (Quick / Guided / Deep)
    himself; "go deep" / "just do it quickly" in the user's words win.
  * Steps: Understand -> Plan -> Act (one action per call) -> Check ->
    Recover (2 retries, then stop and leave the page open) -> Ask first ->
    Report with proof.
  * Ask first before submitting ANY form (a site's own search box
    excepted, and the report says so), paying, buying, sending, posting,
    deleting, changing settings, accepting terms.
  * Never types a password; signs in only with the saved-login tool.
  * "Done" needs evidence that is really on the page; research facts come
    only from pages actually read (1 / 2+ / 3+ by effort); Deep is
    reviewed by a different model.
  * 30 steps, then ask whether to continue.
  * Clear stop when Browser control / Web research / Sign in to
    websites is off. The tool is general-purpose (not Agent-Mode-only)
    and disappears with Browser control.
  * Scripts state needs (roles) and never name models.

No network, no real browser: the model and the site are scripted fakes.
"""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp())

import act_script  # noqa: E402
from act_scripts import browser, engine  # noqa: E402


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeModels:
    """Scripted replies per step; records every call's role."""

    def __init__(self, understand=None, plan=None, browse=(), review=None, report="Answer [1]."):
        self.understand = understand or {}
        self.plan = plan if plan is not None else {"steps": [{"do": "open the page", "expect": ""}]}
        self.browse = list(browse)
        self.review = review
        self.report = report
        self.calls = []          # (step, role, exclude)
        self.prompts = []        # Browse user prompts

    def _result(self, step, data):
        provider = {"Review": "model-b"}.get(step, "model-a")
        return act_script.CallResult(ok=True, text=json.dumps(data) if isinstance(data, dict) else data,
                                     provider=provider, model="m")

    def ask_json(self, run, step, role, system, user, exclude=None):
        self.calls.append((step, role, set(exclude or ())))
        if step == "Understand":
            data = self.understand
        elif step == "Plan":
            data = self.plan
        elif step == "Browse":
            self.prompts.append(user)
            if not self.browse:
                data = {"action": "stuck", "args": {"reason": "script ran out"}}
            else:
                nxt = self.browse.pop(0)
                data = nxt(user) if callable(nxt) else nxt
        elif step == "Review":
            data = self.review or {"verdict": "ok", "problems": []}
            if run is not None and exclude and "model-a" in exclude and self.review_same:
                run.degraded_review = True
        else:
            data = {}
        res = self._result(step, data)
        run.models[step] = "Model " + res.provider[-1].upper()
        return data, res

    review_same = False

    def ask_model(self, run, step, role, system, user, exclude=None):
        self.calls.append((step, role, set(exclude or ())))
        res = self._result(step, self.report)
        run.models[step] = "Model A"
        return res

    def roles(self):
        return [(s, r) for s, r, _ in self.calls]

    def patch(self):
        return mock.patch.multiple(engine, ask_json=self.ask_json, ask_model=self.ask_model)


GITHUB_NEW = "https://github.com/new"
GITHUB_REPO = "https://github.com/adam/adams-project"


class FakeSite:
    """The Browser panel + browser_* tools, as far as the script sees them."""

    def __init__(self):
        self.open = False
        self.url = self.title = self.text = ""
        self.controls, self.elements = [], {}
        self.calls = []
        self.fail_clicks = 0
        self.on_click = {"text=Create repository": GITHUB_REPO}
        self.pages = {
            GITHUB_NEW: ("New repository", "Create a new repository\nRepository name\nPublic Private",
                         [{"selector": "#repository_name", "tag": "input", "label": "Repository name"},
                          {"selector": "input[name=\"password\"]", "tag": "input", "type": "password"},
                          {"selector": "text=Create repository", "tag": "button",
                           "label": "Create repository", "submits": True}],
                         {"#repository_name": {"found": True, "tag": "input", "in_form": True},
                          "input[name=\"password\"]": {"found": True, "tag": "input",
                                                     "type": "password", "password": True},
                          "text=Create repository": {"found": True, "tag": "button",
                                                     "text": "Create repository", "submits": True,
                                                     "in_form": True, "search_form": False},
                          "text=Search": {"found": True, "tag": "button", "text": "Search",
                                          "submits": True, "in_form": True, "search_form": True},
                          "input[name=\"q\"]": {"found": True, "tag": "input", "in_form": True,
                                              "search_form": True},
                          "text=Delete this repository": {"found": True, "tag": "a",
                                                          "text": "Delete this repository",
                                                          "href": "https://github.com/adam/x/settings/delete"},
                          "text=Reject all": {"found": True, "tag": "button", "text": "Reject all"},
                          "text=Send": {"found": True, "tag": "button", "text": "Send"},
                          "#repository_name_enter": {"found": True, "in_form": True,
                                                     "search_form": False}}),
            GITHUB_REPO: ("adam/adams-project", "adam/adams-project\nQuick setup — if you've done "
                                                "this kind of thing before", [], {}),
        }

    def go(self, url):
        self.url = url
        self.title, self.text, self.controls, self.elements = self.pages.get(
            url, ("Page", "Some page text here", [], {}))

    # control
    def state(self):
        return {"tabs": [], "current": 1} if self.open else None

    def run_js(self, script, timeout=15, tab_id=None, b=None):
        return {"ok": True, "url": self.url, "title": self.title, "text": self.text,
                "controls": self.controls, "truncated": False}

    def element(self, selector):
        return dict(self.elements.get(selector, {}))

    # browser_* tools
    def browser_navigate(self, url):
        self.calls.append(("navigate", url))
        self.open = True
        self.go(url)
        return f"Navigated to {url}. Title: {self.title!r}"

    def browser_click(self, selector):
        self.calls.append(("click", selector))
        if self.fail_clicks:
            self.fail_clicks -= 1
            return f"Error clicking {selector!r}: no element matches {selector}"
        if selector in self.on_click:
            self.go(self.on_click[selector])
        return f"Clicked {selector!r} (button). Current page is now {self.url!r}."

    def browser_fill(self, selector, text):
        self.calls.append(("fill", selector, text))
        return f"Filled {selector!r} with {text!r}."

    def browser_press_key(self, selector, key):
        self.calls.append(("press", selector, key))
        return f"Pressed {key!r} on {selector!r}. Current page is now {self.url!r}."

    def browser_read_text(self, selector=""):
        self.calls.append(("read", selector))
        return self.text

    def browser_screenshot(self, filename=""):
        self.calls.append(("screenshot", filename))
        return f"Screenshot saved to /tmp/{filename}.png"

    def browser_login(self, site="", username=""):
        self.calls.append(("login", site))
        self.open = True
        return f"Signed in to {site} as adam with the login saved in the user's Profile."

    def browser_go_back(self):
        self.calls.append(("back",))
        return "Went back."

    def browser_wait_for(self, selector, timeout_ms=5000):
        self.calls.append(("wait", selector))
        return f"{selector!r} is now present/visible."

    def browser_get_links(self):
        return "Links: none"

    def browser_get_console_logs(self):
        return "No console output captured since the last navigation."

    def browser_select_option(self, selector, value):
        return f"Selected [{value!r}] in {selector!r}."

    def patch(self):
        return mock.patch.multiple(browser, _tools=lambda: self, _control=lambda: self,
                                   _element=self.element)


def _do_task(**extra):
    base = {"kind": "do", "level": "guided", "done_when": "the new repo's page shows",
            "start_url": GITHUB_NEW, "sites": ["github.com"], "needs_login": "", "question": ""}
    base.update(extra)
    return base


def _clean_runs():
    with engine._RUNS_LOCK:
        engine._RUNS.clear()


class _Base(unittest.TestCase):
    def setUp(self):
        _clean_runs()
        self.allowed = mock.patch.object(browser, "_allowed", lambda tool: True)
        self.allowed.start()
        self.notes = []
        act_script.set_route_note_sink(self.notes.append)

    def tearDown(self):
        self.allowed.stop()
        act_script.set_route_note_sink(None)
        act_script.set_stop_check(None)
        _clean_runs()

    def run_task(self, models, site, task, **kw):
        with models.patch(), site.patch():
            return browser.run(task=task, **kw)

    def resume(self, models, site, out, answer):
        rid = re.search(r'resume_id="([^"]+)"', out).group(1)
        with models.patch(), site.patch():
            return browser.run(resume_id=rid, answer=answer)


# ---------------------------------------------------------------------------
# Kinds and effort
# ---------------------------------------------------------------------------
class KindAndEffortTests(_Base):
    def test_overrides_in_the_users_words_win(self):
        self.assertEqual(engine.detect_override("compare these, go deep please"), engine.DEEP)
        self.assertEqual(engine.detect_override("Be thorough about it"), engine.DEEP)
        self.assertEqual(engine.detect_override("just do it quickly"), engine.QUICK)
        self.assertEqual(engine.detect_override("what's the capital of Peru"), "")

    def test_quick_override_skips_the_plan_and_is_reported(self):
        models = FakeModels(understand=_do_task(level="deep"), browse=[
            {"action": "navigate", "args": {"url": GITHUB_REPO}, "why": "open the repo"},
            {"action": "done", "args": {"summary": "opened", "evidence": "adam/adams-project"}}])
        out = self.run_task(models, FakeSite(), "open my repo, just do it quickly")
        self.assertIn("(Quick,", out)
        self.assertNotIn("Plan", [s for s, _r in models.roles()])

    def test_effort_argument_and_default_levels(self):
        models = FakeModels(understand={"kind": "research"}, browse=[])
        with mock.patch.object(browser.BrowserScript, "observe", lambda self, run: {"hidden": True}):
            out = self.run_task(models, FakeSite(), "best budget laptops")
        self.assertIn("Research and compare (Deep", out)        # research defaults to Deep
        models = FakeModels(understand={"kind": "research"}, browse=[])
        out = self.run_task(models, FakeSite(), "best budget laptops", effort="guided")
        self.assertIn("(Guided", out)

    def test_kind_falls_back_to_a_guess_when_understand_is_unusable(self):
        self.assertEqual(browser._guess_kind("sign in to github and create a repo"), browser.DO)
        self.assertEqual(browser._guess_kind("check that https://x.dev page loads"), browser.CHECK)
        self.assertEqual(browser._guess_kind("compare iPhone vs Pixel"), browser.RESEARCH)
        self.assertEqual(browser._guess_kind("population of Lagos"), browser.LOOKUP)

    def test_four_kinds_with_their_browsers_and_default_levels(self):
        self.assertEqual({k: (v["browser"], v["level"]) for k, v in browser.KINDS.items()}, {
            "lookup": ("hidden", "quick"), "research": ("hidden", "deep"),
            "do": ("visible", "guided"), "check": ("visible", "guided")})
        self.assertEqual(engine.MAX_STEPS, 30)
        self.assertEqual(engine.MAX_RETRIES, 2)


# ---------------------------------------------------------------------------
# Do on a site: ask first, proof, report
# ---------------------------------------------------------------------------
class DoOnASiteTests(_Base):
    def _flow(self):
        return [
            {"action": "navigate", "args": {"url": GITHUB_NEW}, "plan_step": 1, "why": "open New repository"},
            {"action": "fill", "args": {"selector": "#repository_name", "text": "adams-project"},
             "last_step_ok": True, "plan_step": 2},
            {"action": "click", "args": {"selector": "text=Create repository"}, "last_step_ok": True,
             "expect": "\"adam/adams-project\"", "plan_step": 3},
        ]

    def test_submitting_a_form_waits_for_the_users_ok_then_finishes_with_proof(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=self._flow())
        out = self.run_task(models, site, "create a repo named adams project on github")
        self.assertIn("PAUSED", out)
        self.assertIn('click "Create repository"', out)
        self.assertIn("submit a form", out)
        self.assertIn("It will send: Repository name = 'adams-project'", out)   # by its label
        self.assertNotIn(("click", "text=Create repository"), site.calls)
        self.assertEqual(engine.paused_runs(), [re.search(r'resume_id="([^"]+)"', out).group(1)])

        models.browse = [{"action": "done", "last_step_ok": True,
                          "args": {"summary": "Created adams-project",
                                   "evidence": "adam/adams-project"}}]
        out = self.resume(models, site, out, "yes, go ahead")
        self.assertIn(("click", "text=Create repository"), site.calls)
        self.assertTrue(out.startswith("Done: Do on a site (Guided, 3 steps)"), out)
        self.assertIn('Proof on the page: "adam/adams-project"', out)
        self.assertIn(f"Final page: {GITHUB_REPO}", out)
        self.assertIn("Screenshot: /tmp/friday-task-", out)
        self.assertIn("(you OK'd it)", out)
        self.assertEqual(engine.paused_runs(), [])
        # the roles the script asked for -- needs, not models
        roles = dict(models.roles())
        self.assertEqual((roles["Understand"], roles["Plan"], roles["Browse"]),
                         ("understand", "planning", "browse"))
        # progress messages per step, with the model that did it
        self.assertTrue(any(n.startswith("Understood: Do on a site, Guided") for n in self.notes))
        self.assertTrue(any(n.startswith("Plan: 1.") for n in self.notes), self.notes)
        self.assertTrue(any("Step 1/1" in n or "open New repository" in n for n in self.notes))
        self.assertTrue(any("Waiting for your OK" in n for n in self.notes))

    def test_saying_no_skips_the_step_and_stops(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=self._flow())
        out = self.run_task(models, site, "create a repo named adams project on github")
        out = self.resume(models, site, out, "no")
        self.assertNotIn(("click", "text=Create repository"), site.calls)
        self.assertTrue(out.startswith("Stopped: Do on a site"), out)
        self.assertIn("you said not to submit a form", out)
        self.assertIn("the page is still open", out)

    def test_other_answers_become_instructions(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=self._flow())
        out = self.run_task(models, site, "create a repo")
        models.browse = [{"action": "stuck", "args": {"reason": "user wants private"}}]
        self.resume(models, site, out, "make it private first")
        self.assertIn("they answered: make it private first", models.prompts[-1])
        self.assertIn("did NOT approve", models.prompts[-1])
        self.assertNotIn(("click", "text=Create repository"), site.calls)

    def test_done_needs_evidence_that_is_really_on_the_page(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=[
            {"action": "navigate", "args": {"url": GITHUB_NEW}},
            {"action": "done", "args": {"summary": "Created it", "evidence": "Repository created!"}},
            {"action": "done", "args": {"summary": "Created it", "evidence": ""}},
            {"action": "done", "args": {"summary": "Created it", "evidence": "Booked for 7pm"}},
        ])
        out = self.run_task(models, site, "create a repo")
        self.assertTrue(out.startswith("Stopped — stuck"), out)
        self.assertIn("couldn't show proof it was done", out)
        self.assertIn("isn't on the current page", models.prompts[2])
        self.assertNotIn("Proof on the page", out)

    def test_failed_steps_get_two_retries_then_stop_and_leave_the_page_open(self):
        site = FakeSite()
        site.fail_clicks = 5
        click = {"action": "click", "args": {"selector": "text=Settings"}, "why": "open settings"}
        models = FakeModels(understand=_do_task(), browse=[
            {"action": "navigate", "args": {"url": GITHUB_NEW}}, click, click, click, click])
        out = self.run_task(models, site, "open settings")
        self.assertEqual(sum(1 for c in site.calls if c[0] == "click"), 3)   # 1 + 2 retries
        self.assertIn("recovery try 2 of 2", models.prompts[-1])
        self.assertTrue(out.startswith("Stopped — stuck"), out)
        self.assertIn("Why: Error clicking", out)
        self.assertIn(f"still open at {GITHUB_NEW}", out)
        self.assertTrue(any("recovery try 1 of 2" in n for n in self.notes))

    def test_the_models_verdict_on_the_last_step_counts_as_a_failed_check(self):
        site = FakeSite()
        nav = {"action": "navigate", "args": {"url": GITHUB_NEW}, "expect": "\"Welcome back\""}
        models = FakeModels(understand=_do_task(), browse=[
            nav, dict(nav, last_step_ok=False), dict(nav, last_step_ok=False),
            dict(nav, last_step_ok=False)])
        out = self.run_task(models, site, "do it")
        self.assertIn("found on the page now: no", models.prompts[1])
        self.assertIn("[FAILED (the page didn't show what was expected)]", models.prompts[2])
        self.assertIn("recovery try 2 of 2", models.prompts[3])
        self.assertTrue(out.startswith("Stopped — stuck"), out)
        self.assertEqual(sum(1 for c in site.calls if c[0] == "navigate"), 3)   # 1 + 2 retries


class AskFirstTests(_Base):
    def _reason(self, action, site=None):
        site = site or FakeSite()
        site.go(GITHUB_NEW)
        site.open = True
        run = engine.Run(id="t", panel="browser", task="x", kind="do", level="guided")
        with site.patch():
            reason = browser.SCRIPT.ask_first_reason(run, action, site.run_js(""))
        return reason, run

    def test_every_listed_kind_of_action_asks_first(self):
        A = engine.Action
        cases = {
            "submit a form": A("click", {"selector": "text=Create repository"}),
            "delete something": A("click", {"selector": "text=Delete this repository"}),
            "send a message or email": A("click", {"selector": "text=Send"}),
            "submit a form (pressing Enter in it)": A("press", {"selector": "#repository_name_enter",
                                                                "key": "Enter"}),
            "pay or buy": A("navigate", {"url": "https://shop.example.com/checkout"}),
        }
        for want, action in cases.items():
            self.assertEqual(self._reason(action)[0], want, action)
        # by the words on the control, too
        for label, want in (("Place order", "pay or buy"), ("Publish", "post publicly"),
                            ("I agree", "accept terms"), ("Save changes", "change account settings"),
                            ("Pay now", "pay or buy")):
            self.assertEqual(browser._risky_reason(label), want, label)
        # the model's own flag is honoured
        self.assertEqual(self._reason(A("click", {"selector": "text=Next"},
                                        ask_first="accept terms"))[0], "accept terms")

    def test_a_sites_own_search_box_is_the_one_exception_and_is_noted(self):
        reason, run = self._reason(engine.Action("click", {"selector": "text=Search"}))
        self.assertEqual(reason, "")
        self.assertTrue(run.info.get("search_forms"))
        reason, _ = self._reason(engine.Action("press", {"selector": "input[name=\"q\"]", "key": "Enter"}))
        self.assertEqual(reason, "")
        out = browser.SCRIPT._hands_on_report(run, {})
        self.assertIn("site's own search box", out)

    def test_harmless_clicks_do_not_ask(self):
        self.assertEqual(self._reason(engine.Action("click", {"selector": "text=Reject all"}))[0], "")
        self.assertEqual(self._reason(engine.Action("fill", {"selector": "#repository_name"}))[0], "")
        self.assertEqual(self._reason(engine.Action("navigate", {"url": GITHUB_NEW}))[0], "")


class PasswordAndLoginTests(_Base):
    def test_password_fields_are_never_typed_into(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=[
            {"action": "navigate", "args": {"url": GITHUB_NEW}},
            {"action": "fill", "args": {"selector": "input[name=\"password\"]", "text": "hunter2"}},
            {"action": "stuck", "args": {"reason": "x"}}])
        self.run_task(models, site, "sign in")
        self.assertFalse(any(c[0] == "fill" for c in site.calls))
        self.assertIn("Refused: that's a password field", models.prompts[-1])
        self.assertIn("Never type into password fields", models.prompts[-1])

    def test_signing_in_uses_the_saved_login_tool(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(needs_login="github.com"), browse=[
            {"action": "login", "args": {"site": "github.com"}},
            {"action": "navigate", "args": {"url": GITHUB_REPO}, "last_step_ok": True},
            {"action": "done", "args": {"summary": "ok", "evidence": "adam/adams-project"}}])
        out = self.run_task(models, site, "sign in to github and open my repo")
        self.assertIn(("login", "github.com"), site.calls)
        self.assertIn("Signed in with the saved login", out)

    def test_understand_never_asks_for_a_password(self):
        models = FakeModels(understand=_do_task(question="What's your GitHub password?"),
                            browse=[{"action": "stuck", "args": {"reason": "x"}}])
        out = self.run_task(models, FakeSite(), "sign in to github")
        self.assertNotIn("PAUSED", out)


class PauseResumeAndCapTests(_Base):
    def test_a_missing_detail_is_asked_before_any_step(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(question="Which restaurant?"), browse=[
            {"action": "stuck", "args": {"reason": "x"}}])
        out = self.run_task(models, site, "book a table for two")
        self.assertIn("Ask the user: Which restaurant?", out)
        self.assertEqual(site.calls, [])
        self.resume(models, site, out, "Nok by Alara, 8pm")
        self.assertIn("(The user added: Nok by Alara, 8pm)", models.prompts[-1])

    def test_the_model_can_ask_mid_task(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=[
            {"action": "navigate", "args": {"url": GITHUB_NEW}},
            {"action": "ask", "args": {"question": "Public or private?"}}])
        out = self.run_task(models, site, "create a repo")
        self.assertIn("Ask the user: Public or private?", out)
        models.browse = [{"action": "stuck", "args": {"reason": "x"}}]
        self.resume(models, site, out, "private")
        self.assertIn("they answered: private", models.prompts[-1])

    def test_thirty_steps_then_ask_whether_to_continue(self):
        site = FakeSite()
        read = {"action": "read", "args": {"selector": ""}, "last_step_ok": True}
        models = FakeModels(understand=_do_task(), browse=[read] * 40)
        out = self.run_task(models, site, "read everything")
        self.assertIn("I've used 30 steps", out)
        self.assertEqual(sum(1 for c in site.calls if c[0] == "read"), 30)
        out2 = self.resume(models, site, out, "yes keep going")
        self.assertEqual(sum(1 for c in site.calls if c[0] == "read"), 40)     # then the script ran out
        self.assertIn("Stopped — stuck", out2)
        # and "no" stops at the cap
        models = FakeModels(understand=_do_task(), browse=[read] * 31)
        out = self.run_task(models, FakeSite(), "read everything")
        out = self.resume(models, site, out, "no, that's enough")
        self.assertIn("stopped at the 30-step limit", out)

    def test_unknown_or_expired_resume_ids_say_so(self):
        out = browser.run(resume_id="b-nope", answer="yes")
        self.assertIn("no paused browser task", out)

    def test_stop_ends_the_run(self):
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=[
            {"action": "navigate", "args": {"url": GITHUB_NEW}}] * 3)
        act_script.set_stop_check(lambda: True)
        out = self.run_task(models, site, "do it")
        self.assertTrue(out.startswith("Stopped:"), out)
        self.assertIn("you pressed Stop", out)
        self.assertEqual(site.calls, [])


# ---------------------------------------------------------------------------
# Look up / Research
# ---------------------------------------------------------------------------
class _FakeBackground:
    def __init__(self):
        self.reads = []
        self.pages = {f"https://site{i}.com/a": f"Page {i} says the answer is {40 + i}. " * 20
                      for i in range(1, 6)}

    def search_web(self, query):
        return {"results": [{"title": f"Site {i}", "url": f"https://site{i}.com/a",
                             "snippet": "..."} for i in range(1, 6)]}

    def read_page(self, url):
        self.reads.append(url)
        return {"url": url, "title": f"Title {url[12]}", "text": self.pages[url]}


class ResearchTests(_Base):
    def run_research(self, models, task, **kw):
        bg = _FakeBackground()
        fake_pkg = mock.MagicMock(background=bg)
        with mock.patch.dict(sys.modules, {"friday_browser.background": bg}), \
                mock.patch("friday_browser.background", bg, create=True):
            out = self.run_task(models, FakeSite(), task, **kw)
        return out, bg

    def test_lookup_reads_a_real_page_and_lists_it(self):
        models = FakeModels(understand={"kind": "lookup", "level": "quick"}, browse=[
            {"action": "search", "args": {"query": "answer"}},
            {"action": "read_url", "args": {"url": "https://site1.com/a"}},
            {"action": "done", "args": {}}], report="It's 41 [1]. See https://unread.example/x")
        out, bg = self.run_research(models, "what's the answer")
        self.assertEqual(bg.reads, ["https://site1.com/a"])
        self.assertIn("It's 41 [1].", out)
        self.assertIn("Sources read:\n[1] Title 1 — https://site1.com/a", out)
        self.assertIn("mentions pages I didn't read: https://unread.example/x", out)
        self.assertNotIn("Plan", [s for s, _r in models.roles()])          # Quick: no plan
        self.assertIn(("Report", "writing"), models.roles())

    def test_done_is_refused_until_enough_pages_are_read(self):
        models = FakeModels(understand={"kind": "research", "level": "guided"}, browse=[
            {"action": "search", "args": {"query": "a"}},
            {"action": "read_url", "args": {"url": "https://site1.com/a"}},
            {"action": "done", "args": {}},
            {"action": "read_url", "args": {"url": "https://site1.com/a"}},     # same page again
            {"action": "read_url", "args": {"url": "https://site2.com/a"}},
            {"action": "done", "args": {}}])
        out, bg = self.run_research(models, "compare a and b")
        self.assertIn("read at least 2 different pages first (1 so far)", models.prompts[3])
        self.assertIn("Already read https://site1.com/a", models.prompts[4])
        self.assertEqual(bg.reads, ["https://site1.com/a", "https://site2.com/a"])
        self.assertTrue(out.startswith("Done: Research and compare (Guided"), out)

    def test_deep_needs_three_sources_and_a_review_by_a_different_model(self):
        models = FakeModels(understand={"kind": "research"}, browse=[
            {"action": "search", "args": {"query": "a"}},
            {"action": "read_url", "args": {"url": "https://site1.com/a"}},
            {"action": "read_url", "args": {"url": "https://site2.com/a"}},
            {"action": "done", "args": {}},
            {"action": "read_url", "args": {"url": "https://site3.com/a"}},
            {"action": "done", "args": {}}],
            review={"verdict": "fix", "problems": ["[2] says 42, not 43"],
                    "revised_report": "Corrected answer [2]."})
        out, _bg = self.run_research(models, "research the answer, go deep")
        self.assertIn("(Deep", out)
        self.assertIn("read at least 3 different pages first (2 so far)", models.prompts[4])
        review = [c for c in models.calls if c[0] == "Review"][0]
        self.assertEqual(review[1], "review")
        self.assertIn("model-a", review[2])                # must differ from the report's model
        self.assertIn("Corrected answer [2].", out)
        self.assertIn("Review: Model B corrected the answer", out)
        self.assertIn("Sources read:", out)

    def test_a_single_model_review_says_it_is_not_independent(self):
        models = FakeModels(understand={"kind": "research", "level": "deep"}, browse=[
            {"action": "search", "args": {"query": "a"}}] + [
            {"action": "read_url", "args": {"url": f"https://site{i}.com/a"}} for i in (1, 2, 3)] + [
            {"action": "done", "args": {}}])
        models.review_same = True
        out, _bg = self.run_research(models, "research it")
        self.assertIn("isn't independent", out)

    def test_research_never_opens_the_visible_browser(self):
        models = FakeModels(understand={"kind": "lookup", "level": "quick"}, browse=[
            {"action": "navigate", "args": {"url": "https://x.com"}},   # not a research action
            {"action": "search", "args": {"query": "a"}},
            {"action": "stuck", "args": {"reason": "x"}}])
        site = FakeSite()
        bg = _FakeBackground()
        with mock.patch("friday_browser.background", bg, create=True), \
                mock.patch.dict(sys.modules, {"friday_browser.background": bg}):
            self.run_task(models, site, "what is x")
        self.assertEqual(site.calls, [])
        self.assertIn("'navigate' isn't an action you can use here", models.prompts[1])


# ---------------------------------------------------------------------------
# Permissions and registration
# ---------------------------------------------------------------------------
class PermissionTests(unittest.TestCase):
    def setUp(self):
        import permissions
        self.pm = permissions
        self.dir = tempfile.mkdtemp()
        permissions.set_path(os.path.join(self.dir, "permissions.json"))
        _clean_runs()

    def tearDown(self):
        self.pm.set_path(None)

    def test_browser_off_stops_hands_on_tasks_clearly(self):
        self.pm.set_allowed("browser", False)
        models = FakeModels(understand=_do_task())
        with models.patch(), FakeSite().patch():
            out = browser.run(task="create a repo")
        self.assertIn('"Browser control" is turned off in Settings → Permissions', out)

    def test_web_logins_off_stops_a_task_that_needs_signing_in(self):
        self.pm.set_allowed("web_logins", False)
        models = FakeModels(understand=_do_task(needs_login="github.com"))
        with models.patch(), FakeSite().patch():
            out = browser.run(task="sign in to github")
        self.assertIn('"Sign in to websites" is turned off', out)
        # ... and mid-task, when a login step comes up
        site = FakeSite()
        models = FakeModels(understand=_do_task(), browse=[{"action": "login", "args": {"site": "x.com"}}])
        with models.patch(), site.patch():
            out = browser.run(task="do it")
        self.assertTrue(out.startswith("Stopped:"), out)
        self.assertIn("Sign in to websites", out)
        self.assertEqual(site.calls, [])

    def test_search_off_stops_research(self):
        self.pm.set_allowed("web_search", False)
        models = FakeModels(understand={"kind": "lookup"})
        with models.patch(), FakeSite().patch():
            out = browser.run(task="population of Lagos")
        self.assertIn('"Web research" is turned off', out)

    def test_both_off_stops_before_any_model_call(self):
        self.pm.set_allowed("web_search", False)
        self.pm.set_allowed("browser", False)
        models = FakeModels()
        with models.patch(), FakeSite().patch():
            out = browser.run(task="anything")
        self.assertIn("can't do anything on the web", out)
        self.assertEqual(models.calls, [])

    def test_the_tool_is_general_purpose_and_goes_with_browser_control(self):
        import agent_tools
        import tool_schemas
        self.assertIn("browser_run_task", agent_tools.TOOL_FUNCTIONS)
        self.assertIn("browser_run_task", {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS})
        self.assertNotIn("browser_run_task", agent_tools._AGENT_MODE_ONLY_TOOLS)
        self.assertEqual(self.pm.permission_for_tool("browser_run_task"), "browser")
        with mock.patch.object(agent_tools, "is_agent_mode_on", lambda: False):
            on = {f.__name__ for f in agent_tools.get_active_gemini_tools()}
            self.assertIn("browser_run_task", on)
            self.pm.set_allowed("browser", False)
            off = {f.__name__ for f in agent_tools.get_active_gemini_tools()}
            self.assertNotIn("browser_run_task", off)


class NeedsNotModelsTests(unittest.TestCase):
    def test_scripts_never_name_a_model(self):
        names = re.compile(r"\b(gemini|gpt-?\d|claude|llama|mistral|mixtral|groq|qwen|deepseek|"
                           r"grok|kimi|sonnet|opus|haiku)\b", re.I)
        for fname in ("engine.py", "browser.py", "browser.md"):
            with open(os.path.join(_ROOT, "act_scripts", fname), encoding="utf-8") as fh:
                self.assertIsNone(names.search(fh.read()), fname)

    def test_router_has_the_browse_and_understand_steps(self):
        import model_router as mr
        mr.reset_health()
        self.assertEqual(mr.profile_for("browse"), "browse")
        self.assertEqual(mr.profile_for("understand"), "fast")
        native = {"id": "n", "name": "N", "model": "x-large-405b", "check_kind": "groq",
                  "api_key": "k", "status": "unknown"}
        light = {"id": "l", "name": "L", "model": "tiny-7b", "check_kind": "generic_http",
                 "api_key": "k", "status": "unknown"}
        with mock.patch.object(mr, "effective_quality", lambda e: 60.0):
            self.assertEqual([e["id"] for e in mr.rank("browse", [light, native])], ["n", "l"])
            self.assertEqual([e["id"] for e in mr.rank("understand", [native, light])], ["l", "n"])


class PageHelpersTests(unittest.TestCase):
    def test_expectations_and_evidence_matching(self):
        state = {"url": "https://github.com/adam/adams-project", "title": "adam/adams-project",
                 "text": "Quick setup — if you've done this kind of thing before"}
        self.assertTrue(browser._found_on_page("Quick setup", state))
        self.assertTrue(browser._found_on_page("“quick setup”", state))
        self.assertTrue(browser._found_on_page("Quick setup ... this kind of thing", state))
        self.assertFalse(browser._found_on_page("Repository created", state))
        self.assertFalse(browser._found_on_page("ok", state))           # too short to prove anything
        self.assertEqual(browser._expect_bits('the page shows "Quick setup" at /adam/adams-project'),
                         ["Quick setup", "/adam/adams-project"])

    def test_page_lines_mark_form_submits_and_password_fields(self):
        lines = "\n".join(browser._page_lines({"open": True, "url": "u", "title": "t", "text": "hi",
                                               "controls": [
            {"selector": "#go", "tag": "button", "label": "Go", "submits": True, "search_form": True},
            {"selector": "#c", "tag": "button", "label": "Create", "submits": True},
            {"selector": "#p", "tag": "input", "type": "password", "label": "password"}]}))
        self.assertIn("#go | button | Go (submits a search)", lines)
        self.assertIn("#c | button | Create (SUBMITS A FORM)", lines)
        self.assertIn("PASSWORD -- never fill; use login", lines)
        self.assertIn("not open yet", "\n".join(browser._page_lines({"open": False})))

    def test_js_helpers_on_a_real_page(self):
        """snapshot()/element_info() in QtWebEngine: submit buttons, search
        forms and password fields are told apart."""
        try:
            from PySide6.QtCore import QTimer, QUrl
            from PySide6.QtWidgets import QApplication
            from PySide6.QtWebEngineCore import QWebEnginePage
        except Exception as exc:  # noqa: BLE001
            self.skipTest(f"QtWebEngine unavailable: {exc}")
        from friday_browser import js
        app = QApplication.instance() or QApplication(sys.argv)
        page = QWebEnginePage()
        html = ("<html><head><title>T</title></head><body><h1>Create a new repository</h1>"
                "<form role=search action=/search><input name=q><button>Go</button></form>"
                "<form action=/new method=post><label for=n>Name</label><input id=n name=repo>"
                "<input type=password name=pw><button id=create>Create repository</button></form>"
                "<a href='/settings/delete'>Delete this</a></body></html>")
        out, todo = {}, [("snap", js.snapshot()), ("create", js.element_info("#create")),
                         ("go", js.element_info("text=Go")),
                         ("pw", js.element_info('input[name="pw"]')),
                         ("none", js.element_info("#nope"))]

        def nxt():
            if not todo:
                app.quit()
                return
            key, script = todo.pop(0)
            page.runJavaScript(script, 0, lambda r: (out.__setitem__(key, json.loads(r) if r else {}), nxt()))
        page.loadFinished.connect(lambda ok: QTimer.singleShot(100, nxt))
        page.setHtml(html, QUrl("https://example.com/new"))
        QTimer.singleShot(20000, app.quit)
        app.exec()
        if "none" not in out:
            self.skipTest("the page never finished loading here")
        sels = {c["selector"]: c for c in out["snap"]["controls"]}
        self.assertTrue(sels["#create"]["submits"])
        self.assertFalse(sels["#create"]["search_form"])
        self.assertTrue(sels["text=Go"]["search_form"])
        self.assertEqual(sels['input[name="pw"]']["type"], "password")
        self.assertTrue(out["create"]["submits"] and out["create"]["form_method"] == "post")
        self.assertTrue(out["go"]["search_form"])
        self.assertTrue(out["pw"]["password"])
        self.assertFalse(out["none"]["found"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
