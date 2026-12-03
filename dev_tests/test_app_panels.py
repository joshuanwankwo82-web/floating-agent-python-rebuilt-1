"""Proof that Friday's "real app panels" feature (app_panels.py, plus
its wiring into agent_tools.py's open_app/list_open_apps/minimize_app/
restore_app/close_app) works end to end:

  - opening a real app launches it (via an injectable launcher, so this
    never actually spawns a real Chrome/Calculator) and tracks
    it as one of Friday's own panels;
  - minimizing one shows a real pill under a fake circle (a real Tk
    Toplevel, on this module's own dedicated panel-host thread) and
    (best-effort) asks an injectable window backend to minimize the
    real window too;
  - restoring/closing reverse that correctly;
  - ambiguous/no-match names refuse to guess;
  - the IDE itself merges into the very same "panel" vocabulary
    (list_open_apps/minimize_app("all")/close_app("ide")) without the
    two subsystems' lifetimes getting tangled together (closing the IDE
    must not touch a separately-tracked Chrome/Scratchpad, and vice versa).

Part A exercises app_panels.AppPanelManager directly with fakes, no IDE
involved at all. Part B exercises it through agent_tools.py's thin
wrapper tools, with a real (Xvfb) IDE for the merge-with-the-IDE checks
— same DISPLAY=:99 requirement as dev_tests/test_agent_tools_ide.py.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app_panels as ap  # noqa: E402
import _native_test_apps  # noqa: E402  -- stand-in native apps (Chrome/Calculator panels were removed)
_native_test_apps.install()

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


# --------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------
class FakeProc:
    def __init__(self, pid):
        self.pid = pid
        self.terminated = False
        self._alive = True

    def poll(self):
        return None if self._alive else 0

    def terminate(self):
        self.terminated = True
        self._alive = False

    def kill_externally(self):
        """Simulate the user closing the real app window by hand."""
        self._alive = False


class FakeLauncher:
    def __init__(self):
        self.calls = []
        self._next_pid = 1000
        self._last_proc = None

    def launch(self, app_key, url=None, file_path=None, content=None):
        self.calls.append((app_key, url, file_path))
        self._next_pid += 1
        self._last_proc = FakeProc(self._next_pid)
        return self._last_proc


class FailingLauncher:
    def launch(self, app_key, url=None, file_path=None, content=None):
        raise OSError("no such executable")


class FakeWindowBackend:
    def __init__(self, close_succeeds=True, embed_supported=False,
                 embed_succeeds=True, hwnd_delay=0.0):
        self.minimized = []
        self.restored = []
        self.closed = []
        self.embeds = []
        self.resizes = []
        self._close_succeeds = close_succeeds
        self._embed_supported = embed_supported
        self._embed_succeeds = embed_succeeds
        self._hwnd_delay = hwnd_delay

    def is_supported(self):
        return self._embed_supported

    def find_hwnd_for_pid(self, pid, timeout=5.0):
        if self._hwnd_delay:
            time.sleep(self._hwnd_delay)
        return 5000 + pid

    def snapshot_top_level_hwnds(self):
        return set()

    def find_hwnd_for_launch(self, pid, title_hint, before_hwnds, timeout=8.0):
        # Fakes a real backend's "find the window that was just
        # launched" job without needing any real windows -- the manager
        # only cares about getting *a* hwnd back (or None), not about
        # how it was found; the real snapshot/title-match logic lives in
        # RealWindowBackend and isn't exercised by these fakes.
        if self._hwnd_delay:
            time.sleep(self._hwnd_delay)
        return 5000 + pid

    def minimize(self, hwnd):
        self.minimized.append(hwnd)
        return True

    def restore(self, hwnd):
        self.restored.append(hwnd)
        return True

    def close(self, hwnd):
        self.closed.append(hwnd)
        return self._close_succeeds

    def embed(self, parent_hwnd, child_hwnd, width, height):
        self.embeds.append((parent_hwnd, child_hwnd, width, height))
        return (self._embed_succeeds, None if self._embed_succeeds else "fake embed failure")

    def resize_embedded(self, child_hwnd, width, height):
        self.resizes.append((child_hwnd, width, height))
        return True


class FakeTyper:
    def __init__(self, avail=True, raise_exc=None):
        self._avail = avail
        self._raise = raise_exc
        self.typed = []

    def available(self):
        return self._avail

    def type_into(self, hwnd, text):
        if self._raise:
            raise self._raise
        self.typed.append((hwnd, text))


class FakeAgentHost:
    def __init__(self, rect=(200, 150, 64)):
        self._rect = rect
        self.spoken = []

    def get_circle_rect(self):
        return self._rect

    def speak_label(self, text):
        self.spoken.append(text)


def wait_for(predicate, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.03)
    return predicate()


def part_a():
    # ---- resolve_app_key / known_app_labels ----
    check("resolve_app_key: exact key", ap.resolve_app_key("chrome") == "chrome")
    check("resolve_app_key: alias", ap.resolve_app_key("calc") == "calculator")
    check("resolve_app_key: 'google chrome' is Friday's own Browser (Chrome panel removed)",
          ap.resolve_app_key("google chrome") == "browser")
    check("resolve_app_key: case/whitespace insensitive",
          ap.resolve_app_key("  TO-DO LIST  ") == "todo")
    check("resolve_app_key: 'notepad' now opens the To-do panel (Notepad replaced)",
          ap.resolve_app_key("notepad") == "todo" and ap.resolve_app_key("my notes") == "todo")
    check("resolve_app_key: calc alias", ap.resolve_app_key("calc") == "calculator")
    check("resolve_app_key: unknown -> None", ap.resolve_app_key("photoshop") is None)
    check("known_app_labels lists To-do and the stand-ins, and no Notepad",
          all(x in ap.known_app_labels() for x in ("Chrome", "To-do", "Calculator", "Scratchpad"))
          and "Notepad" not in ap.known_app_labels())
    check("To-do is a custom panel backed by todo_panel.TodoPanel",
          "todo" in ap.CUSTOM_PANEL_APPS
          and ap._CUSTOM_PANEL_CLASSES["todo"].__module__ == "todo_panel"
          and "notepad" not in ap.CUSTOM_PANEL_APPS)
    check("the Notepad-only type_text/save_file manager methods are gone",
          not hasattr(ap.AppPanelManager, "type_text")
          and not hasattr(ap.AppPanelManager, "save_file"))

    launcher = FakeLauncher()
    backend = FakeWindowBackend()
    host = FakeAgentHost()
    mgr = ap.AppPanelManager(launcher=launcher, window_backend=backend, agent_host=host)

    # ---- open() unknown app ----
    msg = mgr.open("photoshop")
    check("open() refuses an unknown app", "don't know how to open" in msg)
    check("unknown app isn't tracked", mgr.list_panels() == "No app panels are open right now.")

    # ---- open() chrome ----
    msg = mgr.open("chrome", url="https://example.com")
    check("open() chrome succeeds", "Opened" in msg and "example.com" in msg)
    check("chrome is now tracked", "Chrome (open)" in mgr.list_panels())
    check("launcher actually got called with the url",
          launcher.calls[-1] == ("chrome", "https://example.com", None))

    # ---- re-opening chrome with a url doesn't duplicate the panel ----
    msg2 = mgr.open("chrome", url="https://second.example")
    check("re-opening chrome relaunches with the new url (new tab semantics)",
          "second.example" in msg2)
    check("still only one tracked Chrome panel", mgr.list_panels().count("Chrome") == 1)
    check("launcher was actually called a second time", len(launcher.calls) == 2)

    # ---- open() a custom panel builds Friday's own panel immediately --
    # no external process, no launcher call, no hwnd at all (Scratchpad is
    # the suites' Tk stand-in; see _native_test_apps) ----
    launcher_calls_before = len(launcher.calls)
    msg = mgr.open("scratchpad", content="hello world")
    check("open() scratchpad with content succeeds", "Opened Scratchpad" in msg)
    check("opening scratchpad never launches any real external process",
          len(launcher.calls) == launcher_calls_before)
    scratchpad_rec = mgr._panels["scratchpad"]
    check("scratchpad has no real OS process or window at all -- it's Friday's own panel",
          scratchpad_rec.get("proc") is None and scratchpad_rec.get("hwnd") is None)
    check("the panel manager marks it embedded/custom (reuses the same "
          "minimize/restore/maximize machinery as a real embedded panel)",
          scratchpad_rec.get("embedded") is True and scratchpad_rec.get("custom") is True)
    check("the panel was built with the requested content",
          mgr._bridge.call(lambda: scratchpad_rec["frame"].initial_content) == "hello world")

    # ---- minimize with no circle available at all ----
    no_circle_mgr = ap.AppPanelManager(launcher=FakeLauncher(),
                                        window_backend=FakeWindowBackend(),
                                        agent_host=None)
    no_circle_mgr.open("calculator")
    msg = no_circle_mgr.minimize("calculator")
    check("minimize without a circle falls back gracefully, doesn't crash",
          "minimized normally" in msg)
    check("it's still marked minimized even without a pill",
          "Calculator (minimized)" in no_circle_mgr.list_panels())

    # ---- minimize with a real circle: a real pill gets created ----
    msg = mgr.minimize("chrome")
    check("minimize() with a circle available succeeds",
          "tucked under the circle" in msg)
    check("chrome shows minimized in the listing", "Chrome (minimized)" in mgr.list_panels())
    check("backend.minimize was actually called", len(backend.minimized) == 1)
    rec = mgr._panels["chrome"]
    pill_exists = wait_for(lambda: rec.get("pill") is not None)
    check("a real pill object was created", pill_exists)
    alive = mgr._bridge.call(rec["pill"].winfo_exists)
    check("that pill is a real, live Tk window", bool(alive))

    # ---- self-deadlock guard: a pill's own click handler runs ON the
    # panel-host's own Tk thread (exactly like a real mouse click would)
    # -- restore() must not try to block-wait for itself. ----
    done = {}

    def _click_on_tk_thread():
        try:
            rec["pill"]._on_click()
            done["ok"] = True
        except Exception as exc:  # noqa: BLE001
            done["exc"] = exc

    mgr._bridge._root.after(0, _click_on_tk_thread)
    finished = wait_for(lambda: bool(done), timeout=3.0)
    check("clicking a pill from its own hosting thread doesn't deadlock", finished)
    check("...and it completed without raising", done.get("ok") is True)
    check("chrome is restored (open again) after that click",
          "Chrome (open)" in mgr.list_panels())
    check("backend.restore was actually called", len(backend.restored) == 1)

    # ---- ambiguous / no-match matching ----
    mgr.open("calculator")
    no_match = mgr.minimize("nonexistent_app_xyz")
    check("minimizing a name matching nothing says so, closes nothing",
          "No open app panel matches" in no_match)
    ambiguous = mgr.minimize("c")  # matches both "chrome" and "calculator"
    check("an ambiguous minimize names the candidates instead of guessing",
          "More than one" in ambiguous and "Chrome" in ambiguous and "Calculator" in ambiguous)
    check("ambiguous minimize actually minimized nothing",
          "Chrome (open)" in mgr.list_panels() and "Calculator (open)" in mgr.list_panels())

    # ---- minimize_all / restore_all across multiple simultaneous panels ----
    msg = mgr.minimize("all")
    check("minimize('all') reports every panel", "Chrome" in msg and "Calculator" in msg
          and "Scratchpad" in msg)
    check("everything is actually minimized", mgr.list_panels().count("(minimized)") == 3)
    msg = mgr.minimize("all")
    check("minimizing again when already all-minimized is a clean no-op message",
          "already minimized" in msg)
    msg = mgr.restore("all")
    check("restore('all') brings everything back", mgr.list_panels().count("(open)") == 3)

    # ---- close ----
    closed_count_before = len(backend.closed)
    scratchpad_frame_ref = mgr._panels["scratchpad"]["frame"]
    msg = mgr.close("scratchpad")
    check("close() reports success", "Closed Scratchpad" in msg)
    check("scratchpad is no longer tracked", "Scratchpad" not in mgr.list_panels())
    check("closing Friday's own built-in scratchpad needs no backend window-close "
          "call at all -- there's no foreign window to ask",
          len(backend.closed) == closed_count_before)
    check("its custom panel frame was actually destroyed",
          not mgr._bridge.call(scratchpad_frame_ref.winfo_exists))

    # ---- close() falls back to terminate() if the graceful close fails
    # (still exercised against Calculator -- the one remaining app that
    # actually has a real subprocess/hwnd to fall back on) ----
    stubborn_backend = FakeWindowBackend(close_succeeds=False)
    stubborn_launcher = FakeLauncher()
    stubborn_mgr = ap.AppPanelManager(launcher=stubborn_launcher,
                                       window_backend=stubborn_backend,
                                       agent_host=host)
    stubborn_mgr.open("calculator")
    wait_for(lambda: stubborn_mgr._panels["calculator"].get("hwnd") is not None)
    proc = stubborn_launcher._last_proc
    stubborn_mgr.close("calculator")
    check("close() falls back to terminate() when the window won't close nicely",
          proc.terminated)

    # ---- dead-process auto cleanup ----
    cleanup_launcher = FakeLauncher()
    cleanup_mgr = ap.AppPanelManager(launcher=cleanup_launcher,
                                      window_backend=FakeWindowBackend(),
                                      agent_host=host)
    cleanup_mgr.open("calculator")
    cleanup_launcher._last_proc.kill_externally()
    check("a panel whose real process died on its own quietly disappears",
          cleanup_mgr.list_panels() == "No app panels are open right now.")

    # ---- open() failing to launch at all ----
    broken_mgr = ap.AppPanelManager(launcher=FailingLauncher(),
                                     window_backend=FakeWindowBackend(),
                                     agent_host=host)
    msg = broken_mgr.open("chrome")
    check("a launch failure is reported, not raised", "Couldn't open" in msg)
    check("a failed launch isn't tracked as a panel",
          broken_mgr.list_panels() == "No app panels are open right now.")

    # ---- embedding: successful embed wraps Calculator in a real frame
    # (Calculator is the stand-in for the real SetParent-based
    # EmbeddedAppPanel path) ----
    embed_backend = FakeWindowBackend(embed_supported=True, embed_succeeds=True)
    embed_mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=embed_backend,
                                    agent_host=host)
    embed_mgr.open("calculator")
    rec = embed_mgr._panels["calculator"]
    got_frame = wait_for(lambda: rec.get("frame") is not None, timeout=4.0)
    check("a successful embed actually builds a real EmbeddedAppPanel frame", got_frame)
    check("the panel manager marks it embedded", rec.get("embedded") is True)
    check("backend.embed() was actually called", len(embed_backend.embeds) == 1)
    frame_alive = embed_mgr._bridge.call(rec["frame"].winfo_exists)
    check("that frame is a real, live Tk window", bool(frame_alive))
    check("list_panels calls out the embedded panel",
          "embedded in its own panel" in embed_mgr.list_panels())

    # minimizing an embedded panel hides the frame itself, not the backend
    msg = embed_mgr.minimize("calculator")
    check("minimizing an embedded panel succeeds", "Minimized Calculator" in msg)
    check("backend.minimize() is NOT called for an embedded panel",
          len(embed_backend.minimized) == 0)
    frame_state = embed_mgr._bridge.call(rec["frame"].state)
    check("the embedding frame itself is withdrawn on minimize",
          frame_state == "withdrawn")

    msg = embed_mgr.restore("calculator")
    check("restoring an embedded panel succeeds", "Restored Calculator" in msg)
    check("backend.restore() is NOT called for an embedded panel",
          len(embed_backend.restored) == 0)
    frame_state = embed_mgr._bridge.call(rec["frame"].state)
    check("the embedding frame is shown again on restore", frame_state != "withdrawn")

    frame_ref = rec["frame"]
    msg = embed_mgr.close("calculator")
    check("closing an embedded panel reports success", "Closed Calculator" in msg)
    check("embedded panel's frame was actually destroyed on close",
          not embed_mgr._bridge.call(frame_ref.winfo_exists))

    # ---- embedding: Chrome never attempts it, even if embedding would work ----
    chrome_backend = FakeWindowBackend(embed_supported=True, embed_succeeds=True)
    chrome_mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=chrome_backend,
                                     agent_host=host)
    chrome_mgr.open("chrome", url="https://example.com")
    wait_for(lambda: chrome_mgr._panels["chrome"].get("hwnd") is not None)
    time.sleep(0.2)  # give any (wrongful) embed attempt a chance to happen
    check("Chrome is never embedded, by explicit design",
          chrome_mgr._panels["chrome"].get("embedded") is not True)
    check("backend.embed() was never called for Chrome", len(chrome_backend.embeds) == 0)
    check("Chrome has no embedding frame", chrome_mgr._panels["chrome"].get("frame") is None)

    # ---- embedding: a failed embed() falls back to plain (non-embedded) behavior ----
    fail_backend = FakeWindowBackend(embed_supported=True, embed_succeeds=False)
    fail_mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=fail_backend,
                                   agent_host=host)
    fail_mgr.open("calculator")
    wait_for(lambda: fail_mgr._panels["calculator"].get("hwnd") is not None)
    time.sleep(0.2)  # let the (failing) embed attempt finish
    check("backend.embed() was attempted for an embeddable app", len(fail_backend.embeds) == 1)
    check("a failed embed leaves the panel not embedded", not fail_mgr._panels["calculator"].get("embedded"))
    check("a failed embed leaves no stray frame behind", fail_mgr._panels["calculator"].get("frame") is None)
    msg = fail_mgr.minimize("calculator")
    check("after a failed embed, minimize falls back to the plain OS-backend path",
          len(fail_backend.minimized) == 1 and "tucked under the circle" in msg)
    check("a failed embed leaves a human-readable reason visible in list_open_apps",
          "running as its own separate window" in fail_mgr.list_panels())

    # ---- embedding: the window simply can't be found at all (e.g. the
    # real-world bug this was built to fix -- a modern Windows app
    # launched through a stub/App-Execution-Alias whose pid never
    # matches the real window) is reported, not silently dropped ----
    class NoWindowBackend(FakeWindowBackend):
        def find_hwnd_for_launch(self, pid, title_hint, before_hwnds, timeout=8.0):
            return None

    nowin_backend = NoWindowBackend(embed_supported=True, embed_succeeds=True)
    nowin_mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=nowin_backend,
                                    agent_host=host)
    nowin_mgr.open("calculator")
    hwnd_resolved = wait_for(
        lambda: nowin_mgr._panels["calculator"].get("embed_note") is not None, timeout=3.0)
    check("when the real window can never be found, that's recorded instead of "
          "silently doing nothing", hwnd_resolved)
    check("...and it's visible in list_open_apps, not just in internal state",
          "couldn't find its window" in nowin_mgr.list_panels())
    check("backend.embed() was never even attempted without a real hwnd",
          len(nowin_backend.embeds) == 0)
    check("the panel is still otherwise perfectly usable (not embedded, just tracked)",
          "Calculator (open)" in nowin_mgr.list_panels())
    msg = nowin_mgr.close("calculator")
    check("closing a never-found-window panel still works", "Closed Calculator" in msg)

    # ---- embedding: minimize-before-embed-completes race is handled ----
    slow_backend = FakeWindowBackend(embed_supported=True, embed_succeeds=True, hwnd_delay=0.4)
    race_mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=slow_backend,
                                   agent_host=host)
    race_mgr.open("calculator")
    # hwnd discovery (and therefore embedding) is still pending -- minimize
    # right away, before any of that async work has had a chance to land.
    msg = race_mgr.minimize("calculator")
    check("minimizing while embedding is still pending doesn't crash",
          "Minimized Calculator" in msg or "minimized normally" in msg)
    race_rec = race_mgr._panels["calculator"]
    check("the panel is marked minimized immediately, ahead of the embed finishing",
          race_rec.get("minimized") is True)
    got_frame = wait_for(lambda: race_rec.get("frame") is not None, timeout=4.0)
    check("the embed still completes once the real hwnd shows up", got_frame)
    frame_state = race_mgr._bridge.call(race_rec["frame"].state)
    check("...and the newly-built frame respects the already-minimized state "
          "(withdrawn, not shown then hidden)", frame_state == "withdrawn")


def part_b():
    import agent_tools as at  # noqa: E402 (after sys.path insert above)

    # A real circle must be "on screen" for either the IDE's own
    # minimize-to-pill (Task 40) or this feature's external-app pills to
    # do anything beyond a bare OS-level minimize fallback -- register a
    # fake one, same as agent_overlay.py does for real, so the IDE-merge
    # checks below actually exercise the pill path instead of silently
    # falling back.
    at.set_circle_rect_provider(lambda: (200, 150, 64))

    # ---- baseline tool counts: 7 new always-on app-panel tools ----
    check("agent mode starts off", not at.is_agent_mode_on())
    active_off = {f.__name__ for f in at.get_active_gemini_tools()}
    for name in ("open_app", "list_open_apps", "minimize_app", "restore_app",
                 "close_app", "add_task", "list_tasks", "complete_task"):
        check(f"{name} is active even while Agent Mode is off", name in active_off)
    check("Notepad's type_in_app/save_app_file/read_app_text are gone",
          not {"type_in_app", "save_app_file", "read_app_text"} & active_off)
    check("ide_create_file still hidden while off", "ide_create_file" not in active_off)
    check("57 tools active while off (17 original + 9 memory/to-do tools + 16 general-purpose browser_* tools incl. browser_search + 2 web-login tools + browser_run_task (the Browser Act Script) + 12 access tools: read_webpage, profile, email, Keys & Connect, media, theme)", len(active_off) == 57)

    # Swap in fakes for the shared singleton -- same spirit as every other
    # dev_tests file reaching into at._ide_app directly; reuses the real
    # _AGENT_HOST so the circle-rect/speak-label plumbing is exercised for
    # real, just the OS process/window parts are faked.
    launcher = FakeLauncher()
    backend = FakeWindowBackend()
    at._panel_manager = ap.AppPanelManager(
        launcher=launcher, window_backend=backend, agent_host=at._AGENT_HOST)

    # ---- before the IDE is open: list_open_apps doesn't mention it ----
    check("open_app('chrome') works through agent_tools",
          "Opened Chrome" in at.open_app("chrome"))
    listing = at.list_open_apps()
    check("list_open_apps shows chrome but no IDE entry before Agent Mode is on",
          "Chrome" in listing and "IDE" not in listing)
    check("chrome, the only panel open so far, is the active one",
          "Chrome (open" in listing)

    # ---- Friday only ever shows one single panel at a time: opening a
    # second one promotes it to active and minimizes whichever one was
    # active before, automatically, to make room (replaces the old
    # "several small side-slot panels share the screen at once" model)
    # ----
    msg = at.open_app("scratchpad", content="note!")
    check("open_app('scratchpad', content=...) works", "Opened Scratchpad" in msg)
    check("...and says chrome was minimized to make room for it",
          "Chrome was minimized" in msg)
    listing = at.list_open_apps()
    check("scratchpad is now the one active/visible panel, chrome got minimized",
          "Scratchpad (open" in listing and "Chrome (minimized)" in listing)

    # ---- turn Agent Mode on: the IDE merges into the same listing, and
    # (same single-active-panel rule) becomes the new active one,
    # minimizing scratchpad in turn ----
    msg = at.agent_mode_on()
    check("agent_mode_on() still works normally", "Agent Mode is on" in msg)
    check("...and says scratchpad was minimized to make room for it",
          "Scratchpad was minimized" in msg)
    listing = at.list_open_apps()
    check("list_open_apps now also shows the IDE, as the active panel",
          "IDE (open)" in listing)
    check("...with chrome and scratchpad both minimized (only one panel is ever visible)",
          "Chrome (minimized)" in listing and "Scratchpad (minimized)" in listing)

    active_on = {f.__name__ for f in at.get_active_gemini_tools()}
    check("125 tools active while Agent Mode is on (124 base tools after "
          "removing the old bundled frontend-skill family + 1 "
          "ide_generate_image workspace styling-asset bridge)",
          len(active_on) == 125)
    for name in ("open_app", "list_open_apps", "minimize_app", "restore_app",
                 "close_app", "add_task"):
        check(f"{name} still active while on", name in active_on)

    # ---- minimize_app('all') covers the IDE AND the external apps ----
    # The IDE's own minimize_to_pill() is a short, genuinely-animated
    # shrink-into-the-circle sequence (ide.py's _play_close_animation,
    # ~260ms of .after() ticks on the IDE's own thread) -- it returns
    # from _run_on_main as soon as it's *kicked off*, not once the pill
    # actually exists, so give it a moment the same way
    # dev_tests/test_agent_tools_ide.py's wait_until_tab_appears has to
    # for the create-file typewriter animation.
    def ide_is_minimized():
        try:
            return at._run_on_main(lambda: getattr(at._ide_app, "_pill", None) is not None)
        except Exception:  # noqa: BLE001
            return False

    msg = at.minimize_app("all")
    check("minimize_app('all') mentions the IDE", "IDE" in msg or "Minimized the IDE" in msg)
    wait_for(ide_is_minimized)
    listing = at.list_open_apps()
    check("everything is minimized after minimize_app('all')",
          listing.count("(minimized)") == 3)

    # ---- restore just one named external app: it becomes the new
    # active panel; nothing else needs to move since nothing else was
    # active to begin with (everything was already minimized) ----
    msg = at.restore_app("chrome")
    check("restore_app('chrome') restores just chrome", "Restored Chrome" in msg)
    listing = at.list_open_apps()
    check("chrome is open/active again, scratchpad and the IDE are still minimized",
          "Chrome (open)" in listing and "Scratchpad (minimized)" in listing
          and "IDE (minimized)" in listing)

    # ---- restore_app('ide') promotes the IDE to active, minimizing
    # chrome (the previously-active panel) right back down in turn ----
    msg = at.restore_app("ide")
    check("restore_app('ide') targets the IDE specifically", "Restored the IDE" in msg)
    check("...and chrome, previously active, is minimized to make room",
          "Chrome was minimized" in msg)
    wait_for(lambda: not ide_is_minimized())
    listing = at.list_open_apps()
    check("IDE is the active panel again, chrome and scratchpad are minimized",
          "IDE (open)" in listing and "Chrome (minimized)" in listing
          and "Scratchpad (minimized)" in listing)

    # ---- restore_app('all'): since at most one panel can ever be
    # visible at once, "restore everything" is reinterpreted as
    # "restore the single most-recently-minimized panel" -- here,
    # that's chrome (it was the one just minimized, immediately above,
    # to make room for the IDE) ----
    msg = at.restore_app("all")
    check("restore_app('all') restores the most-recently-minimized panel (chrome)",
          "Restored Chrome" in msg)
    listing = at.list_open_apps()
    check("...making it the new active panel, minimizing the IDE back down",
          "Chrome (open)" in listing and "IDE (minimized)" in listing
          and "Scratchpad (minimized)" in listing)

    # ---- close_app('ide') only closes the IDE, external apps untouched
    # (the IDE was minimized, not active, going into this -- closing a
    # minimized panel must not disturb whichever one actually is active
    # right now) ----
    msg = at.close_app("ide")
    check("close_app('ide') turns Agent Mode off", "Agent Mode is off" in msg)
    check("is_agent_mode_on() is false again", not at.is_agent_mode_on())
    listing = at.list_open_apps()
    check("chrome/scratchpad are untouched by closing the IDE",
          "Chrome (open)" in listing and "Scratchpad (minimized)" in listing
          and "IDE" not in listing)

    # ---- close_app on a specific external app / ambiguous / no-match ----
    msg = at.close_app("scratchpad")
    check("close_app('scratchpad') closes just scratchpad", "Closed Scratchpad" in msg)
    check("chrome survives", "Chrome (open)" in at.list_open_apps())

    at.open_app("calculator")
    msg = at.minimize_app("nonexistent_panel_xyz")
    check("minimize_app on an unknown name says so plainly, acts on nothing",
          "No open app panel matches" in msg)

    # ---- final cleanup: close everything left open ----
    msg = at.close_app("all")
    check("close_app('all') closes every remaining external app",
          "No app panels are open right now" in at.list_open_apps()
          or at.list_open_apps() == "No panels are open right now — nothing to list.")

    active_after = {f.__name__ for f in at.get_active_gemini_tools()}
    check("back to 57 tools after closing everything (the same set as before Agent Mode)", len(active_after) == 57)


def part_c():
    """RealWindowBackend's platform-independent pieces: the ctypes
    prototype-correctness fix from Task 44 (see app_panels.py's own
    docstring on that class). These run on every OS -- not just
    Windows -- since they're plain bit-twiddling/string helpers with
    no actual win32 calls in them, so they're exercised here even
    though the rest of RealWindowBackend only does anything real on
    Windows itself."""
    backend = ap.RealWindowBackend()

    # embed()/minimize()/etc. all stay safe, silent no-ops off Windows
    # -- and embed() specifically now returns an (ok, reason) *pair*,
    # not a bare bool (the breaking-but-necessary signature change this
    # fix made every caller above account for).
    result = backend.embed(123, 456, 480, 360)
    check("embed() returns a 2-tuple even when unsupported (not a bare bool)",
          isinstance(result, tuple) and len(result) == 2)
    ok, reason = result
    check("embed() reports ok=False when not on this (non-Windows) platform",
          ok is False)
    if backend.is_supported():
        check("embed() reports a failure for invalid native window handles",
              ok is False)
        check("a supported platform provides a reason for the failed embed",
              bool(reason))
    else:
        check("embed()'s reason is None (not a fabricated error string) when "
              "it's simply unsupported here",
              reason is None)

    # _to_long_ptr_arg: the actual root-cause fix. On a 64-bit process
    # (every realistic target here) it must be a pure no-op -- the bug
    # was ctypes silently mis-sizing/mis-signing these values with no
    # declared prototype, not that the raw unsigned value was ever
    # itself wrong to pass through on 64-bit.
    import ctypes
    is_64bit = ctypes.sizeof(ctypes.c_void_p) == 8
    ordinary_style = 0x96CA0000  # WS_VISIBLE|WS_CLIPSIBLINGS|WS_CAPTION|... --
    # top bit (0x80000000, WS_POPUP) is set, same as a real top-level
    # window's style commonly is; this is exactly the value class a
    # default-prototyped GetWindowLongPtrW call used to corrupt.
    converted = ap.RealWindowBackend._to_long_ptr_arg(ordinary_style)
    if is_64bit:
        check("_to_long_ptr_arg() is a no-op for a top-bit-set style on 64-bit",
              converted == ordinary_style)
    else:
        check("_to_long_ptr_arg() converts a top-bit-set style to its signed "
              "32-bit form on 32-bit", converted == ordinary_style - 0x100000000)
    small_style = 0x00000010
    check("_to_long_ptr_arg() leaves an ordinary small positive value untouched",
          ap.RealWindowBackend._to_long_ptr_arg(small_style) == small_style)

    # _last_error_text: purely a get_last_error()/FormatError() wrapper,
    # safe to call on any OS (ctypes.get_last_error() always exists;
    # it just won't correspond to a real Win32 error off Windows).
    text = ap.RealWindowBackend._last_error_text()
    check("_last_error_text() returns None or a string, never raises",
          text is None or isinstance(text, str))


def part_d():
    """To-do (it replaced Notepad): the manager's todo key, its aliases, and
    content handling. The real TodoPanel is QML and needs Friday's Qt app
    (dev_tests/test_todo_panel.py covers it); here a Tk stand-in with the
    same add_text() hook takes its place in _CUSTOM_PANEL_CLASSES."""
    import _native_test_apps

    class FakeTodoPanel(_native_test_apps.ScratchPanel):
        added = []

        def add_text(self, text):
            lines = [ln for ln in str(text).splitlines() if ln.strip()]
            FakeTodoPanel.added.extend(lines)
            return len(lines)

    real_cls = ap._CUSTOM_PANEL_CLASSES["todo"]
    ap._CUSTOM_PANEL_CLASSES["todo"] = FakeTodoPanel
    try:
        mgr = ap.AppPanelManager(launcher=FakeLauncher(), window_backend=FakeWindowBackend(),
                                 agent_host=FakeAgentHost())
        msg = mgr.open("notepad", content="- milk\n- eggs")
        check("'open notepad' opens the To-do panel", "Opened To-do" in msg)
        rec = mgr._panels["todo"]
        check("To-do is Friday's own panel (no process/window, custom)",
              rec.get("proc") is None and rec.get("custom") is True)
        check("first open hands the content to the panel as its initial tasks",
              mgr._bridge.call(lambda: rec["frame"].initial_content) == "- milk\n- eggs")
        msg = mgr.open("to-do list", content="call the bank\npay rent")
        check("opening it again with content adds those lines as tasks",
              "already open" in msg and "Added 2 tasks" in msg
              and FakeTodoPanel.added == ["call the bank", "pay rent"])
        msg = mgr.open("todo")
        check("opening it again without content just says it's open",
              msg == "To-do is already open.")
        mgr.minimize("todo")
        msg = mgr.open("my tasks", content="water plants")
        check("content while minimized restores it and still adds the task",
              "minimized" in msg and "Added 1 task." in msg
              and not mgr._panels["todo"].get("minimized"))
        check("still exactly one To-do panel", mgr.list_panels().count("To-do") == 1)
        mgr.close("todo")
        check("close('todo') closes it", "To-do" not in mgr.list_panels())
    finally:
        ap._CUSTOM_PANEL_CLASSES["todo"] = real_cls


def part_e_shutdown_cleanup():
    manager = ap.AppPanelManager(
        launcher=FakeLauncher(),
        window_backend=FakeWindowBackend(),
        agent_host=None,
    )
    manager.open("scratchpad")
    host_thread = manager._thread
    check("shutdown test opened a live Tk-hosted panel",
          host_thread is not None and host_thread.is_alive())

    manager.shutdown()
    check("shutdown clears the manager's Tk-backed panel records",
          manager._panels == {})
    check("shutdown stops the dedicated Tk host thread",
          host_thread is not None and not host_thread.is_alive())
    check("shutdown releases its Tk host references",
          manager._root is None and manager._bridge is None and manager._thread is None)


def main():
    part_a()
    part_b()
    part_c()
    part_d()
    part_e_shutdown_cleanup()

    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
