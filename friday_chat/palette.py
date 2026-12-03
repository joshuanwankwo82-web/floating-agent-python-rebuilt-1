"""The Chat panel's colours (no Qt import)."""

# One restrained palette (the original Quiet Chat colours); the QML window
# reads it as `chat`, merged over Friday's theme for the shared controls.
CHAT_COLORS = {
    "outside": "#101012",
    "background": "#151517",
    "sidebar": "#1B1B1E",
    "surface": "#222225",
    "input": "#1E1E21",
    "bubble": "#28282D",
    "selected": "#2A2A2F",
    "hover": "#303035",
    "border": "#35353B",
    "border_soft": "#29292E",
    "focus": "#626169",
    "text": "#E7E6E3",
    "body": "#CCCBCF",
    "secondary": "#B2B1B8",
    "muted": "#909098",
    "accent": "#C7C3BC",
    "accent_hover": "#DAD6D0",
    "accent_text": "#29282B",
    "ok": "#8FBF8A",
    "error": "#D39B9E",
    "warn": "#C4B598",
}

# The same roles for Friday's other two themes (Friday's circle -> Theme).
# "grey" is the original palette above.
CHAT_PALETTES = {
    "grey": CHAT_COLORS,
    "black": {
        "outside": "#000000",
        "background": "#050507",
        "sidebar": "#09090c",
        "surface": "#111115",
        "input": "#0d0d10",
        "bubble": "#16161b",
        "selected": "#1c1c23",
        "hover": "#18181e",
        "border": "#26262d",
        "border_soft": "#17171c",
        "focus": "#4a4a56",
        "text": "#ececf0",
        "body": "#d2d2d8",
        "secondary": "#9a9aa4",
        "muted": "#6e6e78",
        "accent": "#7aa2f7",
        "accent_hover": "#93b4f9",
        "accent_text": "#0b0d14",
        "ok": "#49d88a",
        "error": "#ff5f5f",
        "warn": "#e0b35a",
    },
    "white": {
        "outside": "#e9ecf1",
        "background": "#ffffff",
        "sidebar": "#f7f8fa",
        "surface": "#f1f3f6",
        "input": "#ffffff",
        "bubble": "#eef1f5",
        "selected": "#e2e9f5",
        "hover": "#e9ecf1",
        "border": "#d9dde3",
        "border_soft": "#e8ebef",
        "focus": "#9aa3b0",
        "text": "#1f2328",
        "body": "#2b3036",
        "secondary": "#5a626d",
        "muted": "#8b939e",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_text": "#ffffff",
        "ok": "#0f6f3c",
        "error": "#b31a1a",
        "warn": "#8a5a0c",
    },
}


def chat_colors(theme_name="grey"):
    return dict(CHAT_PALETTES.get(theme_name) or CHAT_COLORS)
