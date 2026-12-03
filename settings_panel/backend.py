"""Qt bridge between the QML Settings panel and Friday's existing settings code.

No settings logic lives here that isn't already in settings_store,
settings_checks, provider_autodetect or user_profile -- this file only
adapts them to Qt: a list model for the connection rows, slots for the
buttons, and signals for results that arrive from worker threads.
"""
import os
import sys
import threading
import time

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, Qt,
                            QTimer, QUrl, Property, Signal, Slot)
from PySide6.QtGui import QDesktopServices

import model_kinds
import permissions
import model_rank
import skill_manager
import token_meter
import provider_autodetect as pa
import settings_checks
import settings_store
import user_profile

AUTO_DETECT = "-- auto-detect from my key --"
_CHECK_SLOTS = threading.BoundedSemaphore(4)
_SEP = "\x1f"
# The Keys & Connect tabs: (id, label, storage buckets shown). "All" shows
# every bucket, including services that fit no tab (Research = web search).
CATEGORIES = [
    ("all", "All", None),
    ("text", "Text", ("Voice", "Thinking", "Planning", "Review", "Verify",
                      "Coding", "Text Generation")),
    ("image", "Image", ("Image Generation",)),
    ("video", "Video", ("Video Generation",)),
    ("audio", "Audio", ("Audio Generation",)),
    ("transcription", "Transcription", ("Transcription",)),
    ("embedding", "Embedding", ("Embedding",)),
]
_CATEGORY_FACULTIES = {cid: facs for cid, _label, facs in CATEGORIES}
# Where "+ Add model" puts a new entry while a tab is open.
_ADD_FACULTY = {"all": "Thinking", "text": "Thinking",
                "image": "Image Generation", "video": "Video Generation",
                "audio": "Audio Generation", "transcription": "Transcription",
                "embedding": "Embedding"}
_TIER_LABELS = [("free", "[FREE]"), ("trial", "[TRIAL]"),
                ("paid", "[PAID]"), ("unstated", "[open]")]

# The dark palette used by every other Friday panel (ide.py's default theme).
FALLBACK_THEME = {
    "editor": "#151517", "panel": "#1b1b1e", "chat": "#151517",
    "input": "#1e1e21", "border": "#35353b", "border_soft": "#29292e",
    "fg": "#e7e6e3", "fg_bright": "#f0efec", "fg_dim": "#b2b1b8",
    "fg_faint": "#909098", "accent": "#c7c3bc", "accent_hover": "#37373d",
    "success": "#a9bda6", "danger": "#d39b9e", "warn": "#c4b598",
    "hover": "#303035", "caret": "#c7c3bc",
}


def theme_colors():
    """Friday's current theme (grey/black/white -- Friday's circle -> Theme),
    from the IDE's live palette if that module is loaded."""
    try:
        import friday_theme
        colors = friday_theme.qml_colors()
    except Exception:  # noqa: BLE001
        colors = dict(FALLBACK_THEME)
    ide = sys.modules.get("ide")
    if ide is not None and getattr(ide, "active_theme", None) is not None:
        return colors           # qml_colors() already used ide.THEMES
    if ide is not None and isinstance(getattr(ide, "C", None), dict):
        colors.update({k: v for k, v in ide.C.items()
                       if k in colors and isinstance(v, str)})
    return colors


def _connection_fields(entry):
    """What a connectivity verdict depends on -- a change means re-check."""
    return tuple(str(entry.get(k) or "").strip()
                 for k in ("model", "api_key", "base_url", "api_style"))


def _connection_changed(before, after):
    """True when the model, key or URL changed, or the API style switched
    (a style merely filled in where none was stored isn't a change)."""
    if before[:3] != after[:3]:
        return True
    return bool(before[3] and after[3] and before[3] != after[3])


def _auto_summary_text(results):
    """"New models: 3 connected, 1 not connected, 1 unchanged (temporary)"."""
    if not results:
        return ""
    ok = results.count("connected")
    bad = results.count("error")
    kept = results.count("kept")
    parts = []
    if ok:
        parts.append(f"{ok} connected")
    if bad:
        parts.append(f"{bad} not connected")
    if kept:
        parts.append(f"{kept} couldn't be checked right now (rate limit/outage)")
    noun = "New model" if len(results) == 1 else "New models"
    return f"{noun}: " + ", ".join(parts) if parts else ""


_PROFILE_TEXT = ("name", "dev_names", "bio", "interests", "goals", "photo")


def _refresh_chat_badges():
    """Open Chat windows re-read the user's name/photo right away, through
    the shared panel event hub (qt_panel_bridge.events)."""
    import qt_panel_bridge
    qt_panel_bridge.announce_profile_changed()


def _announce_models_changed():
    """Open Chat windows refresh their model picker (names, status dots)."""
    import qt_panel_bridge
    qt_panel_bridge.announce_models_changed()


def _ok_code(ok):
    """check result -> signal code: 1 ok, 0 failed, -1 temporary (ok is None)."""
    return -1 if ok is None else (1 if ok else 0)


def _key(faculty, entry_id):
    return f"{faculty}{_SEP}{entry_id}"


def _split(key):
    faculty, _, entry_id = key.partition(_SEP)
    return faculty, entry_id


def _model_hint_text(hint):
    if hint and hint.get("model_hint"):
        return f"e.g. {hint['model_hint']}  \u2014  or use Fetch models"
    return ""


_SCORE_SOURCES = {
    "aa": "Artificial Analysis Intelligence Index (via OpenRouter)",
    "arena": "Design Arena Elo (via OpenRouter)",
    "price": "estimate -- no benchmark published for this model; inferred from its "
             "OpenRouter price, release date and context length",
    "family": "estimate -- no benchmark published for this model; taken from the "
              "nearest benchmarked model in its family",
}
# Hosts of Friday's built-in entries, for naming providers in the token totals.
_BUILTIN_HOSTS = {"generativelanguage.googleapis.com": "Google Gemini",
                  "api.groq.com": "Groq", "api.mistral.ai": "Mistral",
                  "api.stability.ai": "Stability AI", "api.ideogram.ai": "Ideogram",
                  "api.cloudflare.com": "Cloudflare Workers AI",
                  "api.openai.com": "OpenAI"}


def _provider_name(host, entries_by_host):
    """A token-total host -> the name people know it by: a preset's name,
    else one of the user's own entries on that host, else the host."""
    if host in _BUILTIN_HOSTS:
        return _BUILTIN_HOSTS[host]
    names = [p["name"] for p in pa.COMMON_PROVIDERS
             if token_meter.host_of(p.get("base_url") or "") == host]
    if names:
        name = min(names, key=len)
        return name.split(" (")[0]
    return entries_by_host.get(host) or host or "unknown"
# Unscored models sort by their latest check: working ones first.
_STATUS_ORDER = {"connected": 0, "unknown": 1, "error": 2}


def _token_key(entry):
    return token_meter.key_for(token_meter.host_of(entry), entry.get("model") or "")


def _rank_key(entry, kind, position):
    """Best first: scored models by their standing among every model scored
    for that kind (so a top image model and a top text model sit together
    in the All tab), then unscored models by status, then as added."""
    model = entry.get("model") or ""
    pct = model_rank.percentile(model, kind)
    if pct is not None:
        return (0, -pct, -(model_rank.score_for(model, kind) or (0,))[0], position)
    status = _STATUS_ORDER.get(entry.get("status") or "unknown", 1)
    return (1, status, 0, position)


