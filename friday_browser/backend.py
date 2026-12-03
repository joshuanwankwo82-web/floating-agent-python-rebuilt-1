"""BrowserBackend: the QObject the Browser window (qml/Main.qml) talks to.

Lives on the Qt GUI thread. It owns
  * the tab list (TabModel) -- each QML tab reports its title/URL/loading
    state here, and receives commands (load, back, run JavaScript, grab ...)
    through the `tabCommand` signal, answering with reply(reqId, ...);
  * the address bar's logic (URL or DuckDuckGo search, suggestions) and the
    history (history.py);
  * "Friday is browsing": while Friday's browser tools act on a page the
    window shows what he is doing, and Friday has his own tab (marked with
    his spark) that he reuses.

Friday's tools never touch this object from their own thread -- they go
through friday_browser.control, which posts every step onto the GUI thread.
"""
import itertools
import time

from PySide6.QtCore import (QAbstractListModel, QByteArray, QModelIndex, QObject,
                            Property, Qt, QTimer, Signal, Slot)

from . import history, search

MAX_CONSOLE = 200
FRIDAY_IDLE_MS = 6000        # the "Friday is browsing" badge fades this long after his last step


USER_STOPPED = "the user pressed Stop on the 'Friday is browsing' badge"


class TabModel(QAbstractListModel):
    ROLES = ("tabId", "title", "url", "loading", "progress", "icon", "canGoBack",
             "canGoForward", "friday", "secure", "startUrl")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def roleNames(self):
        return {Qt.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        i = role - Qt.UserRole
        if 0 <= i < len(self.ROLES):
            return self._rows[index.row()].get(self.ROLES[i])
        return None

    # -- python side ---------------------------------------------------------
    def rows(self):
        return [dict(r) for r in self._rows]

    def index_of(self, tab_id):
        for i, r in enumerate(self._rows):
            if r["tabId"] == tab_id:
                return i
        return -1

    def get(self, tab_id):
        i = self.index_of(tab_id)
        return dict(self._rows[i]) if i >= 0 else None

    def insert(self, pos, row):
        pos = max(0, min(pos, len(self._rows)))
        self.beginInsertRows(QModelIndex(), pos, pos)
        self._rows.insert(pos, row)
        self.endInsertRows()

    def remove(self, tab_id):
        i = self.index_of(tab_id)
        if i < 0:
            return False
        self.beginRemoveRows(QModelIndex(), i, i)
        del self._rows[i]
        self.endRemoveRows()
        return True

    def update(self, tab_id, **values):
        i = self.index_of(tab_id)
        if i < 0:
            return
        row = self._rows[i]
        changed = [k for k, v in values.items() if k in self.ROLES and row.get(k) != v]
        if not changed:
            return
        for k in changed:
            row[k] = values[k]
        idx = self.index(i)
        self.dataChanged.emit(idx, idx, [Qt.UserRole + self.ROLES.index(k) for k in changed])


class BrowserBackend(QObject):
    # QML <- python
    tabCommand = Signal(int, int, str, "QVariant")   # tabId, reqId, action, argument
    currentChanged = Signal()
    currentTabChanged = Signal()
    fridayChanged = Signal()
    historyChanged = Signal()
    toast = Signal(str)
    focusAddress = Signal()
    loginChanged = Signal()

    def __init__(self, parent=None, initial=""):
        super().__init__(parent)
        self._tabs = TabModel(self)
        self._ids = itertools.count(1)
        self._reqs = itertools.count(1)
        self._current = 0
        self._pending = {}           # reqId -> callback(ok, result)
        self._load_waiters = {}      # tabId -> [callback(event dict)]
        self._load_listeners = []    # callback(tabId, event dict) -- control's settle()
        self._console = {}           # tabId -> ["[level] message (source:line)"]
        self._friday_tab = 0
        self._friday_action = ""
        self._friday_active = False
        self._closing = False
        self.window = None           # set by create_window (real key input)
        self._stopped_at = 0.0       # when the user last pressed the badge's Stop
        # "Friday needs you to sign in" bar (control.request_user_login)
        self._login = {"active": False, "host": "", "reason": "", "save": True,
                       "canSave": True, "captured": False, "result": ""}
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(FRIDAY_IDLE_MS)
        self._idle.timeout.connect(self._friday_idle)
        url, _ = search.to_url(initial) if initial else ("", False)
        self.newTab(url, True)

    # == properties ==========================================================
    @Property(QObject, constant=True)
    def tabs(self):
        return self._tabs

    @Property(int, notify=currentChanged)
    def currentTabId(self):
        return self._current

    @Property(int, notify=currentChanged)
    def currentIndex(self):
        return self._tabs.index_of(self._current)

    @Property("QVariantMap", notify=currentTabChanged)
    def currentTab(self):
        """The tab on screen: url, title, loading, progress, canGoBack ..."""
        return self._tabs.get(self._current) or {}

    @Property(bool, notify=fridayChanged)
    def fridayActive(self):
        return self._friday_active

    @Property(str, notify=fridayChanged)
    def fridayAction(self):
        return self._friday_action

    @Property(int, notify=fridayChanged)
    def fridayTabId(self):
        return self._friday_tab

    @Property("QVariantMap", notify=loginChanged)
    def loginRequest(self):
        """The sign-in bar: active, host, reason, save (the "Save to Profile"
        box), canSave, captured (a password has been typed)."""
        return {k: v for k, v in self._login.items() if k != "result"}

    @Property(str, constant=True)
    def searchEngine(self):
        return search.SEARCH_ENGINE

    # == tabs (QML and python) ===============================================
    @Slot(str, bool, result=int)
    def newTab(self, url="", activate=True):
        tab_id = next(self._ids)
        pos = self._tabs.index_of(self._current) + 1 if self._current else self._tabs.rowCount()
        self._tabs.insert(pos, {
            "tabId": tab_id, "title": "", "url": url or "", "startUrl": url or "",
            "loading": bool(url), "progress": 0, "icon": "", "canGoBack": False,
            "canGoForward": False, "friday": False, "secure": url.startswith("https://")})
        if activate or not self._current:
            self.activate(tab_id)
        return tab_id

    @Slot(int)
    def closeTab(self, tab_id):
        i = self._tabs.index_of(tab_id)
        if i < 0:
            return
        was_current = tab_id == self._current
        self._tabs.remove(tab_id)
        self._console.pop(tab_id, None)
        for cb in self._load_waiters.pop(tab_id, []):
            cb({"status": "closed", "url": "", "error": "the tab was closed"})
        if tab_id == self._friday_tab:
            self._friday_tab = 0
            self.fridayChanged.emit()
        if self._tabs.rowCount() == 0:
            self._current = 0
            self.newTab("", True)            # the browser always has a tab
        elif was_current:
            rows = self._tabs.rows()
            self.activate(rows[min(i, len(rows) - 1)]["tabId"])

    @Slot(int)
    def activate(self, tab_id):
        if self._tabs.index_of(tab_id) < 0 or tab_id == self._current:
            return
        self._current = tab_id
        self.currentChanged.emit()
        self.currentTabChanged.emit()

    @Slot(int)
    def activateIndex(self, index):
        rows = self._tabs.rows()
        if rows:
            self.activate(rows[index % len(rows)]["tabId"])

    @Slot(int)
    def cycle(self, step):
        self.activateIndex(self._tabs.index_of(self._current) + step)

    @Slot(int, int)
    def moveTab(self, tab_id, to_index):
        i = self._tabs.index_of(tab_id)
        n = self._tabs.rowCount()
        to_index = max(0, min(to_index, n - 1))
        if i < 0 or i == to_index:
            return
        dest = to_index + 1 if to_index > i else to_index
        self._tabs.beginMoveRows(QModelIndex(), i, i, QModelIndex(), dest)
        self._tabs._rows.insert(to_index, self._tabs._rows.pop(i))
        self._tabs.endMoveRows()

    def _update(self, tab_id, **values):
        self._tabs.update(tab_id, **values)
        if tab_id == self._current:
            self.currentTabChanged.emit()

    # == address bar =========================================================
    @Slot(str)
    def navigate(self, text):
        """The address bar (or new-tab page) of the current tab."""
        url, _is_search = search.to_url(text)
        if url:
            self.load(self._current, url)

    @Slot(int, str)
    def load(self, tab_id, url):
        if self._tabs.index_of(tab_id) < 0:
            return
        self._update(tab_id, url=url, loading=True, progress=0,
                          secure=url.startswith("https://"))
        self.command(tab_id, "load", url)

    @Slot(str, result=str)
    def displayUrl(self, url):
        return search.display_url(url)

    @Slot(str, result=str)
    def hostOf(self, url):
        return search.host_of(url)

    @Slot(str, result="QVariantList")
    def suggest(self, text):
        """Address-bar suggestions: open as typed / search, then history."""
        text = (text or "").strip()
        if not text:
            return []
        url, is_search = search.to_url(text)
        first = ({"kind": "search", "label": text, "detail": f"Search {search.SEARCH_ENGINE}",
                  "url": url} if is_search else
                 {"kind": "url", "label": url, "detail": "Open", "url": url})
        out = [first]
        for e in history.suggest(text, 6):
            if e["url"] != url:
                out.append({"kind": "history", "label": e["label"], "detail": e["host"],
                            "url": e["url"]})
        if not is_search:
            out.append({"kind": "search", "label": text,
                        "detail": f"Search {search.SEARCH_ENGINE}", "url": search.search_url(text)})
        return out[:7]

    # == history =============================================================
    @Slot(str, result="QVariantList")
    def historyItems(self, query=""):
        return history.matches(query, 300)

    @Slot(int, result="QVariantList")
    def topSites(self, limit=8):
        return history.top_sites(limit)

    @Slot(str)
    def removeHistory(self, url):
        if history.remove(url):
            self.historyChanged.emit()

    @Slot()
    def clearHistory(self):
        history.clear()
        self.historyChanged.emit()
        self.toast.emit("History cleared")

    # == current-tab buttons ================================================
    @Slot()
    def goBack(self):
        self.command(self._current, "back")

    @Slot()
    def goForward(self):
        self.command(self._current, "forward")

    @Slot()
    def reload(self):
        self.command(self._current, "reload")

    @Slot()
    def stop(self):
        self.command(self._current, "stop")

    # == reports from the QML tabs ===========================================
    @Slot(int, "QVariantMap")
    def reportState(self, tab_id, state):
        values = {k: state[k] for k in ("title", "url", "loading", "progress", "icon",
                                        "canGoBack", "canGoForward") if k in state}
        if "url" in values:
            values["secure"] = str(values["url"]).startswith("https://")
            if "title" in values:
                history.set_title(values["url"], values["title"])
        self._update(tab_id, **values)

    @Slot(int, str, str, str)
    def reportLoad(self, tab_id, status, url, error):
        """status: started | succeeded | failed | stopped."""
        event = {"status": status, "url": url, "error": error}
        if status == "succeeded":
            row = self._tabs.get(tab_id) or {}
            if history.add(url, row.get("title", "")):
                self.historyChanged.emit()
        if status != "started":
            for cb in self._load_waiters.pop(tab_id, []):
                cb(event)
        for cb in list(self._load_listeners):
            cb(tab_id, event)

    @Slot(int, int, str, int, str)
    def reportConsole(self, tab_id, level, message, line, source):
        names = {0: "info", 1: "warning", 2: "error"}
        where = f" ({source}:{line})" if source else ""
        logs = self._console.setdefault(tab_id, [])
        logs.append(f"[{names.get(level, 'log')}] {message}{where}")
        del logs[:-MAX_CONSOLE]

    @Slot(int, bool, "QVariant")
    def reply(self, req_id, ok, result):
        cb = self._pending.pop(req_id, None)
        if cb is not None:
            cb(bool(ok), result)

    # == python API (GUI thread) for friday_browser.control ==================
    def command(self, tab_id, action, arg=None, callback=None):
        req = next(self._reqs)
        if callback is not None:
            self._pending[req] = callback
        self.tabCommand.emit(int(tab_id), req, action, arg if arg is not None else "")
        return req

    def forget(self, req_id):
        self._pending.pop(req_id, None)

    def wait_load(self, tab_id, callback):
        self._load_waiters.setdefault(tab_id, []).append(callback)

    def add_load_listener(self, fn):
        self._load_listeners.append(fn)

    def remove_load_listener(self, fn):
        if fn in self._load_listeners:
            self._load_listeners.remove(fn)

    def tab(self, tab_id):
        return self._tabs.get(tab_id)

    def current_tab(self):
        return self._tabs.get(self._current)

    def friday_tab(self, create=True):
        """Friday's own tab (made current). Reuses the current tab when it
        is an empty new tab; otherwise opens one next to it."""
        tab_id = self._friday_tab if self._tabs.index_of(self._friday_tab) >= 0 else 0
        if not tab_id and not create:
            return 0
        if not tab_id:
            cur = self._tabs.get(self._current)
            if cur is not None and not cur["url"] and not cur["loading"]:
                tab_id = cur["tabId"]
            else:
                tab_id = self.newTab("", True)
            self._update(tab_id, friday=True)
            self._friday_tab = tab_id
            self.fridayChanged.emit()
        self.activate(tab_id)
        return tab_id

    def close_friday_tab(self):
        tab_id = self._friday_tab
        if self._tabs.index_of(tab_id) < 0:
            return False
        self.closeTab(tab_id)
        return True

    def console_logs(self, tab_id):
        return list(self._console.get(tab_id, []))

    def clear_console(self, tab_id):
        self._console.pop(tab_id, None)

    def set_friday_action(self, text):
        """Friday is doing `text` (shown in the toolbar badge)."""
        self._friday_action = str(text or "")
        self._friday_active = True
        self._idle.start()
        self.fridayChanged.emit()

    def _friday_idle(self):
        self._friday_active = False
        self._friday_action = ""
        self.fridayChanged.emit()

    @Slot()
    def stopFriday(self):
        """The badge's Stop button: cancel what Friday is doing in the page
        right now, hide the badge, and have his browser_* tools refuse to
        carry on for a little while (control.STOP_SECONDS) -- so he hears
        "the user stopped you" instead of quietly continuing."""
        self._stopped_at = time.monotonic()
        if self._login["active"]:
            self._login["result"] = "cancel"
        self._idle.stop()
        self._friday_idle()
        pending, self._pending = self._pending, {}
        for cb in pending.values():
            cb(False, USER_STOPPED)
        waiters, self._load_waiters = self._load_waiters, {}
        for cbs in waiters.values():
            for cb in cbs:
                cb({"status": "stopped", "url": "", "error": USER_STOPPED})
        self.toast.emit("Stopped Friday's browsing")

    # -- the sign-in bar ----------------------------------------------------------
    def start_login(self, host, reason, can_save=True):
        self._login = {"active": True, "host": str(host or ""), "reason": str(reason or ""),
                       "save": bool(can_save), "canSave": bool(can_save), "captured": False,
                       "result": ""}
        self.loginChanged.emit()

    def login_state(self):
        return dict(self._login)

    def set_login_captured(self, captured):
        if self._login["active"] and self._login["captured"] != bool(captured):
            self._login["captured"] = bool(captured)
            self.loginChanged.emit()

    def end_login(self):
        if self._login["active"] or self._login["result"]:
            self._login = dict(self._login, active=False)
            self.loginChanged.emit()

    @Slot()
    def loginDone(self):
        """The bar's "I'm signed in" button."""
        if self._login["active"]:
            self._login["result"] = "done"
            self.loginChanged.emit()

    @Slot()
    def loginCancel(self):
        if self._login["active"]:
            self._login["result"] = "cancel"
            self.loginChanged.emit()

    @Slot(bool)
    def setLoginSave(self, save):
        if self._login["active"] and self._login["canSave"]:
            self._login["save"] = bool(save)
            self.loginChanged.emit()

    def stopped_recently(self, seconds):
        return self._stopped_at and time.monotonic() - self._stopped_at < seconds

    def clear_stop(self):
        self._stopped_at = 0.0

    def shutdown(self):
        self._closing = True
        if self._login["active"]:
            self._login["result"] = "closed"
        self._idle.stop()
        pending, self._pending = self._pending, {}
        for cb in pending.values():
            cb(False, "the browser was closed")
        waiters, self._load_waiters = self._load_waiters, {}
        for cbs in waiters.values():
            for cb in cbs:
                cb({"status": "closed", "url": "", "error": "the browser was closed"})
        try:
            from . import control
            control.unregister(self)
        except Exception:  # noqa: BLE001
            pass

    @property
    def closing(self):
        return self._closing

