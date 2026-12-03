"""Friday's IDE in Qt Quick (QML).

    friday_ide/
        core.py         themes, lexers, file types, WorkspaceFS, task detection (no Qt)
        app.py          IDEApp -- the controller one IDE window talks to
        editor_ops.py   buffers, tabs, editing, Friday's typewriter writes
        explorer.py     file tree + workspace file actions
        highlighter.py  QSyntaxHighlighter over core's lexers
        models.py       list models for QML
        menus.py        every menu action as data
        qml/            the window

The top-level `ide` module (ide/ide.py) re-exports the public names, so
`import ide; ide.IDEApp(...)` keeps working for Friday's tools and panels.
Importing this package (or `core`) does not import Qt.
"""
