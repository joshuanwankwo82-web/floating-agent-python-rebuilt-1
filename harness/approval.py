"""Approval for irreversible tools (registry.IRREVERSIBLE_TOOLS).

A call needs the user's go-ahead unless one of these holds:

1. the user's own message for this turn plainly asks for that action
   ("send the email to Ada", "push to main", "delete the milk task") --
   the request IS the approval;
2. a host approver callback (a UI prompt) says yes;
3. the call was blocked earlier, Friday asked, and the user's next
   message is a yes ("yes", "go ahead", "do it") -- the pending call is
   granted for that turn.

Otherwise the tool does NOT run; the model receives an
approval_needed result telling it to ask the user, and the call is
remembered as pending (30 minutes).
"""
from __future__ import annotations

import json
import re
import threading
import time

PENDING_TTL_S = 30 * 60

# What the user has to say for the request itself to count as approval.
# Scoped per action + target noun so benign requests ("check my email",
# "delete task #3") never cross-authorize unrelated irreversible tools
# ("send_email", "remove_ai_model", "forget").
INTENT_PATTERNS = {
    "send_email": (
        r"\b(?:send|reply|write back|forward)\b"
        r"|\b(?:write|compose)\s+(?:an?\s+)?(?:e-?mail|mail|message)\b"
        r"|\be-?mail\s+(?:to\s+)?\S+@"
    ),
    "ide_git_push": r"\bpush\b|\bpublish\b|\bupload (?:it|the code|to github)\b",
    "remove_ai_model": (
        r"\b(?:remove|delete|drop|get rid of)\b.*\b(?:model|provider|key|connection|"
        r"endpoint|entry|gemini|groq|mistral|openai|claude|anthropic|ollama|openrouter|deepseek)\b"
        r"|\b(?:model|provider|key|connection|endpoint|entry)\b.*\b(?:remove|delete|drop)\b"
    ),
    "delete_task": (
        r"\b(?:delete|remove|clear|drop|get rid of)\b"
        r"(?!\s+(?:the\s+)?(?:model|provider|api\s+key|memory|fact)\b)"
    ),
    "forget": (
        r"\b(?:forget|erase|wipe)\b"
        r"|\b(?:delete|remove)\b.*\b(?:memory|memories|fact|remembered|about me)\b"
    ),
}

_AFFIRMATIVE_RE = re.compile(
    r"^\s*(?:yes|yeah|yep|yup|sure|ok(?:ay)?|confirm(?:ed)?|approved?|go(?: ahead)?|"
    r"do it|proceed|please do|send it|push it|delete it|go for it|sounds good|"
    r"that'?s fine|correct|y)\b[\s.!,]*", re.IGNORECASE)
_NEGATIVE_RE = re.compile(r"\b(no|don'?t|do not|stop|cancel|wait|hold on|never)\b",
                          re.IGNORECASE)

_lock = threading.Lock()
_pending: dict = {}            # (scope, tool) -> (time, args_json)


def is_affirmative(text: str) -> bool:
    t = (text or "").strip()
    return bool(_AFFIRMATIVE_RE.match(t)) and not _NEGATIVE_RE.search(t)


def _canon(args) -> str:
    try:
        return json.dumps(args or {}, sort_keys=True, default=str)
    except Exception:  # noqa: BLE001
        return str(args)


class ApprovalGate:
    """One per run. `user_text` is this turn's request; `approver` is an
    optional callable(tool, args) -> True/False/None (None = can't ask)."""

    def __init__(self, user_text: str, scope: str = "chat", approver=None):
        self.user_text = str(user_text or "")
        self.scope = scope
        self.approver = approver
        self._granted_pending: dict[str, str] = {}
        self._consumed_pending: set[str] = set()
        if is_affirmative(self.user_text):
            now = time.time()
            with _lock:
                for (sc, tool), (when, saved_args) in list(_pending.items()):
                    if sc == scope and now - when < PENDING_TTL_S:
                        self._granted_pending[tool] = saved_args
                        _pending.pop((sc, tool), None)

    @staticmethod
    def _matches_saved_target(tool: str, args: dict, saved_canon: str) -> bool:
        """Ensure a confirmed pending call still targets the same recipient/id
        the user actually said 'yes' to, while allowing minor wording edits."""
        if _canon(args) == saved_canon:
            return True
        try:
            saved = json.loads(saved_canon)
        except Exception:  # noqa: BLE001
            return False
        if not isinstance(saved, dict):
            return False
        for key in ("to", "id", "task_id", "name", "remote", "branch"):
            if key in saved and str(saved.get(key) or "").strip().lower() != str((args or {}).get(key) or "").strip().lower():
                return False
        return True

    def check(self, tool: str, args: dict) -> tuple[bool, str]:
        """(allowed, reason). Reason is 'request', 'confirmed', 'approver'
        when allowed, or the message for the model when not."""
        if tool in self._granted_pending:
            saved_canon = self._granted_pending.pop(tool)  # single-use consumption
            self._consumed_pending.add(tool)
            if self._matches_saved_target(tool, args or {}, saved_canon):
                return True, "confirmed"
        elif tool not in self._consumed_pending:
            pattern = INTENT_PATTERNS.get(tool)
            if pattern and re.search(pattern, self.user_text, re.IGNORECASE) \
                    and not re.search(r"\b(don'?t|do not|never)\b", self.user_text, re.IGNORECASE):
                return True, "request"
        if self.approver is not None:
            try:
                verdict = self.approver(tool, dict(args or {}))
            except Exception:  # noqa: BLE001
                verdict = None
            if verdict is True:
                return True, "approver"
            if verdict is False:
                return False, (f"The user declined {tool}. Do not try it again; "
                               "tell them it was not done.")
        with _lock:
            _pending[(self.scope, tool)] = (time.time(), _canon(args))
        return False, (
            f"Approval needed: {tool} can't be undone, and the user hasn't "
            "asked for it in so many words, so it did NOT run. Ask the user "
            "to confirm in one short sentence (say exactly what will happen), "
            "then stop. If they say yes, it will be allowed on their next message.")


def clear_pending():
    with _lock:
        _pending.clear()
