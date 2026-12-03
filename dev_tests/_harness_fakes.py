"""Scripted models for driving the REAL harness (harness/loop.py) in tests.

    with scripted([reply("working", call("ide_write_file", path="a.py")),
                   reply("All done.")]) as model:
        result = harness.run(harness.RunConfig(...))
    model.seen      # one entry per model call: (system, [history item summaries], tools_off)

Every Settings entry in the plan gets the same ScriptedModel unless a dict
{entry_id: ScriptedModel} is passed. A reply may also be a
harness.adapters.ProviderError instance -- it is raised, like a real
provider failure.
"""
import contextlib
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import adapters  # noqa: E402


def call(name, **args):
    return (name, args, "")


def reply(text="", *calls):
    return adapters.ModelReply(text=text, calls=list(calls))


def _summary(item):
    if item.kind == "step":
        return ("step", item.text, [(c.name, c.args) for c in item.calls],
                [r.content for r in item.results])
    return (item.kind, str(item.content))


class ScriptedModel(adapters.BaseAdapter):
    dialect = "scripted"

    def __init__(self, replies, entry=None, text_mode=False):
        super().__init__(entry or {"id": "scripted", "model": "scripted"})
        self.replies = list(replies)
        self.seen = []
        self._text = text_mode

    @property
    def text_mode(self):
        return self._text

    def use_text_mode(self):
        self._text = True

    def complete(self, system, history, specs, text_mode=False, stop_check=None,
                 tools_off=False):
        self.seen.append((system, [_summary(i) for i in history.items], tools_off,
                          [s.name for s in specs or []]))
        if not self.replies:
            raise AssertionError("the harness asked the scripted model for more "
                                 "replies than the test scripted")
        nxt = self.replies.pop(0)
        if isinstance(nxt, BaseException):
            raise nxt
        return nxt


@contextlib.contextmanager
def scripted(replies_or_models):
    """Patch adapters.for_entry so every plan entry talks to a script."""
    if isinstance(replies_or_models, dict):
        models = replies_or_models

        def _for(entry, *a, **k):
            key = str(entry.get("id"))
            if key not in models:
                raise adapters.ProviderError("other", f"no script for {key}")
            return models[key]
        with mock.patch.object(adapters, "for_entry", _for):
            yield models
        return
    model = (replies_or_models if isinstance(replies_or_models, ScriptedModel)
             else ScriptedModel(replies_or_models))
    with mock.patch.object(adapters, "for_entry", lambda *a, **k: model):
        yield model


class Turn:
    """What one model call was given (for per_entry callbacks)."""

    def __init__(self, entry, system, history, specs, tools_off):
        self.entry, self.system, self.history = entry, system, history
        self.specs, self.tools_off = specs, tools_off

    @property
    def tool_names(self):
        return [s.name for s in self.specs or []] if not self.tools_off else []


@contextlib.contextmanager
def per_entry(fn):
    """Patch adapters.for_entry so each Settings entry answers through
    fn(turn) -> (ok, text, err). (False, None, None) is 'no answer, no
    message'; an err string is surfaced verbatim as that entry's error
    (connectivity-kind when it carries CONNECTIVITY_ERROR_TAG)."""
    from harness.adapters import CONNECTIVITY_ERROR_TAG

    class _Verbatim(adapters.ProviderError):
        def friendly(self, label):
            return self.detail

    class _Adapter(adapters.BaseAdapter):
        dialect = "per-entry"

        def complete(self, system, history, specs, text_mode=False, stop_check=None,
                     tools_off=False):
            ok, text, err = fn(Turn(self.entry, system, history, specs, tools_off))
            if ok:
                return adapters.ModelReply(text=text or "")
            raise _Verbatim("connectivity" if err and CONNECTIVITY_ERROR_TAG in err
                            else "other", err or "")

    with mock.patch.object(adapters, "for_entry", lambda entry, *a, **k: _Adapter(entry)):
        yield
