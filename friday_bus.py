"""Typed, thread-safe publish/subscribe event bus for Friday subsystems.

Decouples runtime producers (`harness`, `memory`, `settings_store`,
`permissions`, `qt_panel_bridge`, `app_panels`) from UI panels, telemetry,
and plugins without circular imports or scattered `_listeners` lists.

Topic conventions:
  - `settings.changed`       -- AI models added, removed, edited, or checked
  - `profile.changed`        -- User profile updated
  - `permissions.changed`    -- `{changed: [permission_id, ...]}`
  - `memory.remembered`      -- `{id, category}`
  - `memory.forgotten`       -- `{id}`
  - `memory.turn_logged`     -- `{id, role}`
  - `panels.opened`          -- `{key, label}`
  - `panels.closed`          -- `{key, label}`
  - `harness.run_started`    -- `{surface, ide_scoped, tools_offered, tools_total}`
  - `harness.tool_called`    -- `{surface, tool, status, ok}`
  - `harness.failover`       -- `{surface, from_model, to_model}`
  - `harness.run_finished`   -- `{surface, ok, stopped, steps, tool_calls, tokens}`
"""
from __future__ import annotations

import threading
import time
import weakref
from collections import deque
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class BusEvent:
    topic: str
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    source: str = ""


def _matches(pattern: str, topic: str) -> bool:
    if pattern == "*" or pattern == topic:
        return True
    if pattern.endswith(".*"):
        prefix = pattern[:-1]  # keep trailing dot, e.g. "harness."
        return topic.startswith(prefix) or topic == pattern[:-2]
    return False


class Subscription:
    """Handle returned by `EventBus.subscribe(...)`; supports `with` blocks."""

    __slots__ = ("_bus", "_id", "pattern", "_closed")

    def __init__(self, bus_inst: "EventBus", sub_id: int, pattern: str):
        self._bus = bus_inst
        self._id = sub_id
        self.pattern = pattern
        self._closed = False

    @property
    def active(self) -> bool:
        return not self._closed

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._bus._unsubscribe(self._id)

    unsubscribe = close

    def __enter__(self) -> "Subscription":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


class EventBus:
    """Thread-safe in-process pub/sub bus with wildcard routing & ring history."""

    def __init__(self, history_limit: int = 256):
        self._lock = threading.RLock()
        self._next_id = 1
        self._subs: dict[int, tuple[str, object, bool]] = {}
        self._history: deque[BusEvent] = deque(maxlen=max(16, history_limit))

    def subscribe(
        self,
        pattern: str,
        handler: Callable[[BusEvent], None],
        *,
        weak: bool = False,
    ) -> Subscription:
        pat = str(pattern or "*").strip() or "*"
        ref: object = handler
        is_weak = False
        if weak:
            try:
                ref = (
                    weakref.WeakMethod(handler)
                    if hasattr(handler, "__self__") and handler.__self__ is not None
                    else weakref.ref(handler)
                )
                is_weak = True
            except TypeError:
                ref = handler
                is_weak = False
        with self._lock:
            sid = self._next_id
            self._next_id += 1
            self._subs[sid] = (pat, ref, is_weak)
        return Subscription(self, sid, pat)

    def _unsubscribe(self, sid: int) -> None:
        with self._lock:
            self._subs.pop(sid, None)

    def publish(
        self,
        topic: str,
        payload: dict | None = None,
        *,
        source: str = "",
        **fields,
    ) -> BusEvent:
        merged = dict(payload or {})
        if fields:
            merged.update(fields)
        ev = BusEvent(
            topic=str(topic),
            payload=merged,
            timestamp=time.time(),
            source=str(source or ""),
        )
        dead_ids: list[int] = []
        targets: list[Callable[[BusEvent], None]] = []
        with self._lock:
            self._history.append(ev)
            for sid, (pat, ref, is_weak) in list(self._subs.items()):
                fn = ref() if is_weak else ref
                if fn is None:
                    dead_ids.append(sid)
                    continue
                if _matches(pat, ev.topic):
                    targets.append(fn)
            for sid in dead_ids:
                self._subs.pop(sid, None)
        for fn in targets:
            try:
                fn(ev)
            except Exception:  # noqa: BLE001 -- subscriber isolation
                pass
        return ev

    def recent(self, pattern: str = "*", limit: int = 50) -> list[BusEvent]:
        pat = str(pattern or "*").strip() or "*"
        with self._lock:
            matched = [e for e in self._history if _matches(pat, e.topic)]
        return matched[-max(1, int(limit)):]

    def clear_history(self) -> None:
        with self._lock:
            self._history.clear()

    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subs)


_DEFAULT_BUS = EventBus()
BUS = _DEFAULT_BUS


def bus() -> EventBus:
    return _DEFAULT_BUS


def publish(
    topic: str,
    payload: dict | None = None,
    *,
    source: str = "",
    **fields,
) -> BusEvent:
    return _DEFAULT_BUS.publish(topic, payload, source=source, **fields)


def subscribe(
    pattern: str,
    handler: Callable[[BusEvent], None],
    *,
    weak: bool = False,
) -> Subscription:
    return _DEFAULT_BUS.subscribe(pattern, handler, weak=weak)


def recent(pattern: str = "*", limit: int = 50) -> list[BusEvent]:
    return _DEFAULT_BUS.recent(pattern, limit=limit)
