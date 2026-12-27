"""Search settings shared by the dialog and background worker."""

from PySide6.QtWidgets import QDialog

from ui.ui_search_settings import Ui_SearchSettings

SEARCH_SCOPES = ("collection", "current_video")
VIDEO_RESOLUTIONS = (0, 512, 640, 768, 800, 960, 1152, 1280)
VIDEO_FRAME_RATES = (1, 2)


def read_search_settings(settings):
    """Read persisted search preferences with safe defaults."""
    scope = settings.value("search/scope", "collection", type=str)
    if scope not in SEARCH_SCOPES:
        scope = "collection"
    resolution = settings.value("search/max_video_resolution", 640, type=int)
    if resolution not in VIDEO_RESOLUTIONS:
        resolution = 640
    fps = settings.value("search/video_fps", 2, type=int)
    if fps not in VIDEO_FRAME_RATES:
        fps = 2
    limit = max(1, min(4, settings.value("search/limit", 4, type=int)))
    return {"scope": scope, "limit": limit,
            "max_video_resolution": resolution, "video_fps": fps, "thinking": settings.value("search/thinking", False, type=bool),
            "reranking": settings.value("search/fast_reranking", False, type=bool),
            "rerank_limit": max(limit, min(50, settings.value("search/rerank_limit", 10, type=int)))}


class SearchSettingsDialog(QDialog):
    """Edit the settings applied to subsequent searches."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.ui = Ui_SearchSettings()
        self.ui.setupUi(self)
        options = read_search_settings(settings)
        self.ui.searchScopeComboBox.setCurrentIndex(SEARCH_SCOPES.index(options["scope"]))
        self.ui.resultLimitSpinBox.setValue(options["limit"])
        self.ui.videoResolutionComboBox.setCurrentIndex(VIDEO_RESOLUTIONS.index(options["max_video_resolution"]))
        self.ui.videoFpsComboBox.setCurrentIndex(VIDEO_FRAME_RATES.index(options["video_fps"]))
        self.ui.thinkingCheckBox.setChecked(options["thinking"])
        self.ui.rerankingCheckBox.setChecked(options["reranking"])
        self.ui.rerankLimitSpinBox.setMinimum(options["limit"])
        self.ui.rerankLimitSpinBox.setValue(options["rerank_limit"])
        self.ui.rerankLimitSpinBox.setEnabled(options["reranking"])
        self.ui.rerankingCheckBox.toggled.connect(self.ui.rerankLimitSpinBox.setEnabled)
        self.ui.resultLimitSpinBox.valueChanged.connect(self.ui.rerankLimitSpinBox.setMinimum)
        self.ui.buttonBox.accepted.connect(self.accept)
        self.ui.buttonBox.rejected.connect(self.reject)

    def accept(self):
        self.settings.setValue("search/scope", SEARCH_SCOPES[self.ui.searchScopeComboBox.currentIndex()])
        self.settings.setValue("search/limit", self.ui.resultLimitSpinBox.value())
        self.settings.setValue("search/max_video_resolution", VIDEO_RESOLUTIONS[self.ui.videoResolutionComboBox.currentIndex()])
        self.settings.setValue("search/video_fps", VIDEO_FRAME_RATES[self.ui.videoFpsComboBox.currentIndex()])
        self.settings.setValue("search/thinking", self.ui.thinkingCheckBox.isChecked())
        self.settings.setValue("search/fast_reranking", self.ui.rerankingCheckBox.isChecked())
        self.settings.setValue("search/rerank_limit", self.ui.rerankLimitSpinBox.value())
        super().accept()