class ConnectionsModel(QAbstractListModel):
    """One row per configured model/service, in settings_store.FACULTIES order.

    Rows are inserted/removed individually (never a full reset) so the
    QML ListView can animate additions, removals and the rows that move
    to fill the gap.
    """
    ROLES = ("key", "faculty", "entryId", "name", "modelName", "maskedKey",
             "status", "detail", "selected", "score", "scoreSource",
             "scoreEstimated", "tokens", "tokenTotal")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def roleNames(self):
        return {Qt.UserRole + i: name.encode() for i, name in enumerate(self.ROLES)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        i = role - Qt.UserRole
        if 0 <= i < len(self.ROLES):
            return self._rows[index.row()].get(self.ROLES[i])
        return None

    def rows(self):
        return self._rows

    def index_of(self, key):
        for i, row in enumerate(self._rows):
            if row["key"] == key:
                return i
        return -1

    def update_row(self, key, **changes):
        i = self.index_of(key)
        if i < 0:
            return
        self._rows[i].update(changes)
        idx = self.index(i)
        self.dataChanged.emit(idx, idx)

    def sync(self, new_rows):
        """Move from the current rows to `new_rows` with minimal row signals
        (removes, moves -- the ranking reorders rows -- inserts, changes)."""
        new_keys = [r["key"] for r in new_rows]
        keep = set(new_keys)
        for i in range(len(self._rows) - 1, -1, -1):
            if self._rows[i]["key"] not in keep:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self._rows[i]
                self.endRemoveRows()
        for i, row in enumerate(new_rows):
            j = next((n for n in range(i, len(self._rows))
                      if self._rows[n]["key"] == row["key"]), -1)
            if j < 0:
                self.beginInsertRows(QModelIndex(), i, i)
                self._rows.insert(i, row)
                self.endInsertRows()
                continue
            if j != i:
                self.beginMoveRows(QModelIndex(), j, j, QModelIndex(), i)
                self._rows.insert(i, self._rows.pop(j))
                self.endMoveRows()
            if self._rows[i] != row:
                self._rows[i] = row
                self.dataChanged.emit(self.index(i), self.index(i))


class SkillsModel(QAbstractListModel):
    """Incremental Qt list model for the Settings -> Skills page."""

    ROLES = (
        "skillId", "name", "description", "category", "categoryLabel",
        "skillEnabled", "builtin", "updatable", "updating", "sourceType",
        "source", "sourceDisplay", "skillPath", "filesCount", "badgesText",
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._role_map = {
            Qt.UserRole + 1 + idx: name.encode("utf-8")
            for idx, name in enumerate(self.ROLES)
        }
        self._role_name = {
            Qt.UserRole + 1 + idx: name
            for idx, name in enumerate(self.ROLES)
        }

    def roleNames(self):
        return self._role_map

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        key = self._role_name.get(role)
        if key is None:
            return None
        return self._rows[index.row()].get(key)

    def sync(self, new_rows):
        new_ids = {r["skillId"] for r in new_rows}
        for i in range(len(self._rows) - 1, -1, -1):
            if self._rows[i]["skillId"] not in new_ids:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self._rows[i]
                self.endRemoveRows()
        for i, row in enumerate(new_rows):
            j = next(
                (n for n in range(i, len(self._rows))
                 if self._rows[n]["skillId"] == row["skillId"]),
                -1,
            )
            if j < 0:
                self.beginInsertRows(QModelIndex(), i, i)
                self._rows.insert(i, row)
                self.endInsertRows()
                continue
            if j != i:
                self.beginMoveRows(QModelIndex(), j, j, QModelIndex(), i)
                self._rows.insert(i, self._rows.pop(j))
                self.endMoveRows()
            if self._rows[i] != row:
                self._rows[i] = row
                self.dataChanged.emit(self.index(i), self.index(i))


_SKILL_FILTER_TABS = [
    ("all", "All"),
    ("installed", "Installed"),
    ("frontend", "Frontend"),
    ("ui-design", "UI Design"),
    ("backend", "Backend"),
    ("database", "Database"),
    ("fullstack", "Full-stack"),
    ("builtin", "Built-in"),
]
_SKILL_INSTALL_CATEGORY_OPTIONS = [
    ("Auto-detect", "auto"),
    ("Frontend", "frontend"),
    ("UI Design", "ui-design"),
    ("Backend", "backend"),
    ("Database", "database"),
    ("Full-stack", "fullstack"),
]
_SKILL_LABEL_TO_CAT = {lbl.lower(): cid for lbl, cid in _SKILL_INSTALL_CATEGORY_OPTIONS}
_SKILL_LABEL_TO_CAT.update({cid: cid for _lbl, cid in _SKILL_INSTALL_CATEGORY_OPTIONS})


class SettingsBackend(QObject):
    """Everything the QML panel can ask for. Lives on the Qt GUI thread."""

    countsChanged = Signal()
    categoryChanged = Signal()
    selectionChanged = Signal()
    fetchFinished = Signal("QVariantMap")
    notice = Signal(str, str)
    loadErrorChanged = Signal()
    tokensChanged = Signal()
    _tokensDirty = Signal()           # from token_meter, on any thread
    _scoresRefreshed = Signal()
    # ok: 1 = connected, 0 = failed, -1 = temporary (keep the old status)
    _checkDone = Signal(str, int, str)
    _checkAllDone = Signal()
    checkingAllChanged = Signal()
    _autoDone = Signal("QVariantList")
    autoCheckChanged = Signal()
    permissionsChanged = Signal()
    _permissionsDirty = Signal()      # from permissions listeners, any thread
    profileChanged = Signal(str)      # a web login was saved elsewhere (Friday) -> reload
    _profileDirty = Signal(str)       # from user_profile listeners, any thread
    _modelsDirty = Signal()           # Friday changed the models (settings_store listener)
    usageChanged = Signal()           # Friday used a permission (shown under each switch)
    _usageDirty = Signal()            # from permissions usage listeners, any thread
    _fetchDone = Signal("QVariantMap")
    skillsChanged = Signal()
    skillOpChanged = Signal()
    _skillsDirty = Signal()           # from skill_manager listeners, any thread
    _skillProgress = Signal("QVariantMap")
    _skillOpDone = Signal("QVariantMap")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = ConnectionsModel(self)
        self._skills_model = SkillsModel(self)
        self._skill_filter = "all"
        self._skill_search = ""
        self._installing_skill = False
        self._updating_skills = set()
        self._skill_status = ""
        self._skill_status_error = False
        self._skill_phase = ""
        self._skill_progress = -1.0
        self._skill_detail = ""
        self._skill_op_started = 0.0
        self._skill_cancel_event = threading.Event()
        self._skills_installed_all = []
        self._skills_builtin_all = []
        self._data = {}
        self._selected = set()
        self._checking = set()
        self._category = "all"
        self._closing = False
        self._load_error = ""
        self._display_to_id = {}
        self._bulk_models = []
        self._kinds = {}          # model id -> {"kind", "source"} from the last fetch
        self._fetch_faculty = ""
        self._fetch_serial = 0
        self._checking_all = False
        self._all_keys = set()       # rows the running "Check all" owns
        self._auto_keys = set()      # rows an automatic (just added/edited) check owns
        self._auto_results = {}      # key -> "connected" | "error" | "kept" for the summary
        self._auto_summary = ""
        self._checkDone.connect(self._finish_check)
        self._checkAllDone.connect(self._finish_check_all)
        self._autoDone.connect(self._finish_auto_check)
        self._fetchDone.connect(self._finish_fetch)
        # Token counts arrive from worker threads; repaint at most ~3x/second.
        self._token_timer = QTimer(self)
        self._token_timer.setSingleShot(True)
        self._token_timer.setInterval(300)
        self._token_timer.timeout.connect(self._refresh_tokens)
        self._tokensDirty.connect(self._token_timer.start)
        token_meter.add_listener(self._tokensDirty.emit)
        self._permissionsDirty.connect(self.permissionsChanged)
        permissions.add_listener(self._on_permissions_changed)
        # Friday saving a web login (browser_login) refreshes the Profile page
        self._profile_seen = {}           # site -> credential row as the page last loaded it
        self._profileDirty.connect(self.profileChanged)
        user_profile.add_listener(self._on_profile_changed)
        self._modelsDirty.connect(self._reload_models)
        self._usageDirty.connect(self.usageChanged)
        permissions.add_usage_listener(self._usageDirty.emit)
        settings_store.add_listener(self._modelsDirty.emit)
        self._skillsDirty.connect(self._reload_skills)
        self._skillProgress.connect(self._on_skill_progress)
        self._skillOpDone.connect(self._finish_skill_op)
        self._skill_elapsed_timer = QTimer(self)
        self._skill_elapsed_timer.setInterval(200)
        self._skill_elapsed_timer.timeout.connect(self.skillOpChanged.emit)
        skill_manager.add_listener(self._skillsDirty.emit)
        self._scoresRefreshed.connect(self._rebuild)
        try:
            self._data = settings_store.load()
        except Exception as exc:  # noqa: BLE001
            self._load_error = str(exc) or exc.__class__.__name__
        self._rebuild()
        self._reload_skills()
        model_rank.refresh_in_background(self._scoresRefreshed.emit)

    # -- properties -----------------------------------------------------
    @Property(QObject, constant=True)
    def connections(self):
        return self._model

    @Property(str, notify=loadErrorChanged)
    def loadError(self):
        return self._load_error

    def _counts(self):
        return settings_store.connection_counts(
            self._data, _CATEGORY_FACULTIES[self._category])

    # -- tabs -------------------------------------------------------------
    @Property("QVariantList", constant=True)
    def categories(self):
        return [{"id": cid, "label": label} for cid, label, _f in CATEGORIES]

    @Property(str, notify=categoryChanged)
    def category(self):
        return self._category

    @Property(str, notify=categoryChanged)
    def addFaculty(self):
        return _ADD_FACULTY[self._category]

    @Property("QVariantMap", notify=countsChanged)
    def categoryCounts(self):
        """Models per tab, e.g. {"all": 12, "text": 7, ...}."""
        out = {}
        for cid, _label, facs in CATEGORIES:
            out[cid] = sum(len(entries) for fac, entries in self._data.items()
                           if facs is None or fac in facs)
        return out

    def _reveal(self, faculty):
        """A new entry landing outside the open tab switches to the tab that
        shows it (or All), so it never seems to vanish. Caller rebuilds."""
        shown = _CATEGORY_FACULTIES[self._category]
        if shown is None or faculty in shown:
            return
        self._category = next((cid for cid, _l, facs in CATEGORIES
                               if facs and faculty in facs), "all")
        self.categoryChanged.emit()

    @Slot(str)
    def setCategory(self, category):
        if category not in _CATEGORY_FACULTIES or category == self._category:
            return
        self._category = category
        self.categoryChanged.emit()
        self._rebuild()

    @Property(int, notify=countsChanged)
    def connectedCount(self):
        return self._counts()["connected"]

    @Property(int, notify=countsChanged)
    def notConnectedCount(self):
        return self._counts()["not_connected"]

    @Property(int, notify=countsChanged)
    def notCheckedCount(self):
        return self._counts()["not_checked"]

    @Property(int, notify=selectionChanged)
    def selectedCount(self):
        live = {r["key"] for r in self._model.rows()}
        return len(self._selected & live)

    @Property("QVariantList", constant=True)
    def providerNames(self):
        return [AUTO_DETECT] + [p["name"] for p in pa.COMMON_PROVIDERS]

    # -- rows -----------------------------------------------------------
    def _entry(self, key):
        faculty, entry_id = _split(key)
        for entry in self._data.get(faculty, []):
            if entry.get("id") == entry_id:
                return faculty, entry
        return faculty, None

    def _row_for(self, faculty, entry, status=None):
        key = _key(faculty, entry["id"])
        kind = model_kinds.faculty_kind(faculty) or "text"
        hit = model_rank.score_for(entry.get("model") or "", kind)
        used = token_meter.model_total(_token_key(entry))
        return {
            "key": key, "faculty": faculty, "entryId": entry["id"],
            "name": entry.get("name", ""),
            "modelName": entry.get("model") or "\u2014",
            "maskedKey": settings_store.mask_key(entry.get("api_key", "")),
            "status": status or entry.get("status") or "unknown",
            "detail": entry.get("detail") or "",
            "selected": key in self._selected,
            "score": model_rank.score_label(entry.get("model") or "", kind),
            "scoreSource": _SCORE_SOURCES.get(hit[1], "") if hit else "",
            "scoreEstimated": bool(hit) and model_rank.is_estimate(hit[1]),
            "tokens": token_meter.short(used) if used else "",
            "tokenTotal": used,
        }

    def _rebuild(self):
        shown = _CATEGORY_FACULTIES[self._category]
        ranked = []
        for order, faculty in enumerate(settings_store.FACULTIES):
            if shown is not None and faculty not in shown:
                continue
            kind = model_kinds.faculty_kind(faculty) or "text"
            for entry in self._data.get(faculty, []):
                key = _key(faculty, entry["id"])
                row = self._row_for(
                    faculty, entry, "checking" if key in self._checking else None)
                ranked.append((_rank_key(entry, kind, len(ranked)), row))
        rows = [row for _k, row in sorted(ranked, key=lambda pair: pair[0])]
        self._model.sync(rows)
        _announce_models_changed()
        self._selected &= {r["key"] for r in rows}
        self.countsChanged.emit()
        self.selectionChanged.emit()
        self.tokensChanged.emit()

    # -- token calculator ---------------------------------------------------
    @Property("QVariantMap", notify=tokensChanged)
    def tokenUsage(self):
        """What the token calculator shows: everything Friday has pulled from
        its models (the headline), plus today's, the open tab's share, the
        in/out split and the biggest users. Numbers come as text -- totals
        can outgrow a 32-bit int."""
        everything = token_meter.usage_for()
        tab_keys = {_token_key(self._entry(r["key"])[1] or {}) for r in self._model.rows()}
        tab = token_meter.usage_for(tab_keys)
        names, entries_by_host = {}, {}
        for faculty in settings_store.FACULTIES:
            for entry in self._data.get(faculty, []):
                names.setdefault(_token_key(entry), entry.get("name") or "")
                entries_by_host.setdefault(token_meter.host_of(entry), entry.get("name") or "")
        providers = []
        grand = everything["total"] or 1
        for host, h in token_meter.by_host():
            providers.append({
                "name": _provider_name(host, entries_by_host), "host": host,
                "tokens": token_meter.short(h["total"]), "exact": f"{h['total']:,}",
                "share": h["total"] / grand, "calls": h["calls"], "models": h["models"]})
        top = []
        for key, total in token_meter.top_models(6):
            host, _sep, model = key.partition("|")
            top.append({"name": names.get(key) or host, "model": model,
                        "tokens": token_meter.short(total),
                        "connected": key in names})
        return {
            "total": token_meter.short(everything["total"]),
            "exact": f"{everything['total']:,}",
            "input": f"{everything['in']:,}",
            "output": f"{everything['out']:,}",
            "today": token_meter.short(everything["today"]),
            "calls": f"{everything['calls']:,}",
            "estimated": token_meter.short(everything["estimated"]),
            "hasEstimated": everything["estimated"] > 0,
            "tab": token_meter.short(tab["total"]),
            "since": time.strftime("%d %b %Y", time.localtime(everything["since"]))
                     if everything["since"] else "",
            "top": top,
            "providers": providers,
            "providerCount": len(providers),
            "empty": everything["total"] == 0,
        }

    @Slot()
    def _refresh_tokens(self):
        if self._closing:
            return
        for row in list(self._model.rows()):
            _faculty, entry = self._entry(row["key"])
            if entry is None:
                continue
            used = token_meter.model_total(_token_key(entry))
            if used != row.get("tokenTotal"):
                self._model.update_row(row["key"], tokenTotal=used,
                                       tokens=token_meter.short(used) if used else "")
        self.tokensChanged.emit()

    @Slot()
    def resetTokens(self):
        token_meter.reset()
        token_meter.flush()
        self._refresh_tokens()

    # -- selection ------------------------------------------------------
    @Slot(str, bool)
    def setSelected(self, key, on):
        if on:
            self._selected.add(key)
        else:
            self._selected.discard(key)
        self._model.update_row(key, selected=bool(on))
        self.selectionChanged.emit()

    @Slot(bool)
    def selectAll(self, on):
        for row in self._model.rows():
            self.setSelected(row["key"], on)

    # -- removal ----------------------------------------------------------
    @Slot(str)
    def removeOne(self, key):
        faculty, entry_id = _split(key)
        settings_store.remove_model(self._data, faculty, entry_id)
        self._selected.discard(key)
        self._rebuild()

    @Slot()
    def removeSelected(self):
        for key in list(self._selected):
            faculty, entry_id = _split(key)
            settings_store.remove_model(self._data, faculty, entry_id)
        self._selected.clear()
        self._rebuild()

    @Slot()
    def removeDisconnected(self):
        settings_store.remove_disconnected_models(
            self._data, _CATEGORY_FACULTIES[self._category])
        self._rebuild()

    @Slot(str, result=str)
    def nameOf(self, key):
        _faculty, entry = self._entry(key)
        return (entry or {}).get("name", "")

    # -- connectivity checks ----------------------------------------------
    @Slot(str)
    def check(self, key):
        if self._closing or key in self._checking:
            return
        _faculty, entry = self._entry(key)
        if entry is None:
            return
        self._checking.add(key)
        self._model.update_row(key, status="checking", detail="")
        snapshot = dict(entry)

        def worker():
            try:
                with _CHECK_SLOTS:
                    if self._closing:
                        return
                    ok, detail = settings_checks.run_check(snapshot)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, str(exc) or "The check failed unexpectedly."
            if not self._closing:
                self._checkDone.emit(key, _ok_code(ok), str(detail or ""))

        threading.Thread(target=worker, name="FridaySettingsCheck",
                         daemon=True).start()

    @Property(bool, notify=checkingAllChanged)
    def checkingAll(self):
        return self._checking_all

    @Slot()
    def checkAll(self):
        """Token-free where possible (settings_checks.check_many): one free
        catalog lookup per provider key instead of a generation per model,
        capped pings only for models the catalog doesn't cover, paced per
        provider. Temporary failures keep the old status. A second click
        while a run is in progress is ignored."""
        if self._checking_all or self._closing:
            return
        # rows already being checked (e.g. a model that was just added) keep
        # their own run instead of being checked twice
        items = [(faculty, entry) for faculty, entry in self._checkable()
                 if _key(faculty, entry["id"]) not in self._checking]
        if not items:
            return
        self._checking_all = True
        self.checkingAllChanged.emit()
        self._all_keys = set()
        for faculty, entry in items:
            key = _key(faculty, entry["id"])
            self._checking.add(key)
            self._all_keys.add(key)
            self._model.update_row(key, status="checking", detail="")
        snapshot = [(faculty, dict(entry)) for faculty, entry in items]

        def on_result(faculty, entry_id, ok, detail):
            if not self._closing:
                self._checkDone.emit(_key(faculty, entry_id), _ok_code(ok),
                                     str(detail or ""))

        def worker():
            try:
                settings_checks.check_many(snapshot, on_result,
                                           should_stop=lambda: self._closing)
            except Exception:  # noqa: BLE001 -- check_many never raises; belt and braces
                pass
            finally:
                if not self._closing:
                    self._checkAllDone.emit()

        threading.Thread(target=worker, name="FridaySettingsCheckAll",
                         daemon=True).start()

    def _checkable(self, keys=None):
        """[(faculty, entry)] that a check can actually reach (a key, a URL
        or a local engine), optionally only those `keys`."""
        out = []
        for faculty, entries in self._data.items():
            for entry in entries:
                if keys is not None and _key(faculty, entry["id"]) not in keys:
                    continue
                if (entry.get("api_key") or entry.get("base_url")
                        or entry.get("check_kind", "").startswith("local")):
                    out.append((faculty, entry))
        return out

    def _settle(self, keys):
        """Rows a run skipped (e.g. stopped early) stop spinning and show
        their stored status. Only `keys` -- never another run's rows."""
        for key in list(keys):
            if key not in self._checking:
                continue
            _faculty, entry = self._entry(key)
            self._checking.discard(key)
            self._model.update_row(key, status=(entry or {}).get("status") or "unknown")

    @Slot()
    def _finish_check_all(self):
        self._checking_all = False
        self.checkingAllChanged.emit()
        if self._closing:
            return
        self._settle(self._all_keys)
        self._all_keys = set()
        self.countsChanged.emit()

    # -- automatic checks: just-added / just-edited models ------------------
    @Property(int, notify=autoCheckChanged)
    def autoChecking(self):
        """How many just-added (or just-edited) models are being checked."""
        return len(self._auto_keys)

    @Property(str, notify=autoCheckChanged)
    def autoSummary(self):
        """The last automatic check's outcome, e.g. "New models: 3 connected,
        1 not connected" ('' while one runs or before the first)."""
        return self._auto_summary

    def _check_new(self, keys):
        """Check only `keys` (models that were just added, or whose key/URL/
        model just changed) -- with the same mostly token-free engine as
        "Check all" (settings_checks.check_many: one catalog lookup per
        provider key, a capped ping only when the catalog can't tell). Any
        tokens it does spend land in the token calculator like every call.
        Every other row keeps its status; nothing else is re-checked.
        Returns how many rows it started checking."""
        if self._closing:
            return 0
        keys = {k for k in keys if k not in self._checking}
        items = self._checkable(keys)
        if not items:
            return 0
        batch = []
        for faculty, entry in items:
            key = _key(faculty, entry["id"])
            batch.append(key)
            self._checking.add(key)
            self._auto_keys.add(key)
            self._model.update_row(key, status="checking", detail="")
        self._auto_summary = ""
        self.autoCheckChanged.emit()
        snapshot = [(faculty, dict(entry)) for faculty, entry in items]

        def on_result(faculty, entry_id, ok, detail):
            if not self._closing:
                self._checkDone.emit(_key(faculty, entry_id), _ok_code(ok),
                                     str(detail or ""))

        def worker():
            try:
                settings_checks.check_many(snapshot, on_result,
                                           should_stop=lambda: self._closing)
            except Exception:  # noqa: BLE001 -- check_many never raises
                pass
            finally:
                if not self._closing:
                    self._autoDone.emit(batch)

        threading.Thread(target=worker, name="FridaySettingsCheckNew",
                         daemon=True).start()
        return len(batch)

    @Slot("QVariantList")
    def _finish_auto_check(self, batch):
        if self._closing:
            return
        self._settle(batch)
        self._auto_keys.difference_update(batch)
        if not self._auto_keys:
            results = [self._auto_results.pop(k) for k in list(self._auto_results)]
            self._auto_summary = _auto_summary_text(results)
        self.autoCheckChanged.emit()
        self.countsChanged.emit()

    @Slot(str, int, str)
    def _finish_check(self, key, ok, detail):
        if self._closing:
            return
        self._checking.discard(key)
        if key in self._auto_keys and self._entry(key)[1] is not None:
            self._auto_results[key] = ("kept" if ok < 0
                                       else "connected" if ok else "error")
        faculty, entry_id = _split(key)
        if ok < 0:
            # TEMPORARY problem (rate limit, provider outage, timeout): we
            # learned nothing new, so the row keeps its previous status
            # instead of a working model flipping to "Not connected" (and
            # becoming a target for "Remove not connected").
            _faculty, entry = self._entry(key)
            previous = (entry or {}).get("status")
            if previous not in ("connected", "error"):
                previous = "unknown"
            if entry is not None:
                entry["detail"] = detail
                entry["last_attempt"] = time.time()
                settings_store.save(self._data)
            self._model.update_row(key, status=previous, detail=detail)
        else:
            settings_store.update_check_result(self._data, faculty, entry_id,
                                               bool(ok), detail, time.time())
            self._model.update_row(key, status="connected" if ok else "error",
                                   detail=detail)
        self.countsChanged.emit()
        _announce_models_changed()

    # -- add / edit dialog ------------------------------------------------
    @Slot(str, result="QVariantMap")
    def entryForEdit(self, key):
        faculty, entry = self._entry(key)
        if entry is None:
            return {}
        out = {"faculty": faculty, "name": entry.get("name", ""),
               "model": entry.get("model", ""),
               "base_url": entry.get("base_url", ""),
               "api_key": entry.get("api_key", ""),
               "api_style": entry.get("api_style", ""), "note": "",
               "model_hint": ""}
        if out["base_url"] or out["api_key"]:
            hint = (pa.preset_for_base_url(out["base_url"])
                    or pa.detect_provider(out["api_key"]))
            if hint:
                out["api_style"] = hint["api_style"]
                out["note"] = f"Recognized: {hint['name']}"
        out["model_hint"] = _model_hint_text(pa.preset_for_base_url(out["base_url"]))
        return out

    @Slot(str, result="QVariantMap")
    def pickPreset(self, name):
        hint = pa.preset_by_name(name)
        if not hint:
            return {}
        if hint["slug"] == "custom":
            return {"api_style": hint["api_style"], "base_url": None,
                    "note": "Fully custom -- fill the base URL below yourself.",
                    "model_hint": ""}
        note = f"Using {hint['name']}."
        if hint.get("no_key_ok"):
            note += " Local -- a key usually isn't needed."
        return {"api_style": hint["api_style"], "base_url": hint["base_url"],
                "note": note, "model_hint": _model_hint_text(hint)}

    @Slot(str, str, result="QVariantMap")
    def keyChanged(self, api_key, current_base):
        self.invalidateBulk()
        hint = pa.detect_provider(api_key)
        if hint:
            current = current_base.strip()
            refill = not current or pa.preset_for_base_url(current)
            return {"api_style": hint["api_style"],
                    "base_url": hint["base_url"] if refill else None,
                    "note": (f"Detected: {hint['name']} -- its base URL is "
                             "filled in for you."),
                    "model_hint": _model_hint_text(hint)}
        if api_key.strip():
            return {"note": ("This key's shape isn't recognized -- pick the "
                             "provider above, or fill the base URL yourself."),
                    "base_url": None}
        return {"note": "", "base_url": None}

    @Slot(str, result=str)
    def modelHintFor(self, base_url):
        return _model_hint_text(pa.preset_for_base_url(base_url))

    @Slot()
    def invalidateBulk(self):
        self._bulk_models = []
        self._kinds = {}

    @Slot(str, str, str, str)
    def fetchModels(self, base_url, api_key, api_style, faculty=""):
        base_url, api_key = base_url.strip(), api_key.strip()
        self._fetch_faculty = faculty or ""
        self._fetch_serial += 1
        serial = self._fetch_serial
        self.invalidateBulk()
        snapshot = {"base_url": base_url, "api_key": api_key,
                    "api_style": api_style or ""}

        def worker():
            try:
                result = settings_checks.fetch_model_list(
                    {"base_url": base_url, "api_key": api_key,
                     "api_style": api_style or None})
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": str(exc)}
            self._fetchDone.emit({"serial": serial, "snapshot": snapshot,
                                  "result": result})

        threading.Thread(target=worker, name="FridayFetchModels",
                         daemon=True).start()

    @Slot("QVariantMap")
    def _finish_fetch(self, payload):
        if payload["serial"] != self._fetch_serial:
            return
        result = payload["result"] or {}
        out = {"ok": bool(result.get("ok")), "values": [], "note": "",
               "bulkCount": 0, "snapshot": payload["snapshot"]}
        if not out["ok"]:
            out["note"] = ("Couldn't fetch the list -- type the model manually. "
                           f"({result.get('error') or 'unknown error'})")
            self.fetchFinished.emit(out)
            return
        ids = list(result.get("ids") or [])
        tiers = result.get("tiers")
        self._kinds = dict(result.get("kinds") or {})
        self._display_to_id = {}
        self._bulk_models = []
        wanted = model_kinds.faculty_kind(self._fetch_faculty)

        def kind_of(model_id):
            return (self._kinds.get(model_id) or {}).get("kind", "text")

        def shown(model_id, tier_label=""):
            kind = kind_of(model_id)
            tag = "" if kind == "text" else f"[{model_kinds.LABELS[kind]}] "
            text = f"{tier_label} {tag}{score_tag(model_id)}{model_id}".strip()
            self._display_to_id[text] = model_id
            return text

        def score_tag(model_id):
            label = model_rank.score_label(model_id, kind_of(model_id))
            return f"\u2605{label} " if label else ""

        # The open tab's kind first (an Image tab lists image models on top),
        # then best first within each kind; unscored keep the provider's order.
        def rank(model_id, position):
            kind = kind_of(model_id)
            hit = model_rank.score_for(model_id, kind)
            return (0 if not wanted or kind == wanted else 1,
                    0 if hit else 1, -(hit[0] if hit else 0), position)

        def ordered(model_ids):
            model_ids = list(model_ids)
            return [m for _r, m in sorted(
                (rank(m, n), m) for n, m in enumerate(model_ids))]

        tier_note = ""
        if tiers:
            self._bulk_models = [m for m in dict.fromkeys(
                list(tiers.get("free") or []) + list(tiers.get("trial") or []))
                if kind_of(m) != "other"]
            pairs, counts = [], []
            for tier, label in _TIER_LABELS:
                bucket = tiers.get(tier) or []
                if bucket:
                    counts.append(f"{len(bucket)} price-unstated" if tier == "unstated"
                                  else f"{len(bucket)} {tier.upper()}")
                pairs += [(m, label) for m in bucket]
            if pairs:
                # Kind first, then the price tier (FREE above paid), then best first.
                tier_rank = {label: n for n, (_t, label) in enumerate(_TIER_LABELS)}
                pairs = [p for _r, p in sorted(
                    ((rank(m, n)[0], tier_rank.get(label, 99)) + rank(m, n)[1:], (m, label))
                    for n, (m, label) in enumerate(pairs))]
                ids = [shown(m, label) for m, label in pairs]
                tier_note = " \u00b7 ".join(counts) + " (prices from the provider's own metadata)."
        if not tier_note:
            ids = [shown(m) for m in ordered(ids)]
        out["values"] = ids
        out["note"] = self._kinds_note(len(ids)) + (" " + tier_note if tier_note else "")
        hits = [model_rank.score_for(m, kind_of(m)) for m in self._display_to_id.values()]
        measured = sum(1 for h in hits if h and not model_rank.is_estimate(h[1]))
        estimated = sum(1 for h in hits if h and model_rank.is_estimate(h[1]))
        if measured or estimated:
            out["note"] += (f" Best first: \u2605 = quality score ({measured} benchmarked "
                            "-- Artificial Analysis index for text, Design Arena Elo for "
                            f"image/audio, via OpenRouter; {estimated} estimated, shown "
                            "as \u2605~); unscored follow.")
        out["bulkCount"] = len(self._bulk_models)
        self.fetchFinished.emit(out)

    def _kinds_note(self, count):
        """'739 models: 454 text, 74 image, ... -- sorted by the provider's
        own labels (12 guessed from the name).'"""
        if not self._kinds:
            return f"{count} model(s) from the provider itself -- pick from the list or type your own."
        tally = {}
        guessed = 0
        for info in self._kinds.values():
            tally[info["kind"]] = tally.get(info["kind"], 0) + 1
            guessed += info["source"] != "provider"
        parts = [f"{tally[k]} {model_kinds.LABELS[k].lower()}"
                 for k in model_kinds.KINDS if tally.get(k)]
        note = f"{len(self._kinds)} models: " + ", ".join(parts)
        if guessed == len(self._kinds):
            return note + " -- sorted by model name (this provider doesn't label its models)."
        if guessed:
            return note + f" -- sorted by the provider's own labels ({guessed} by model name)."
        return note + " -- sorted by the provider's own labels."


    def _style_and_hint(self, base_url, api_style):
        base_hint = pa.preset_for_base_url(base_url)
        style = (api_style or (base_hint["api_style"] if base_hint else "")
                 or pa.infer_api_style(base_url))
        return style, (base_hint["name"] if base_hint else "")

    @Slot(str, str, str, str, str, str, str, result=str)
    def saveEntry(self, edit_key, faculty, name, model, api_key, base_url,
                  api_style):
        """Add (edit_key empty) or update an entry. Returns an error or ''."""
        name, base_url, api_key = name.strip(), base_url.strip(), api_key.strip()
        model = model.strip()
        model = self._display_to_id.get(model, model)
        if not name:
            return "Give this model a display name."
        style, provider_hint = self._style_and_hint(base_url, api_style)
        if edit_key:
            _faculty, entry = self._entry(edit_key)
            if entry is None:
                return "That entry no longer exists."
            before = _connection_fields(entry)
            entry.update(name=name or entry["name"], model=model,
                         api_key=api_key, base_url=base_url)
            if style:
                entry["api_style"] = style
            if provider_hint:
                entry["provider_hint"] = provider_hint
            changed = _connection_changed(before, _connection_fields(entry))
            if changed:
                # the old verdict was about the old key/URL/model
                entry["status"], entry["detail"] = "unknown", ""
            settings_store.save(self._data)
            self._rebuild()
            if changed:
                self._check_new([edit_key])
            return ""
        info = self._kinds.get(model)
        if info and info["kind"] != "other":
            target = model_kinds.faculty_for(info["kind"], faculty)
            if target and target != faculty:
                where = "the provider" if info["source"] == "provider" else "its name"
                self.notice.emit("Saved under " + model_kinds.LABELS[info["kind"]],
                                 f"{model} is a {model_kinds.LABELS[info['kind']].lower()} "
                                 f"model (going by {where}), so it was saved under "
                                 f"{target} instead of {faculty}.")
                faculty = target
        entry = settings_store.add_model(self._data, faculty, name, model,
                                         api_key, base_url)
        if style:
            entry["api_style"] = style
        if provider_hint:
            entry["provider_hint"] = provider_hint
        if style or provider_hint:
            settings_store.save(self._data)
        self._reveal(faculty)
        self._rebuild()
        self._check_new([_key(faculty, entry["id"])])     # just this one
        return ""

    @Slot(str, str, str, str, str, result="QVariantMap")
    def addFreeTrial(self, faculty, name, api_key, base_url, api_style):
        models = list(self._bulk_models)
        if not models:
            return {"ok": False, "message": "Fetch models first."}
        if not name.strip():
            return {"ok": False, "message":
                    "Give this provider a display name before adding its models."}
        base_url = base_url.strip()
        style, provider_hint = self._style_and_hint(base_url, api_style)
        groups = {}                         # faculty -> [model ids], in order
        for model_id in models:
            kind = (self._kinds.get(model_id) or {}).get("kind", "text")
            target = model_kinds.faculty_for(kind, faculty)
            if target:
                groups.setdefault(target, []).append(model_id)
        added_by = {}
        try:
            for target, group in groups.items():
                added_by[target] = settings_store.add_models(
                    self._data, target, name.strip(), group, api_key.strip(),
                    base_url, api_style=style, provider_hint=provider_hint) or []
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc) or exc.__class__.__name__}
        count = sum(len(v) for v in added_by.values())
        if count:
            # Show the bucket that got most of them.
            self._reveal(max(added_by, key=lambda f: len(added_by[f])))
        self._rebuild()
        if not count:
            return {"ok": True, "message":
                    "These free/trial models are already in the connection list."}
        started = self._check_new([_key(f, e["id"]) for f, entries in added_by.items()
                                   for e in entries])
        spread = ", ".join(f"{len(v)} to {f}" for f, v in added_by.items() if v)
        checking = (f" Checking the {started} new one(s) now -- your other models keep "
                    "their status." if started else "")
        return {"ok": True, "message":
                f"Added {count} model row(s), each under its own kind: {spread}.{checking}"}

    # -- profile ------------------------------------------------------------
    @Slot(result="QVariantMap")
    def loadProfile(self):
        data = user_profile.load()
        self._profile_seen = {str(r.get("site", "")).lower(): dict(r)
                              for r in data.get("credentials") or []}
        self._profile_loaded = {k: data.get(k) for k in _PROFILE_TEXT}
        self._profile_loaded["links"] = dict(data.get("links") or {})
        self._profile_loaded["connected_apps"] = list(data.get("connected_apps") or [])
        return data

    @Slot(result="QVariantList")
    def loadCredentials(self):
        """Just the web-password rows (the page merges these in when Friday
        saves a login, without touching the user's other unsaved edits)."""
        rows = user_profile.load().get("credentials") or []
        self._profile_seen = {str(r.get("site", "")).lower(): dict(r) for r in rows}
        return rows

    def _reload_models(self):
        """Friday added/checked/removed a model: show it (and don't let a
        later save here write the old list back)."""
        if self._closing:
            return
        try:
            self._data = settings_store.load()
        except Exception:  # noqa: BLE001
            return
        self._rebuild()

    def _on_profile_changed(self, kind, site):
        if not self._closing:
            self._profileDirty.emit(str(site or ""))

    def _merge_changed_fields(self, data):
        """A field Friday changed (update_profile) since the page loaded,
        and the user didn't touch on the page, keeps Friday's value."""
        loaded = getattr(self, "_profile_loaded", None)
        if not loaded:
            return
        try:
            current = user_profile.load()
        except Exception:  # noqa: BLE001
            return
        for key in _PROFILE_TEXT:
            if current.get(key) != loaded.get(key) and data.get(key) == (loaded.get(key) or ""):
                data[key] = current.get(key) or ""
        for key, value in (current.get("links") or {}).items():
            was = loaded["links"].get(key, "")
            if value != was and data["links"].get(key, "") == (was or ""):
                data["links"][key] = value
        if list(current.get("connected_apps") or []) != loaded["connected_apps"] \
                and data["connected_apps"] == loaded["connected_apps"]:
            data["connected_apps"] = list(current.get("connected_apps") or [])

    def _merge_new_credentials(self, rows):
        """Keep web logins saved since the page loaded (Friday's
        browser_login, maybe from another process): rows the page never saw
        are added, and rows the page didn't touch take the vault's newer
        version. Rows the user deleted on the page stay deleted."""
        try:
            current = user_profile.load().get("credentials") or []
        except Exception:  # noqa: BLE001
            return rows
        seen = self._profile_seen
        page = {str(r.get("site", "")).lower(): i for i, r in enumerate(rows)}
        out = list(rows)
        for row in current:
            key = str(row.get("site", "")).lower()
            if key not in seen and key not in page:
                out.append(dict(row))                       # new since load
            elif key in page and key in seen and dict(row) != seen[key] \
                    and dict(out[page[key]]) == seen[key]:
                out[page[key]] = dict(row)                  # updated since load, untouched here
        return out

    @Slot("QVariantMap", result=str)
    def saveProfile(self, profile):
        data = user_profile.default_profile()
        for key in ("name", "dev_names", "bio", "interests", "goals", "photo"):
            data[key] = str(profile.get(key) or "").strip()
        links = profile.get("links") or {}
        for key in data["links"]:
            data["links"][key] = str(links.get(key) or "").strip()
        apps = str(profile.get("connected_apps") or "")
        data["connected_apps"] = [a.strip() for a in apps.split(",") if a.strip()]
        for key in ("emails", "github_authors", "credentials"):
            data[key] = [dict(row) for row in (profile.get(key) or [])]
        data["credentials"] = self._merge_new_credentials(data["credentials"])
        self._merge_changed_fields(data)
        try:
            user_profile.save(data)
            self._profile_seen = {str(r.get("site", "")).lower(): dict(r)
                                  for r in data["credentials"]}
            self._profile_loaded = {k: data.get(k) for k in _PROFILE_TEXT}
            self._profile_loaded["links"] = dict(data["links"])
            self._profile_loaded["connected_apps"] = list(data["connected_apps"])
        except Exception as exc:  # noqa: BLE001
            return "Save FAILED: " + str(exc)
        _refresh_chat_badges()
        return "Saved \u2014 Friday now knows " + (data["name"] or "you") + "."

    @Slot(str, result=str)
    def maskSecret(self, secret):
        """Fixed-length mask from user_profile (never leaks the length)."""
        return user_profile.mask(secret)

    @Slot(str, result=str)
    def photoUrl(self, text):
        text = (text or "").strip()
        if text.lower().startswith(("http://", "https://", "file:")):
            return text
        if text and os.path.isfile(os.path.expanduser(text)):
            return QUrl.fromLocalFile(os.path.expanduser(text)).toString()
        return ""

    @Slot(str, result=str)
    def localPath(self, url):
        return QUrl(url).toLocalFile() or url

    # -- lifecycle --------------------------------------------------------
    @Slot()
    # -- Permissions page ----------------------------------------------------
    def _on_permissions_changed(self, _changed):
        if not self._closing:
            self._permissionsDirty.emit()

    @Property("QVariantList", constant=True)
    def permissionGroups(self):
        """The fixed layout: [{id, title, permissions: [{id, title,
        description, offNote, icon, sensitive, requires, requiresTitle,
        actions, ...}]}]. Live on/off state is permissionStates -- kept
        apart so the page's rows stay put (and animate) when a switch
        flips instead of being rebuilt."""
        return permissions.describe()

    @Property("QVariantMap", notify=permissionsChanged)
    def permissionStates(self):
        """{id: {"on": the user's switch, "blocked": its parent is off}}"""
        out = {}
        for group in permissions.describe():
            for row in group["permissions"]:
                out[row["id"]] = {"on": row["on"], "blocked": row["blocked"]}
        return out

    @Property("QVariantMap", notify=usageChanged)
    def permissionUsage(self):
        """{id: {count, last (ms since epoch), tool}} -- what Friday used."""
        return {k: {"count": int(v.get("count", 0)), "last": float(v.get("last", 0)) * 1000.0,
                    "tool": str(v.get("tool", ""))}
                for k, v in permissions.usage().items()}

    @Slot()
    def clearPermissionUsage(self):
        permissions.clear_usage()

    @Property(int, notify=permissionsChanged)
    def permissionsAllowed(self):
        return sum(1 for p in permissions.PERMISSIONS if permissions.is_allowed(p["id"]))

    @Property(int, constant=True)
    def permissionsTotal(self):
        return len(permissions.PERMISSIONS)

    @Property(str, constant=True)
    def permissionsFile(self):
        return permissions.path()

    @Slot(str, bool)
    def setPermission(self, permission_id, on):
        try:
            permissions.set_allowed(permission_id, bool(on))
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Permissions", f"Couldn't save that change: {exc}")
            self.permissionsChanged.emit()     # put the switch back

    @Slot(bool)
    def setAllPermissions(self, on):
        try:
            permissions.set_many({p["id"]: bool(on) for p in permissions.PERMISSIONS})
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Permissions", f"Couldn't save that change: {exc}")
            self.permissionsChanged.emit()

    @Slot()
    def resetPermissions(self):
        try:
            permissions.reset()
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Permissions", f"Couldn't save that change: {exc}")
            self.permissionsChanged.emit()

    # -- Skills page (Agent Skills Installer & Manager) --------------------
    @Property(QObject, constant=True)
    def skills(self):
        return self._skills_model

    @Property("QVariantList", constant=True)
    def skillCategories(self):
        return [{"id": cid, "label": lbl} for cid, lbl in _SKILL_FILTER_TABS]

    @Property("QVariantList", constant=True)
    def skillInstallCategories(self):
        return [lbl for lbl, _cid in _SKILL_INSTALL_CATEGORY_OPTIONS]

    @Property("QVariantList", constant=True)
    def skillCategoryChoices(self):
        return [lbl for lbl, cid in _SKILL_INSTALL_CATEGORY_OPTIONS if cid != "auto"]

    @Property(str, notify=skillsChanged)
    def skillFilter(self):
        return self._skill_filter

    @Property(str, notify=skillsChanged)
    def skillSearch(self):
        return self._skill_search

    @Property(int, notify=skillsChanged)
    def skillsInstalledCount(self):
        return len(self._skills_installed_all)

    @Property(int, notify=skillsChanged)
    def skillsEnabledCount(self):
        return sum(1 for r in self._skills_installed_all if r.get("enabled"))

    @Property(int, notify=skillsChanged)
    def skillsBuiltinCount(self):
        return len(self._skills_builtin_all)

    @Property(int, notify=skillsChanged)
    def skillsVisibleCount(self):
        return self._skills_model.rowCount()

    @Property(str, constant=True)
    def skillsStorePath(self):
        return skill_manager.installed_skills_dir()

    @Property(bool, notify=skillOpChanged)
    def installingSkill(self):
        return self._installing_skill

    @Property(bool, notify=skillOpChanged)
    def skillBusy(self):
        return self._installing_skill or bool(self._updating_skills)

    @Property(str, notify=skillOpChanged)
    def skillStatus(self):
        return self._skill_status

    @Property(bool, notify=skillOpChanged)
    def skillStatusIsError(self):
        return self._skill_status_error

    @Property(str, notify=skillOpChanged)
    def skillPhase(self):
        return self._skill_phase

    @Property(int, notify=skillOpChanged)
    def skillStepIndex(self):
        p = self._skill_phase
        if p == "connecting":
            return 0
        if p == "downloading":
            return 1
        if p in ("scanning", "extracting"):
            return 2
        if p == "saving":
            return 3
        if p == "done":
            return 4
        return -1

    @Property(float, notify=skillOpChanged)
    def skillProgress(self):
        return float(self._skill_progress)

    @Property(str, notify=skillOpChanged)
    def skillProgressDetail(self):
        return self._skill_detail

    @Property(str, notify=skillOpChanged)
    def skillElapsedText(self):
        if not self._skill_op_started:
            return ""
        secs = max(0.0, time.monotonic() - self._skill_op_started)
        return f"{secs:.1f}s"

    def _reload_skills(self):
        if self._closing:
            return
        try:
            self._skills_installed_all = skill_manager.list_installed_skills()
        except Exception:  # noqa: BLE001
            self._skills_installed_all = []
        if not self._skills_builtin_all:
            try:
                self._skills_builtin_all = skill_manager.list_builtin_skills_summary()
            except Exception:  # noqa: BLE001
                self._skills_builtin_all = []
        self._sync_skills_model()
        self.skillsChanged.emit()

    def _sync_skills_model(self):
        flt = self._skill_filter
        q = self._skill_search.strip().lower()
        combined = []
        if flt != "builtin":
            combined.extend(self._skills_installed_all)
        if flt in ("all", "builtin", "frontend", "ui-design"):
            combined.extend(self._skills_builtin_all)

        visible = []
        for item in combined:
            if flt == "installed" and item.get("builtin"):
                continue
            if flt == "builtin" and not item.get("builtin"):
                continue
            if flt in ("frontend", "ui-design", "backend", "database", "fullstack"):
                if item.get("category") != flt:
                    continue
            if q:
                hay = " ".join((
                    str(item.get("name") or ""),
                    str(item.get("description") or ""),
                    str(item.get("categoryLabel") or ""),
                    str(item.get("sourceDisplay") or ""),
                    str(item.get("badgesText") or ""),
                )).lower()
                if q not in hay:
                    continue
            sid = str(item.get("id") or "")
            visible.append({
                "skillId": sid,
                "name": str(item.get("name") or sid),
                "description": str(item.get("description") or ""),
                "category": str(item.get("category") or "frontend"),
                "categoryLabel": str(item.get("categoryLabel") or "Frontend"),
                "skillEnabled": bool(item.get("enabled", True)),
                "builtin": bool(item.get("builtin", False)),
                "updatable": bool(item.get("updatable", False)),
                "updating": sid in self._updating_skills,
                "sourceType": str(item.get("sourceType") or "local"),
                "source": str(item.get("source") or ""),
                "sourceDisplay": str(item.get("sourceDisplay") or ""),
                "skillPath": str(item.get("path") or ""),
                "filesCount": int(item.get("filesCount") or 1),
                "badgesText": str(item.get("badgesText") or ""),
            })
        self._skills_model.sync(visible)

    @Slot(str)
    def setSkillFilter(self, filter_id):
        cid = str(filter_id or "all").strip().lower()
        valid = {k for k, _ in _SKILL_FILTER_TABS}
        if cid not in valid:
            cid = "all"
        if cid == self._skill_filter:
            return
        self._skill_filter = cid
        self._sync_skills_model()
        self.skillsChanged.emit()

    @Slot(str)
    def setSkillSearch(self, query):
        q = str(query or "")
        if q == self._skill_search:
            return
        self._skill_search = q
        self._sync_skills_model()
        self.skillsChanged.emit()

    def _begin_skill_op_ui(self, initial_msg: str):
        self._skill_cancel_event = threading.Event()
        self._skill_op_started = time.monotonic()
        self._skill_phase = "connecting"
        self._skill_progress = -1.0
        self._skill_detail = "Starting"
        self._skill_status = initial_msg
        self._skill_status_error = False
        if not self._skill_elapsed_timer.isActive():
            self._skill_elapsed_timer.start()
        self.skillOpChanged.emit()

    def _on_skill_progress(self, ev):
        if self._closing or not self.skillBusy:
            return
        phase = str(ev.get("phase") or "")
        if phase:
            self._skill_phase = phase
        msg = str(ev.get("message") or "")
        if msg:
            self._skill_status = msg
        if "progress" in ev and ev["progress"] is not None:
            self._skill_progress = float(ev["progress"])
        detail = str(ev.get("detail") or "")
        if detail or phase in ("saving", "done"):
            self._skill_detail = detail
        self.skillOpChanged.emit()

    @Slot(str, str, str)
    def installSkill(self, spec, category_label="Auto-detect", skill_name=""):
        clean_spec = str(spec or "").strip()
        if not clean_spec:
            self._skill_phase = "error"
            self._skill_progress = 0.0
            self._skill_detail = ""
            self._skill_status = "Paste a GitHub URL, `npx skills add ...` command, or local folder/file first."
            self._skill_status_error = True
            self.skillOpChanged.emit()
            return
        if self._installing_skill:
            return
        cat_code = _SKILL_LABEL_TO_CAT.get(str(category_label or "").strip().lower(), "auto")
        clean_filter = str(skill_name or "").strip()
        self._installing_skill = True
        self._begin_skill_op_ui(f"Connecting to {clean_spec[:64]}\u2026")
        cancel_ev = self._skill_cancel_event

        def _worker():
            res = skill_manager.install_skill(
                clean_spec,
                category=cat_code,
                skill_filter=clean_filter,
                on_progress=lambda ev: (not self._closing) and self._skillProgress.emit(ev),
                cancel_event=cancel_ev,
            )
            if not self._closing:
                self._skillOpDone.emit({
                    "op": "install",
                    "ok": bool(res.get("ok")),
                    "cancelled": bool(res.get("cancelled")),
                    "message": str(res.get("message") or ""),
                    "error": str(res.get("error") or ""),
                })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def updateSkill(self, skill_id):
        sid = str(skill_id or "").strip()
        if not sid or sid in self._updating_skills:
            return
        self._updating_skills.add(sid)
        self._sync_skills_model()
        self._begin_skill_op_ui(f"Updating '{sid}'\u2026")
        cancel_ev = self._skill_cancel_event

        def _worker():
            res = skill_manager.update_skill(
                sid,
                on_progress=lambda ev: (not self._closing) and self._skillProgress.emit(ev),
                cancel_event=cancel_ev,
            )
            if not self._closing:
                self._skillOpDone.emit({
                    "op": "update",
                    "skill_id": sid,
                    "ok": bool(res.get("ok")),
                    "cancelled": bool(res.get("cancelled")),
                    "message": str(res.get("message") or ""),
                    "error": str(res.get("error") or ""),
                })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot()
    def updateAllSkills(self):
        if self._installing_skill:
            return
        self._installing_skill = True
        self._begin_skill_op_ui("Checking & updating installed skills\u2026")
        cancel_ev = self._skill_cancel_event

        def _worker():
            res = skill_manager.update_all_skills(
                on_progress=lambda ev: (not self._closing) and self._skillProgress.emit(ev),
                cancel_event=cancel_ev,
            )
            if not self._closing:
                self._skillOpDone.emit({
                    "op": "update_all",
                    "ok": bool(res.get("ok")),
                    "cancelled": bool(res.get("cancelled")),
                    "message": str(res.get("message") or ""),
                    "error": str(res.get("error") or ""),
                })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot()
    def cancelSkillInstall(self):
        if not self.skillBusy:
            return
        self._skill_cancel_event.set()
        self._skill_status = "Cancelling\u2026"
        self._skill_detail = "Stopping active transfer"
        self.skillOpChanged.emit()

    @Slot()
    def clearSkillStatus(self):
        if self.skillBusy:
            return
        self._skill_status = ""
        self._skill_status_error = False
        self._skill_phase = ""
        self._skill_progress = -1.0
        self._skill_detail = ""
        self._skill_op_started = 0.0
        self.skillOpChanged.emit()

    def _finish_skill_op(self, payload):
        if self._closing:
            return
        op = str(payload.get("op") or "")
        if op in ("install", "update_all"):
            self._installing_skill = False
        elif op == "update":
            self._updating_skills.discard(str(payload.get("skill_id") or ""))
        if not self.skillBusy:
            self._skill_elapsed_timer.stop()
        ok = bool(payload.get("ok"))
        cancelled = bool(payload.get("cancelled"))
        elapsed_s = max(0.0, time.monotonic() - self._skill_op_started) if self._skill_op_started else 0.0
        if ok:
            self._skill_phase = "done"
            self._skill_progress = 1.0
            self._skill_detail = f"Done in {elapsed_s:.1f}s" if elapsed_s > 0 else "Done"
            self._skill_status = str(payload.get("message") or "Skill ready.")
            self._skill_status_error = False
        elif cancelled:
            self._skill_phase = "cancelled"
            self._skill_progress = 0.0
            self._skill_detail = ""
            self._skill_status = "Installation cancelled."
            self._skill_status_error = False
        else:
            self._skill_phase = "error"
            self._skill_progress = 0.0
            self._skill_detail = ""
            self._skill_status = str(payload.get("error") or "Operation failed.")
            self._skill_status_error = True
        self._skill_op_started = 0.0
        self._reload_skills()
        self.skillOpChanged.emit()

    @Slot(str, bool)
    def setSkillEnabled(self, skill_id, enabled):
        try:
            skill_manager.set_skill_enabled(str(skill_id or ""), bool(enabled))
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Skills", f"Couldn't toggle skill: {exc}")
            self._reload_skills()

    @Slot(str, str)
    def setSkillCategory(self, skill_id, category_label):
        cat_code = _SKILL_LABEL_TO_CAT.get(str(category_label or "").strip().lower(), "")
        if not cat_code or cat_code == "auto":
            return
        try:
            skill_manager.set_skill_category(str(skill_id or ""), cat_code)
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Skills", f"Couldn't change skill category: {exc}")
            self._reload_skills()

    @Slot(str)
    def removeSkill(self, skill_id):
        sid = str(skill_id or "").strip()
        if not sid:
            return
        try:
            ok = skill_manager.uninstall_skill(sid)
            if ok:
                self._skill_status = f"Removed skill '{sid}'."
                self._skill_status_error = False
                self.skillOpChanged.emit()
        except Exception as exc:  # noqa: BLE001
            self.notice.emit("Skills", f"Couldn't remove skill: {exc}")
            self._reload_skills()

    @Slot(str)
    def openSkillFolder(self, path):
        target = str(path or "").strip()
        if not target or not os.path.exists(target):
            target = skill_manager.installed_skills_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def shutdown(self):
        self._closing = True
        self._skill_cancel_event.set()
        try:
            self._skill_elapsed_timer.stop()
        except RuntimeError:
            pass
        permissions.remove_listener(self._on_permissions_changed)
        user_profile.remove_listener(self._on_profile_changed)
        settings_store.remove_listener(self._modelsDirty.emit)
        permissions.remove_usage_listener(self._usageDirty.emit)
        token_meter.remove_listener(self._tokensDirty.emit)
        skill_manager.remove_listener(self._skillsDirty.emit)
        token_meter.flush()
