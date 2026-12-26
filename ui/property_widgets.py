"""Shared styling and formatting for properties dialogs."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QSizePolicy


VALUE_STYLE = (
    "QLabel { background-color: #f1f6fb; color: #334155; "
    "border: 1px solid #d6e2ec; border-radius: 6px; padding: 6px 9px; }"
)


def add_property_row(form, parent, label, value, *, tooltip=None):
    """Add a selectable value using the application's blue panel style."""
    widget = QLabel(str(value), parent)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    widget.setStyleSheet(VALUE_STYLE)
    if tooltip:
        widget.setToolTip(str(tooltip))
    form.addRow(label, widget)
    return widget


def format_chunk_settings(settings):
    """Show one configuration compactly and retain counts when configurations differ."""
    if not settings:
        return "Not recorded"
    if len(settings) == 1:
        return next(iter(settings))
    return "\n".join(f"• {setting} ({count} chunks)" for setting, count in sorted(settings.items()))
