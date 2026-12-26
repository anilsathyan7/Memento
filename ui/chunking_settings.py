"""Chunking preferences for newly prepared videos."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox, QVBoxLayout

from config import SCENE_MAX_DURATION, SCENE_MIN_DURATION

MAX_CLIP_LENGTH = 60


def read_chunking_settings(settings):
    """Read the maximum clip length and overlap used for new indexes."""
    max_duration = max(SCENE_MIN_DURATION, min(MAX_CLIP_LENGTH,
                       settings.value("chunking/max_duration", SCENE_MAX_DURATION, type=int)))
    overlap = max(0, min(max_duration - 1, settings.value("chunking/overlap", 2, type=int)))
    return {"overlap": overlap, "max_duration": max_duration}


class ChunkingSettingsDialog(QDialog):
    """Edit chunking settings used when preparing new videos."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Indexing Settings")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        options = read_chunking_settings(settings)
        self.max_duration_spin = QSpinBox(self)
        self.max_duration_spin.setRange(SCENE_MIN_DURATION, MAX_CLIP_LENGTH)
        self.max_duration_spin.setSuffix(" s")
        self.max_duration_spin.setValue(options["max_duration"])
        self.max_duration_spin.setToolTip("Applies to new indexes; existing indexed videos are reused.")
        self.overlap_spin = QSpinBox(self)
        self.overlap_spin.setRange(0, options["max_duration"] - 1)
        self.overlap_spin.setSuffix(" s")
        self.overlap_spin.setValue(options["overlap"])
        self.max_duration_spin.valueChanged.connect(lambda value: self.overlap_spin.setMaximum(value - 1))
        form.addRow("Video Overlap", self.overlap_spin)
        form.addRow("Max Clip Length", self.max_duration_spin)
        note = QLabel("• Video Overlap: Shared footage when a long scene is split.\n"
                      "• Max Clip Length: Maximum duration of each clip.", self)
        note.setWordWrap(False)
        note.setStyleSheet("background-color: #f1f6fb; color: #334155; border: 1px solid #d6e2ec; "
                           "border-radius: 6px; padding: 10px;")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self):
        self.settings.setValue("chunking/max_duration", self.max_duration_spin.value())
        self.settings.setValue("chunking/overlap", self.overlap_spin.value())
        super().accept()
