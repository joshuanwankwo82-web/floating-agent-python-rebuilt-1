"""Small Qt list models the QML IDE binds to (GUI thread only).

`RowsModel` is a generic QAbstractListModel over a list of dicts: each key
in `roles` becomes a QML role (`model.name`, `model.path`, ...). Used for
editor tabs, the Explorer tree (flattened), Problems, search hits, tasks,
chat messages (incl. progress messages) and build status.
"""
from PySide6.QtCore import (QAbstractListModel, QByteArray, QModelIndex, Qt,
                            Property, Signal, Slot)


class RowsModel(QAbstractListModel):
    countChanged = Signal()

    def __init__(self, roles, parent=None):
        super().__init__(parent)
        self._keys = list(roles)
        self._role_of = {k: Qt.UserRole + 1 + i for i, k in enumerate(self._keys)}
        self._rows = []

    # -- Qt model API --------------------------------------------------------
    def roleNames(self):
        return {r: QByteArray(k.encode()) for k, r in self._role_of.items()}

    # (QML can still read during teardown, after the Python side is gone --
    # hence the getattr guards.)
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(getattr(self, "_rows", ()))

    def data(self, index, role=Qt.DisplayRole):
        rows = getattr(self, "_rows", ())
        if not index.isValid() or not 0 <= index.row() < len(rows):
            return None
        row = rows[index.row()]
        if role == Qt.DisplayRole:
            return row.get(self._keys[0])
        for k, r in self._role_of.items():
            if r == role:
                return row.get(k)
        return None

    def _count(self):
        return len(getattr(self, "_rows", ()))

    count = Property(int, _count, notify=countChanged)

    # -- Python API ----------------------------------------------------------
    @property
    def rows(self):
        return self._rows

    def set_rows(self, rows):
        self.beginResetModel()
        self._rows = [dict(r) for r in rows]
        self.endResetModel()
        self.countChanged.emit()

    def append(self, row):
        n = len(self._rows)
        self.beginInsertRows(QModelIndex(), n, n)
        self._rows.append(dict(row))
        self.endInsertRows()
        self.countChanged.emit()
        return n

    def insert(self, i, row):
        i = max(0, min(i, len(self._rows)))
        self.beginInsertRows(QModelIndex(), i, i)
        self._rows.insert(i, dict(row))
        self.endInsertRows()
        self.countChanged.emit()

    def remove(self, i, n=1):
        if not 0 <= i < len(self._rows) or n < 1:
            return
        n = min(n, len(self._rows) - i)
        self.beginRemoveRows(QModelIndex(), i, i + n - 1)
        del self._rows[i:i + n]
        self.endRemoveRows()
        self.countChanged.emit()

    def update(self, i, **values):
        if not 0 <= i < len(self._rows):
            return
        row = self._rows[i]
        changed = [k for k, v in values.items() if row.get(k) != v]
        if not changed:
            return
        row.update(values)
        idx = self.index(i, 0)
        self.dataChanged.emit(idx, idx, [self._role_of[k] for k in changed if k in self._role_of])

    def find(self, key, value):
        for i, row in enumerate(self._rows):
            if row.get(key) == value:
                return i
        return -1

    def clear(self):
        if self._rows:
            self.set_rows([])

    @Slot(int, result="QVariant")
    def get(self, i):
        return dict(self._rows[i]) if 0 <= i < len(self._rows) else {}
