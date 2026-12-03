"""Context management: keep a long task inside the model's window.

Two moves, both deterministic (no extra model call, nothing invented):

1. shrink -- results of older steps are re-rendered at a small cap (the
   newest KEEP_RECENT steps stay at full size);
2. fold   -- if that's still too big, the oldest steps are replaced by one
   "Earlier in this task" note listing every call made and how it went.

The first user message (the request itself) is never touched.
"""
from __future__ import annotations

import json

KEEP_RECENT = 3
OLD_RESULT_CAP = 1_500
FOLD_RESULT_PREVIEW = 220


def size_of(history) -> int:
    total = 0
    for item in history.items:
        if item.kind == "step":
            total += len(item.text or "")
            for c, r in zip(item.calls, item.results):
                total += len(json.dumps(c.args, default=str)) + len(c.name) + 40
                total += min(len(r.content or ""), item.result_cap)
        else:
            total += len(str(item.content or ""))
    return total


def fit(history, limit_chars: int, trace=None, force=False) -> bool:
    """Shrink/fold `history` in place until it fits. Returns True if it
    changed anything."""
    if not force and size_of(history) <= limit_chars:
        return False
    before = size_of(history)
    steps = [i for i in history.items if i.kind == "step"]
    for step in steps[:-KEEP_RECENT] if len(steps) > KEEP_RECENT else []:
        step.result_cap = min(step.result_cap, OLD_RESULT_CAP)
    if force:
        for step in steps[-KEEP_RECENT:]:
            step.result_cap = min(step.result_cap, OLD_RESULT_CAP * 2)
    folded = 0
    while size_of(history) > limit_chars:
        steps = [i for i in history.items if i.kind == "step"]
        if len(steps) <= 1:
            # one enormous step: cut its results harder
            if steps and steps[0].result_cap > 400:
                steps[0].result_cap = max(400, steps[0].result_cap // 2)
                continue
            break
        oldest = steps[0]
        _fold(history, oldest)
        folded += 1
    if trace is not None:
        trace.event("compaction", before_chars=before, after_chars=size_of(history),
                    folded_steps=folded, forced=force)
    return True


def _fold(history, step):
    lines = []
    for c, r in zip(step.calls, step.results):
        preview = " ".join((r.content or "").split())[:FOLD_RESULT_PREVIEW]
        lines.append(f"- {c.name}({json.dumps(c.args, ensure_ascii=False, default=str)[:160]}) "
                     f"-> {r.status}: {preview}")
    if step.text and not step.calls:
        lines.append(f"- (you said) {' '.join(step.text.split())[:FOLD_RESULT_PREVIEW]}")
    idx = history.items.index(step)
    history.items.pop(idx)
    summary = None
    for item in history.items:
        if item.kind == "summary":
            summary = item
            break
    if summary is None:
        from .loop import Item  # noqa: PLC0415
        summary = Item("summary", "(Earlier in this task -- these calls already ran; "
                                  "don't repeat them unless something changed:)")
        history.items.insert(1, summary)
    summary.content += "\n" + "\n".join(lines)
