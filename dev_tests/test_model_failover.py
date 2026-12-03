"""The failover's verdict when the whole Settings pool is rate-limited.

Product rules proven here:
  * When EVERY model fails with a rate-limit error (HTTP 429 / "free
    tier allows 1 request per minute"), the caller gets the honest
    verdict -- the cause, the ~1-minute wait, the one real fix (a
    direct-provider key) -- NOT an error chain that reads like Friday
    is misconfigured.
  * A mixed pool (one rate-limited, one broken some other way) still
    gets the plain error chain, because the fix differs.
  * A rate-limited pool doesn't spam a switch note per model: after two
    switches the notes go quiet ("trying them quietly").
  * A model that DOES answer still wins, with the earlier switches
    noted.

Run: python dev_tests/test_model_failover.py
"""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import act_script  # noqa: E402
import model_router  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


_RL_ERROR = ("HTTP 429 -- Too many requests. The free tier allows 1 "
             "request per minute.")
_OTHER_ERROR = "HTTP 403 -- needs your consent for cfp on the site."


def _entry(pid):
    return {"id": pid, "name": pid.title(), "model": "free-model",
            "base_url": "https://pool.example/v1", "api_key": "k",
            "check_kind": "generic_http", "builtin": False,
            "status": "connected", "detail": "", "last_checked": None}


def _patch_pool(entries):
    act_script.region_pool = lambda role, needs=(): list(entries)


def _patch_dispatch(pid, behavior):
    def _fake(entry, system, user, model_name, max_tokens=None):
        return behavior(entry)
    act_script._DISPATCH["generic_http"] = _fake


def _restore_dispatch():
    import importlib
    importlib.reload(act_script)


def main():
    model_router.reset_health()

    # 1) every model rate-limited -> the honest verdict
    calls = []
    _patch_pool([_entry("a"), _entry("b"), _entry("c")])
    _patch_dispatch("generic_http", lambda e: (_ for _ in ()).throw(
        RuntimeError(_RL_ERROR)))
    notes = []
    act_script.set_route_note_sink(notes.append)
    res = act_script.call_model("coding", "a", "sys", "user")
    check("an all-rate-limited pool gives the honest verdict",
          not res.ok and "rate-limited" in res.error
          and "wait about a minute" in res.error
          and "direct-provider key" in res.error)
    check("...and it names the models it tried",
          "A" in res.error and "B" in res.error and "C" in res.error)
    check("...and doesn't spam a switch note per model",
          sum(1 for n in notes if "didn't answer" in n) <= 2)

    # 2) mixed failures keep the plain chain (the fix differs)
    calls.clear()
    notes.clear()
    behaviors = {"a": RuntimeError(_RL_ERROR),
                 "b": RuntimeError(_OTHER_ERROR),
                 "c": RuntimeError(_OTHER_ERROR)}

    def _mixed(entry):
        raise behaviors[entry["id"]]
    _patch_dispatch("generic_http", _mixed)
    res = act_script.call_model("coding", "a", "sys", "user")
    check("a mixed pool keeps the plain error chain",
          not res.ok and "No model in Settings answered" in res.error
          and "403" in res.error and "rate-limited" not in res.error)

    # 3) a working model still wins, switches noted
    notes.clear()
    acts = {"a": RuntimeError(_RL_ERROR), "b": "the answer"}

    def _last_wins(entry):
        out = acts[entry["id"]]
        if isinstance(out, Exception):
            raise out
        return out
    _patch_dispatch("generic_http", _last_wins)
    res = act_script.call_model("coding", "a", "sys", "user")
    check("a model that answers still wins after a rate-limited one",
          res.ok and res.text == "the answer" and res.provider == "b")
    check("...and the first switch is noted",
          any("didn't answer" in n for n in notes))

    act_script.set_route_note_sink(None)
    _restore_dispatch()
    model_router.reset_health()

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
