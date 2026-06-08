"""
config.py — App-wide constants and configuration
"""

APP_NAME    = "TradeBook"
APP_VERSION = "1.0.0"

# Window size
WINDOW_WIDTH  = 1100
WINDOW_HEIGHT = 680

# Color theme (used in all UI files)
COLORS = {
    "bg_primary"   : "#020617",   # Ultra Deep Navy (almost black)
    "bg_secondary" : "#0F172A",   # Deep Navy
    "bg_card"      : "#1E293B",   # Slate Blue
    "accent"       : "#22D3EE",   # Electric Cyan (very bright)
    "accent_light" : "#67E8F9",
    "success"      : "#4ADE80",   # Neon Green
    "danger"       : "#F472B6",   # Neon Pink
    "text_primary" : "#F1F5F9",   # Off-white (but not white)
    "text_secondary": "#94A3B8",  # Muted Blue-Grey
    "border"       : "#334155",   # Subtle Navy border
}

# Font settings
FONT_FAMILY = "Segoe UI"
FONTS = {
    "title"  : (FONT_FAMILY, 18, "bold"),
    "heading": (FONT_FAMILY, 13, "bold"),
    "body"   : (FONT_FAMILY, 11),
    "small"  : (FONT_FAMILY, 9),
    "mono"   : ("Consolas", 11),
}
