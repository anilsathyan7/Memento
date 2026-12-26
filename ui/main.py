"""Launch the Memento window."""

import logging
import math
import sys
from collections import deque
from html import escape
from numbers import Real
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, QSignalBlocker, QSize, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QActionGroup, QColor, QIcon, QPainter, QPen, QPixmap, QTextCursor
from PySide6.QtMultimedia import QAudioOutput, QMediaMetaData, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
                               QMainWindow, QMenu, QMessageBox, QSizePolicy, QStyle, QToolButton, QTreeWidgetItem, QVBoxLayout, QWidget)

from config import CHUNKS_DIR, VIDEOS_DIR
from ui.collection_dialog import NewCollectionDialog
from ui.collection_properties import CollectionPropertiesDialog
from ui.chunking_settings import ChunkingSettingsDialog, read_chunking_settings
from ui.collections import load_collection, save_collection
from ui.embedding_cache import EmbeddingCache, EmbeddingLoadWorker
from ui.indexing import PreparationWorker
from ui.search_settings import SearchSettingsDialog, read_search_settings
from ui.searching import SearchWorker
from ui.video_properties import VideoPropertiesDialog
from ui.voice_input import TranscriptionWorker, VoiceRecorder
from ui.ui_main_window import Ui_MomentSearch

STATUS_ROLE = int(Qt.ItemDataRole.UserRole) + 1
ERROR_ROLE = int(Qt.ItemDataRole.UserRole) + 2
VIDEO_ID_ROLE = int(Qt.ItemDataRole.UserRole) + 3
COLLECTION_ROLE = int(Qt.ItemDataRole.UserRole) + 4
PROJECT_DIR = Path(__file__).resolve().parent.parent
COLLECTIONS_DIR = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)) / "MomentSearch" / "collections"
logger = logging.getLogger(__name__)


def create_send_icon():
    """Draw the send arrow in normal and disabled colors."""
    icon = QIcon()
    for mode, color in ((QIcon.Mode.Normal, "#ffffff"), (QIcon.Mode.Disabled, "#94a6b5")):
        pixmap = QPixmap(40, 40)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color))
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(QPointF(10, 16), QPointF(10, 4))
        painter.drawLine(QPointF(5, 9), QPointF(10, 4))
        painter.drawLine(QPointF(10, 4), QPointF(15, 9))
        painter.end()
        icon.addPixmap(pixmap, mode)
    return icon


def create_microphone_icon(recording=False):
    """Draw a microphone in the composer colors."""
    pixmap = QPixmap(40, 40)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#bd3e3e" if recording else "#345c79"))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawRoundedRect(7, 3, 6, 10, 3, 3)
    painter.drawArc(4, 7, 12, 9, 180 * 16, 180 * 16)
    painter.drawLine(10, 16, 10, 19)
    painter.drawLine(7, 19, 13, 19)
    painter.end()
    return QIcon(pixmap)


def create_search_mode_menu(button):
    """Attach exclusive Fast and Deep choices to the mode button."""
    menu = QMenu(button)
    group = QActionGroup(menu)
    group.setExclusive(True)
    for name in ("Fast", "Deep"):
        action = menu.addAction(name)
        action.setCheckable(True)
        action.setData(name.lower())
        group.addAction(action)
        if name == "Fast":
            action.setChecked(True)
    group.triggered.connect(lambda action: button.setToolTip(f"Search mode: {action.text()}"))
    button.setMenu(menu)
    return group


class ElidedLabel(QLabel):
    """Fit a filename to its available width while keeping the full name accessible."""

    def __init__(self, text):
        super().__init__(text)
        self.full_text = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setToolTip(text)
        self.setAccessibleName(text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, self.width()))


class MainWindow(QMainWindow):
    """Display the main window designed in Qt Designer."""

    def __init__(self):
        super().__init__()
        self.ui = Ui_MomentSearch()
        self.ui.setupUi(self)
        self.ui.sendButton.setIcon(create_send_icon())
        self.ui.sendButton.setIconSize(QSize(18, 18))
        self.ui.microphoneButton.setIcon(create_microphone_icon())
        self.ui.microphoneButton.setIconSize(QSize(20, 20))
        self.resizeDocks([self.ui.libraryDock, self.ui.queryDock], [220, 300], Qt.Orientation.Horizontal)
        self.ui.viewMenu.addAction(self.ui.libraryDock.toggleViewAction())
        self.ui.viewMenu.addAction(self.ui.queryDock.toggleViewAction())
        self.ui.preparationErrorLabel.hide()
        self.ui.retryPreparationButton.hide()
        self._video_items = {}
        self._status_labels = {}
        self._remove_buttons = {}
        self._collection_items = {}
        self._preparation_queue = deque()
        self._preparation_worker = None
        self._search_worker = None
        self._transcription_worker = None
        self.voice_recorder = VoiceRecorder(self)
        self.voice_recorder.recorded.connect(self.transcribe_recording)
        self.voice_recorder.failed.connect(self.voice_input_error)
        self._embedding_cache = EmbeddingCache()
        self._preload_worker = EmbeddingLoadWorker(self._embedding_cache, self)
        self._search_indicator_start = None
        self._search_indicator_label = ""
        self._search_indicator_phase = 0
        self._search_indicator_timer = QTimer(self)
        self._search_indicator_timer.setInterval(450)
        self._search_indicator_timer.timeout.connect(self.animate_search_indicator)
        self._attachments = {}
        self._attachment_rows = {}
        self._search_paths = {}
        self._result_links = {}
        self._pending_seek = None
        self._loaded_video_path = None
        self._close_when_prepared = False
        self.collection_path = None
        self.collection_name = None
        self.collection_model = "2b"
        self.settings = QSettings("MomentSearch", "MomentSearch")

        # Display video inside the Designer container and attach audio output.
        self.video_widget = QVideoWidget(self.ui.videoContainer)
        self.ui.verticalLayout_3.removeWidget(self.ui.playbackControls)
        self.ui.playbackControls.setParent(self.ui.videoContainer)
        self.video_size = QSize()
        self.ui.videoContainer.installEventFilter(self)
        self.ui.playbackControls.installEventFilter(self)
        self.ui.videoContainer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.ui.playbackControls.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.video_widget.videoSink().videoSizeChanged.connect(
            lambda: self.set_video_size(self.video_widget.videoSink().videoSize())
        )
        self.video_widget.videoSink().videoFrameChanged.connect(self.show_video_frame)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(self.ui.volumeSlider.value() / 100)
        self.ui.volumeSlider.valueChanged.connect(self.set_player_volume)
        self.player = QMediaPlayer(self)
        self.player.setVideoOutput(self.video_widget)
        self.player.setAudioOutput(self.audio_output)
        self.player.mediaStatusChanged.connect(self.update_media_status)
        self.player.errorOccurred.connect(self.show_player_error)
        self.player.playbackStateChanged.connect(self.update_play_button)
        self.player.positionChanged.connect(self.update_position)
        self.player.durationChanged.connect(self.update_duration)
        self.player.seekableChanged.connect(self.update_seekable)
        self.preview_pending = False
        self.preview_was_muted = False
        self.preview_audio_held = False
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.preview_timed_out)
        self.seek_timer = QTimer(self)
        self.seek_timer.setSingleShot(True)
        self.seek_timer.timeout.connect(self.seek_timed_out)
        self.ui.videoContainer.hide()
        self.ui.playbackControls.hide()
        self.ui.attachmentsPanel.hide()
        self.ui.searchScopeHint.hide()
        self.ui.volumePopup.setParent(self, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                                      | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.ui.volumePopup.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.ui.volumeSlider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ui.volumePopup.hide()
        self._volume_hide_timer = QTimer(self)
        self._volume_hide_timer.setSingleShot(True)
        self._volume_hide_timer.setInterval(200)
        self._volume_hide_timer.timeout.connect(self.update_volume_visibility)
        for widget in (self.ui.volumeControl, self.ui.volumeButton, self.ui.volumePopup, self.ui.volumeSlider):
            widget.installEventFilter(self)
        self.ui.volumeButton.clicked.connect(self.toggle_volume_mute)
        self.update_volume_icon()
        self._preload_indicator = QLabel("Preparing AI.", self.ui.conversationView.viewport())
        self._preload_indicator.setStyleSheet("color: #718096; background: transparent;")
        self._preload_indicator.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._preload_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._voice_indicator = QLabel(self.ui.questionInput)
        self._voice_indicator.setStyleSheet("color: #718096; background: white; padding: 2px;")
        self._voice_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._voice_indicator.hide()
        self.ui.questionInput.installEventFilter(self)
        self.position_preload_indicator()
        self.ui.conversationView.viewport().installEventFilter(self)
        self._preload_indicator.show()
        self._preload_indicator_phase = 1
        self._preload_indicator_timer = QTimer(self)
        self._preload_indicator_timer.setInterval(450)
        self._preload_indicator_timer.timeout.connect(self.animate_preload_indicator)
        self._preload_indicator_timer.start()

        self.attachment_menu = QMenu(self)
        for kind, title in (("image", "Image…"), ("video", "Video…"), ("audio", "Audio…")):
            action = self.attachment_menu.addAction(title)
            action.triggered.connect(lambda _checked=False, selected=kind: self.choose_attachment(selected))
        self.ui.attachButton.setMenu(self.attachment_menu)
        self.search_mode_group = create_search_mode_menu(self.ui.searchModeButton)

        self.video_path = None
        self.ui.addVideosButton.clicked.connect(self.add_videos)
        self.ui.newCollectionButton.clicked.connect(self.new_collection)
        self.ui.actionNewCollection.triggered.connect(self.new_collection)
        self.ui.actionOpenCollection.triggered.connect(self.open_collection)
        self.ui.actionSearchSettings.triggered.connect(self.open_search_settings)
        self.ui.actionChunkingSettings.triggered.connect(self.open_chunking_settings)
        self.ui.actionExit.triggered.connect(self.close)
        self.ui.videoList.currentItemChanged.connect(self.select_video)
        self.ui.videoList.itemClicked.connect(self.collection_clicked)
        self.ui.videoList.itemExpanded.connect(self.collection_expanded)
        self.ui.videoList.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.ui.videoList.customContextMenuRequested.connect(self.show_collection_menu)
        self.ui.retryPreparationButton.clicked.connect(self.retry_preparation)
        self.ui.questionInput.textChanged.connect(self.update_search_availability)
        self.ui.sendButton.clicked.connect(self.send_question)
        self.ui.microphoneButton.clicked.connect(self.toggle_voice_input)
        self.ui.conversationView.anchorClicked.connect(self.open_result)
        self.ui.playButton.clicked.connect(self.toggle_playback)
        self.ui.seekSlider.sliderMoved.connect(self.show_seek_position)
        self.ui.seekSlider.sliderReleased.connect(self.seek_video)
        self.ui.addVideosButton.setEnabled(False)
        self._preload_worker.finished.connect(self.embedding_preload_finished, Qt.ConnectionType.QueuedConnection)
        self._preload_worker.start()
        self.update_recent_collections()
        self.populate_collections()
        self.update_search_availability()

    def can_switch_collection(self):
        if self._preparation_worker is not None or self._preparation_queue or self._search_worker is not None:
            QMessageBox.information(self, "Please wait", "Wait for the current search or video preparation to finish before changing collections.")
            return False
        return True

    def embedding_preload_finished(self):
        """Continue queued work after the initial model load."""
        worker = self._preload_worker
        self._preload_worker = None
        self._preload_indicator_timer.stop()
        self._preload_indicator.hide()
        if worker.error:
            logger.warning("Could not preload the search model: %s", worker.error)
        worker.deleteLater()
        if self._close_when_prepared and not self._preparation_queue:
            self.close()
        else:
            self.start_next_preparation()

    def animate_preload_indicator(self):
        """Animate the startup message while the model loads."""
        self._preload_indicator_phase = self._preload_indicator_phase % 3 + 1
        self._preload_indicator.setText("Preparing AI" + "." * self._preload_indicator_phase)

    def position_preload_indicator(self):
        """Center a fixed-width message so the animated dots do not move the text."""
        viewport = self.ui.conversationView.viewport()
        width = self._preload_indicator.fontMetrics().horizontalAdvance("Preparing AI...") + 2
        self._preload_indicator.setGeometry(max(0, (viewport.width() - width) // 2), 0, width, viewport.height())

    def position_voice_indicator(self):
        """Keep the voice status below the editable question text."""
        self._voice_indicator.adjustSize()
        self._voice_indicator.move(8, max(0, self.ui.questionInput.height() - self._voice_indicator.height() - 2))

    def open_search_settings(self):
        """Edit settings for future searches."""
        SearchSettingsDialog(self.settings, self).exec()
        self.update_search_availability()

    def open_chunking_settings(self):
        """Edit chunking preferences for newly queued videos."""
        ChunkingSettingsDialog(self.settings, self).exec()

    def new_collection(self):
        """Create a named collection in the app's local storage."""
        if not self.can_switch_collection():
            return
        dialog = NewCollectionDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = dialog.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Could not create collection", "Enter a collection name.")
            return
        if any(existing.casefold() == name.casefold() for existing, _path in self.available_collections()):
            QMessageBox.warning(self, "Could not create collection", "A collection with this name already exists.")
            return
        try:
            COLLECTIONS_DIR.mkdir(parents=True, exist_ok=True)
            path = COLLECTIONS_DIR / f"{uuid4().hex}.json"
            save_collection(path, name, [], create=True)
        except OSError as error:
            logger.warning("Could not create collection: %s", error)
            QMessageBox.warning(self, "Could not create collection", "Check your storage permissions and available space, then try again.")
            return
        self.open_collection_file(path)

    def available_collections(self):
        """Find saved collections, including collections from the earlier file picker."""
        paths = list(COLLECTIONS_DIR.glob("*.json"))
        paths.extend(PROJECT_DIR.glob("*.json"))
        paths.extend(Path(item) for item in self.settings.value("recent_collections", [], type=list))
        collections = []
        seen = set()
        for path in paths:
            path = path.expanduser().resolve()
            if path in seen:
                continue
            seen.add(path)
            try:
                name = load_collection(path)["name"]
            except (OSError, ValueError):
                continue
            collections.append((name, path))
        return sorted(collections, key=lambda item: (item[0].casefold(), str(item[1])))

    def open_collection(self):
        """Choose an existing collection by name."""
        if not self.can_switch_collection():
            return
        collections = self.available_collections()
        if not collections:
            QMessageBox.information(self, "Open Collection", "No collections found. Create a collection to get started.")
            return
        choices = {}
        for name, path in collections:
            label = name
            number = 2
            while label in choices:
                label = f"{name} ({number})"
                number += 1
            choices[label] = path
        selected, accepted = QInputDialog.getItem(self, "Open Collection", "Choose a collection:",
                                                   list(choices), 0, False)
        if accepted and selected in choices:
            self.open_collection_file(choices[selected])

    def open_collection_file(self, path):
        """Restore the collection's video rows and check their saved data."""
        path = Path(path).expanduser().resolve()
        if path == self.collection_path:
            with QSignalBlocker(self.ui.videoList):
                self._collection_items[path].setExpanded(True)
            return True
        if not self.can_switch_collection():
            return False
        try:
            data = load_collection(path)
        except (OSError, ValueError) as error:
            logger.warning("Could not open collection: %s", error)
            QMessageBox.warning(self, "Could not open collection", "This collection is unavailable or damaged.")
            return False
        if data["embedding_model"] != "2b":
            QMessageBox.warning(self, "Unsupported collection",
                                "This collection uses an embedding model that is no longer supported. "
                                "Create a new collection and add the videos to index them with WeMM 2B. "
                                "The existing collection and index have not been changed.")
            return False
        self.ui.conversationView.clear()
        self._result_links.clear()
        self.select_video(None, None)
        with QSignalBlocker(self.ui.videoList):
            if self.collection_path in self._collection_items:
                old_root = self._collection_items[self.collection_path]
                self.set_collection_active(old_root, False)
                old_root.setExpanded(False)
                self.set_inactive_videos(old_root, list(self._video_items))
            self._video_items.clear()
            self._status_labels.clear()
            self._remove_buttons.clear()
            self.collection_path = path
            self.collection_name = data["name"]
            self.collection_model = data["embedding_model"]
            root = self.ensure_collection_item(path, data)
            root.takeChildren()
            self.set_collection_active(root, True)
            root.setExpanded(True)
            self.ui.videoList.setCurrentItem(root)
            self.add_video_rows(data["videos"])
        self.ui.addVideosButton.setEnabled(True)
        self.ui.emptyStateLabel.setText("Select a video from the library")
        self.remember_collection(path)
        self.select_video(self.ui.videoList.currentItem(), None)
        self.update_search_availability()
        return True

    def populate_collections(self):
        """Show saved collections without starting preparation for all of them."""
        for _name, path in self.available_collections():
            try:
                self.ensure_collection_item(path, load_collection(path))
            except (OSError, ValueError):
                continue

    def ensure_collection_item(self, path, data):
        path = Path(path).resolve()
        if path not in self._collection_items:
            item = QTreeWidgetItem(self.ui.videoList, [data["name"]])
            item.setData(0, COLLECTION_ROLE, str(path))
            item.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
            item.setToolTip(0, "Right-click for collection options")
            self._collection_items[path] = item
            self.set_inactive_videos(item, data["videos"])
        return self._collection_items[path]

    @staticmethod
    def set_collection_active(item, active):
        font = item.font(0)
        font.setBold(active)
        item.setFont(0, font)
        item.setToolTip(0, "Active collection; right-click for options" if active else "Right-click for collection options")

    @staticmethod
    def set_inactive_videos(root, paths):
        root.takeChildren()
        for path in paths:
            item = QTreeWidgetItem(root, [f"{Path(path).name} — Not checked"])
            item.setData(0, Qt.ItemDataRole.UserRole, path)
            item.setToolTip(0, path)

    def collection_clicked(self, item, _column):
        if item.parent() is not None:
            return
        path = Path(item.data(0, COLLECTION_ROLE))
        if path != self.collection_path:
            if not self.open_collection_file(path):
                self.restore_active_selection()
        else:
            item.setExpanded(not item.isExpanded())

    def collection_expanded(self, item):
        if item.parent() is not None:
            return
        path = Path(item.data(0, COLLECTION_ROLE))
        if path != self.collection_path and not self.open_collection_file(path):
            with QSignalBlocker(self.ui.videoList):
                item.setExpanded(False)
            self.restore_active_selection()

    def restore_active_selection(self):
        item = self._video_items.get(self.video_path) or self._collection_items.get(self.collection_path)
        with QSignalBlocker(self.ui.videoList):
            self.ui.videoList.setCurrentItem(item)

    def show_collection_menu(self, position):
        """Show actions for the collection under the pointer."""
        if self._close_when_prepared:
            return
        item = self.ui.videoList.itemAt(position)
        if item is None:
            return
        root = item.parent() or item
        path = Path(root.data(0, COLLECTION_ROLE))
        menu = QMenu(self)
        if item.parent() is not None:
            properties_action = menu.addAction("Video Properties…")
            if menu.exec(self.ui.videoList.viewport().mapToGlobal(position)) == properties_action:
                self.show_video_properties(path, item)
            return
        add_action = menu.addAction("Add Videos…")
        properties_action = menu.addAction("Properties…")
        delete_action = menu.addAction("Delete Collection…")
        selected = menu.exec(self.ui.videoList.viewport().mapToGlobal(position))
        if selected == add_action:
            if self.open_collection_file(path):
                self.add_videos()
        elif selected == properties_action:
            self.show_collection_properties(path)
        elif selected == delete_action:
            self.delete_collection(path)

    def show_collection_properties(self, path):
        """Show properties for the chosen collection without changing the active one."""
        try:
            data = load_collection(path)
        except (OSError, ValueError) as error:
            logger.warning("Could not open collection properties: %s", error)
            QMessageBox.warning(self, "Could not open properties", "This collection is unavailable or damaged.")
            return
        busy = self._preparation_worker is not None or self._search_worker is not None or bool(self._preparation_queue)
        dialog = CollectionPropertiesDialog(path, data, PROJECT_DIR / "qdrant_data",
                                            "hybrid", busy=busy, parent=self)
        dialog.exec()

    def show_video_properties(self, collection_path, item):
        """Show one video's streams and recorded settings for its collection."""
        try:
            data = load_collection(collection_path)
        except (OSError, ValueError) as error:
            logger.warning("Could not open video properties: %s", error)
            QMessageBox.warning(self, "Could not open properties", "This collection is unavailable or damaged.")
            return
        busy = self._preparation_worker is not None or self._search_worker is not None or bool(self._preparation_queue)
        dialog = VideoPropertiesDialog(item.data(0, Qt.ItemDataRole.UserRole), data, PROJECT_DIR / "qdrant_data",
                                       status=item.data(0, STATUS_ROLE), error=item.data(0, ERROR_ROLE) or "",
                                       video_id=item.data(0, VIDEO_ID_ROLE), busy=busy, parent=self)
        dialog.exec()

    def delete_collection(self, path):
        """Delete a collection's saved list, preserving videos and search data."""
        path = Path(path).expanduser().resolve()
        item = self._collection_items.get(path)
        if item is None:
            return
        active = path == self.collection_path
        if active and not self.can_switch_collection():
            return
        answer = QMessageBox.question(
            self, "Delete collection?",
            f"Delete the collection ‘{item.text(0)}’?\n\n"
            "The video files and their prepared search data will be kept.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            logger.warning("Could not delete collection: %s", error)
            QMessageBox.warning(self, "Could not delete collection", "Check your storage permissions and try again.")
            return

        if active:
            self.select_video(None, None)
        with QSignalBlocker(self.ui.videoList):
            self.ui.videoList.takeTopLevelItem(self.ui.videoList.indexOfTopLevelItem(item))
            del self._collection_items[path]
            if active:
                self._video_items.clear()
                self._status_labels.clear()
                self._remove_buttons.clear()
                self.collection_path = None
                self.collection_name = None
                self.collection_model = "2b"
                self.ui.videoList.setCurrentItem(None)
            else:
                current = self._video_items.get(self.video_path) or self._collection_items.get(self.collection_path)
                self.ui.videoList.setCurrentItem(current)
        if active:
            self.ui.addVideosButton.setEnabled(False)
            self.ui.emptyStateLabel.setText("Create or open a collection to get started")
            self.ui.conversationView.clear()
            self._result_links.clear()
        self.refresh_preparation_error()
        self.update_search_availability()
        paths = self.settings.value("recent_collections", [], type=list)
        self.settings.setValue("recent_collections", [entry for entry in paths if str(Path(entry).expanduser().resolve()) != str(path)])
        self.update_recent_collections()

    def remember_collection(self, path):
        paths = self.settings.value("recent_collections", [], type=list)
        paths = [str(path)] + [item for item in paths if item != str(path)]
        self.settings.setValue("recent_collections", paths[:10])
        self.update_recent_collections()

    def update_recent_collections(self):
        menu = self.ui.recentCollectionsMenu
        menu.clear()
        paths = self.settings.value("recent_collections", [], type=list)
        for path in paths:
            try:
                name = load_collection(path)["name"]
            except (OSError, ValueError):
                continue
            action = menu.addAction(name)
            action.triggered.connect(lambda _checked=False, selected=path: self.open_collection_file(selected))
        menu.setEnabled(bool(menu.actions()))

    def save_video_list(self, paths):
        try:
            save_collection(self.collection_path, self.collection_name, paths, embedding_model=self.collection_model)
        except OSError as error:
            logger.warning("Could not save collection: %s", error)
            QMessageBox.warning(self, "Could not save collection", "Check your storage permissions and available space, then try again.")
            return False
        return True

    def add_videos(self):
        """Add selected video files to the open collection."""
        if self.collection_path is None:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Add videos",
            str(PROJECT_DIR / VIDEOS_DIR),
            "Video files (*.mp4 *.mkv *.webm *.mov);;All files (*)",
        )
        if not paths:
            return

        paths = [str(Path(path).expanduser().resolve()) for path in paths]
        combined = list(dict.fromkeys([*self._video_items, *paths]))
        if not self.save_video_list(combined):
            return
        self.add_video_rows(paths)

    def add_video_rows(self, paths):
        """Show collection videos and check or prepare each in the background."""
        existing = set(self._video_items)
        first_added = None
        for path in paths:
            path = str(Path(path).expanduser().resolve())
            if path in existing:
                continue
            item = QTreeWidgetItem(self._collection_items[self.collection_path])
            item.setData(0, Qt.ItemDataRole.UserRole, path)
            item.setToolTip(0, path)
            row = QWidget()
            row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            row.customContextMenuRequested.connect(
                lambda position, widget=row: self.show_collection_menu(
                    self.ui.videoList.viewport().mapFromGlobal(widget.mapToGlobal(position)))
            )
            layout = QHBoxLayout(row)
            layout.setContentsMargins(6, 4, 6, 4)
            layout.setSpacing(2)
            labels = QVBoxLayout()
            labels.setSpacing(2)
            name_label = ElidedLabel(Path(path).name)
            name_label.setToolTip(path)
            status_label = QLabel()
            status_label.setTextFormat(Qt.TextFormat.PlainText)
            status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            labels.addWidget(name_label)
            labels.addWidget(status_label)
            layout.addLayout(labels, 1)
            remove_button = QToolButton()
            remove_button.setObjectName("removeButton")
            remove_button.setText("×")
            remove_button.setToolTip("Remove video from this collection")
            remove_button.setAccessibleName(f"Remove {Path(path).name}")
            remove_button.clicked.connect(lambda _checked=False, video_path=path: self.remove_video(video_path))
            layout.addWidget(remove_button)
            item.setSizeHint(0, row.sizeHint())
            self.ui.videoList.setItemWidget(item, 0, row)
            self._video_items[path] = item
            self._status_labels[path] = status_label
            self._remove_buttons[path] = remove_button
            self.queue_preparation(path)
            existing.add(path)
            if first_added is None:
                first_added = item

        if self.video_path is None:
            root = self._collection_items[self.collection_path]
            item = first_added or root.child(0)
            if item is not None:
                self.ui.videoList.setCurrentItem(item)

    def select_video(self, current, _previous):
        """Load the video selected in the library."""
        self.refresh_preparation_error()
        if current is None:
            self.cancel_preview()
            self._pending_seek = None
            self._loaded_video_path = None
            self.seek_timer.stop()
            self.video_path = None
            self.player.setSource(QUrl())
            self.release_preview_audio()
            self.ui.videoContainer.hide()
            self.ui.playbackControls.hide()
            self.ui.emptyStateLabel.setText("Select a video from the library" if self.collection_path
                                            else "Create or open a collection to get started")
            self.ui.emptyState.show()
            self.update_search_availability()
            return
        if current.parent() is None:
            return
        root = current.parent()
        if Path(root.data(0, COLLECTION_ROLE)) != self.collection_path:
            path = current.data(0, Qt.ItemDataRole.UserRole)
            if self.open_collection_file(root.data(0, COLLECTION_ROLE)) and path in self._video_items:
                self.ui.videoList.setCurrentItem(self._video_items[path])
            return
        path = current.data(0, Qt.ItemDataRole.UserRole)
        if self._pending_seek is not None and self._pending_seek[0] != path:
            self._pending_seek = None
            self.seek_timer.stop()
        if path == self.video_path:
            return
        self.cancel_preview()
        self.hold_preview_audio()
        self.video_path = path
        self._loaded_video_path = None
        self.ui.emptyStateLabel.setText("Loading…")
        self.ui.emptyState.show()
        self.ui.videoContainer.hide()
        self.ui.playbackControls.hide()
        self.ui.playButton.setEnabled(False)
        self.ui.seekSlider.setEnabled(False)
        self.ui.seekSlider.setValue(0)
        self.ui.timeLabel.setText("00:00 / 00:00")
        self.statusBar().showMessage("Loading video...")
        self.video_size = QSize()
        self.resize_video()
        self.player.setSource(QUrl.fromLocalFile(path))
        self.update_search_availability()

    def ready_video_paths(self):
        """Map ready video IDs to source paths in the active collection."""
        paths = {}
        for path, item in self._video_items.items():
            video_id = item.data(0, VIDEO_ID_ROLE)
            if item.data(0, STATUS_ROLE) == "ready" and video_id:
                paths.setdefault(video_id, path)
        return paths

    def scoped_video_paths(self, scope=None):
        """Return ready video IDs and paths for the selected search scope."""
        if scope is None:
            scope = read_search_settings(self.settings)["scope"]
        if scope == "collection":
            return self.ready_video_paths()
        item = self._video_items.get(self.video_path)
        if item is not None and item.data(0, STATUS_ROLE) == "ready":
            video_id = item.data(0, VIDEO_ID_ROLE)
            if video_id:
                return {video_id: self.video_path}
        return {}

    def update_search_availability(self):
        """Enable search only when the active collection is ready and idle."""
        options = read_search_settings(self.settings)
        ready = self.scoped_video_paths(options["scope"])
        busy = self._preload_worker is not None or self._preparation_worker is not None or bool(self._preparation_queue)
        current_scope = options["scope"] == "current_video"
        self.ui.searchScopeHint.setVisible(self.collection_path is not None and current_scope and not ready)
        status = "Recording…" if self.voice_recorder.recording else "Transcribing…" if self._transcription_worker else ""
        self._voice_indicator.setText(status)
        self._voice_indicator.setVisible(bool(status))
        self.position_voice_indicator()
        self.ui.questionInput.setViewportMargins(0, 0, 0, self._voice_indicator.height() + 2 if status else 0)
        has_query = self.ui.questionInput.toPlainText().strip() or self._attachments
        self.ui.sendButton.setEnabled(bool(
            self.collection_path is not None and ready and not busy and self._search_worker is None
            and not self.voice_recorder.recording and self._transcription_worker is None
            and not self._close_when_prepared and has_query
        ))

    def toggle_voice_input(self):
        """Start or finish recording a spoken question."""
        if self.voice_recorder.recording:
            self.voice_recorder.stop()
        else:
            self.voice_recorder.start()
        recording = self.voice_recorder.recording
        self.ui.microphoneButton.setIcon(create_microphone_icon(recording))
        label = "Stop recording" if recording else "Start voice input"
        self.ui.microphoneButton.setToolTip(label)
        self.ui.microphoneButton.setAccessibleName(label)
        self.update_search_availability()

    def transcribe_recording(self, path):
        """Convert a finished recording to editable text in the background."""
        self._transcription_worker = TranscriptionWorker(path, self)
        self.ui.microphoneButton.setEnabled(False)
        self._transcription_worker.finished.connect(self.transcription_finished, Qt.ConnectionType.QueuedConnection)
        self._transcription_worker.start()
        self.update_search_availability()

    def transcription_finished(self):
        """Append the recognized words to the current question."""
        worker = self._transcription_worker
        self._transcription_worker = None
        self.ui.microphoneButton.setEnabled(not self._close_when_prepared)
        if worker.error:
            self.voice_input_error(worker.error)
        elif worker.text.strip():
            cursor = self.ui.questionInput.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            prefix = " " if self.ui.questionInput.toPlainText() and not self.ui.questionInput.toPlainText()[-1].isspace() else ""
            cursor.insertText(prefix + worker.text.strip())
            self.ui.questionInput.setTextCursor(cursor)
        else:
            self.voice_input_error("No speech was recognized. Please try again.")
        worker.deleteLater()
        self.update_search_availability()
        if self._close_when_prepared:
            self.close()

    def voice_input_error(self, message):
        """Show a recording or transcription error and restore the microphone."""
        self.ui.microphoneButton.setIcon(create_microphone_icon())
        self.ui.microphoneButton.setToolTip("Start voice input")
        self.ui.microphoneButton.setAccessibleName("Start voice input")
        self.update_search_availability()
        if not self._close_when_prepared:
            QMessageBox.warning(self, "Voice input", message)

    def choose_attachment(self, kind):
        """Select one image, video, or spoken-audio file for the next query."""
        titles = {
            "image": ("Attach image", "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All files (*)"),
            "video": ("Attach video", "Videos (*.mp4 *.mkv *.webm *.mov);;All files (*)"),
            "audio": ("Attach audio", "Audio (*.wav *.mp3 *.m4a *.ogg *.flac *.webm);;All files (*)"),
        }
        title, file_filter = titles[kind]
        path, _ = QFileDialog.getOpenFileName(self, title, str(PROJECT_DIR), file_filter)
        if not path:
            return
        path = Path(path).expanduser().resolve()
        if not path.is_file():
            QMessageBox.warning(self, "Attachment unavailable", "The selected file could not be found.")
            return
        self._attachments[kind] = str(path)
        self.update_attachments()

    def remove_attachment(self, kind):
        self._attachments.pop(kind, None)
        self.update_attachments()

    def update_attachments(self):
        """Show selected files and allow each one to be removed."""
        layout = self.ui.attachmentsLayout
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._attachment_rows.clear()
        for kind, path in self._attachments.items():
            row = QWidget(self.ui.attachmentsPanel)
            row.setObjectName("attachmentRow")
            row.setStyleSheet("QWidget#attachmentRow { background-color: #e6eef7; border-radius: 5px; }")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 2, 4, 2)
            label = QLabel(f"{kind.title()}: {Path(path).name}")
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setToolTip(path)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            remove_button = QToolButton()
            remove_button.setObjectName("removeButton")
            remove_button.setText("×")
            remove_button.setToolTip("Remove attachment")
            remove_button.setAccessibleName(f"Remove {kind} attachment")
            remove_button.clicked.connect(lambda _checked=False, selected=kind: self.remove_attachment(selected))
            row_layout.addWidget(label, 1)
            row_layout.addWidget(remove_button)
            layout.addWidget(row)
            self._attachment_rows[kind] = row
        self.ui.attachmentsPanel.setVisible(bool(self._attachments))
        self.update_search_availability()

    def send_question(self):
        """Search the ready videos in the active collection in the background."""
        self.update_search_availability()
        if not self.ui.sendButton.isEnabled():
            return
        query = self.ui.questionInput.toPlainText().strip()
        options = read_search_settings(self.settings)
        options["mode"] = self.search_mode_group.checkedAction().data()
        self._search_paths = self.scoped_video_paths(options["scope"])
        attachments = dict(self._attachments)
        worker = SearchWorker(query, list(self._search_paths), PROJECT_DIR / "qdrant_data", self,
                              options=options, attachments=attachments, embedding_cache=self._embedding_cache)
        self._search_worker = worker
        parts = [escape(query).replace("\n", "<br>")] if query else []
        if options["scope"] == "current_video":
            parts.append(f"Video: {escape(Path(next(iter(self._search_paths.values()))).name)}")
        parts.extend(f"{kind.title()}: {escape(Path(path).name)}" for kind, path in attachments.items())
        message = "<br>".join(parts)
        self.ui.conversationView.append(
            '<table align="right" width="80%" cellspacing="0" cellpadding="8" bgcolor="#e6eef7">'
            f"<tr><td><b>You</b><br>{message}</td></tr></table>"
        )
        self.show_search_indicator("Searching" if options["mode"] == "fast" else "Thinking")
        self.ui.questionInput.clear()
        self._attachments.clear()
        self.update_attachments()
        self.update_search_availability()
        worker.result_ready.connect(self.search_result, Qt.ConnectionType.QueuedConnection)
        worker.finished.connect(self.search_finished, Qt.ConnectionType.QueuedConnection)
        worker.start()

    def show_search_indicator(self, label):
        """Show animated search activity at the end of the conversation."""
        view = self.ui.conversationView
        self._search_indicator_start = view.document().characterCount() - 1
        self._search_indicator_label = label
        self._search_indicator_phase = 1
        view.append(f'<p style="color: #718096;">{label}.</p>')
        self._search_indicator_timer.start()

    def animate_search_indicator(self):
        """Animate the dots without moving the user's scroll position."""
        if self._search_indicator_start is None:
            return
        self._search_indicator_phase = self._search_indicator_phase % 3 + 1
        cursor = QTextCursor(self.ui.conversationView.document().lastBlock())
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(self._search_indicator_label + "." * self._search_indicator_phase)

    def hide_search_indicator(self):
        """Remove the temporary activity message, preserving the conversation."""
        self._search_indicator_timer.stop()
        if self._search_indicator_start is None:
            return
        cursor = QTextCursor(self.ui.conversationView.document())
        cursor.setPosition(self._search_indicator_start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        self._search_indicator_start = None

    def search_result(self, results, error):
        """Display retrieved moments as links to their source videos."""
        self.hide_search_indicator()
        if error:
            self.ui.conversationView.append(f"<p><br><b>Search failed</b><br>{escape(error)}</p>")
            return
        has_answer = isinstance(results, dict)
        explanations = {}
        estimates = {}
        if has_answer:
            answer = escape(str(results.get("answer", ""))).replace("\n", "<br>")
            self.ui.conversationView.append(f"<p><br><b>Answer</b><br>{answer}</p>")
            if results.get("status") in ("unstructured", "inconsistent_timestamps"):
                self.ui.conversationView.append("<p>The answer could not be fully validated. Check the retrieved moments.</p>")
            explanations = {
                item["source_id"]: item["explanation"]
                for item in results.get("evidence", [])
                if isinstance(item, dict) and isinstance(item.get("source_id"), int)
                and isinstance(item.get("explanation"), str) and item["explanation"].strip()
            }
            estimates = {item["source_id"]: item.get("estimated_time")
                         for item in results.get("evidence", [])
                         if isinstance(item, dict) and isinstance(item.get("source_id"), int)}
            results = results.get("sources", [])
        supporting = []
        matching = []
        for result in results:
            path = self._search_paths.get(result.get("video_id"))
            if not path:
                continue
            number = result.get("source_id")
            if has_answer and number not in explanations:
                continue
            prefix = f"[{number}] " if has_answer and isinstance(number, int) and number > 0 else ""
            try:
                start, end = float(result["start"]), float(result["end"])
            except (KeyError, TypeError, ValueError, OverflowError):
                start, end = float("nan"), float("nan")
            valid_time = math.isfinite(start) and math.isfinite(end) and start >= 0 and end >= start
            if not valid_time and not has_answer:
                continue
            if not has_answer:
                key = str(len(self._result_links))
                self._result_links[key] = (path, start)
                name = escape(Path(path).name)
                row = f'{len(matching) + 1}. <a href="moment:{key}">{name}</a> - {self.format_time(int(start * 1000))}'
                score = result.get("rerank_score", result.get("score"))
                if isinstance(score, Real) and not isinstance(score, bool) and math.isfinite(score):
                    score_label = "Rerank score" if "rerank_score" in result else "Score"
                    row += f", {score_label}: {score:.2f}"
                matching.append(row)
                continue
            label = f"{prefix}Video: {escape(Path(path).name)}"
            if valid_time:
                scene = f"{self.format_time(int(start * 1000))}–{self.format_time(int(end * 1000))}"
                estimate = estimates.get(number)
                target = None
                if isinstance(estimate, Real) and not isinstance(estimate, bool):
                    try:
                        estimate = float(estimate)
                    except OverflowError:
                        estimate = float("nan")
                    if math.isfinite(estimate) and start <= estimate < end:
                        target = estimate
                key = str(len(self._result_links))
                self._result_links[key] = (path, target if target is not None else start)
                if target is not None:
                    moment = self.format_time(int(target * 1000))
                    row = f'{label}<br>Scene: {scene}, Moment: <a href="moment:{key}">~{moment}</a>'
                else:
                    row = f'{label}<br>Scene: <a href="moment:{key}">{scene}</a>'
            else:
                row = f"{label}<br>Scene: Time unavailable"
            explanation = explanations.get(number)
            if explanation:
                supporting.append(row + "<br><br>" + escape(explanation).replace("\n", "<br>"))
            else:
                matching.append(row)
        if supporting:
            self.ui.conversationView.append('<p><br><b>References</b><br>'
                                            + "<br><br>".join(supporting) + "</p>")
        elif has_answer:
            self.ui.conversationView.append('<p><br><b>References</b><br>'
                                            "No supporting references were identified.</p>")
        if matching:
            self.ui.conversationView.append('<p><br><b>Answer</b><br>'
                                            + "<br>".join(matching) + "</p>")
        elif not has_answer:
            self.ui.conversationView.append('<p><br><b>Answer</b><br>'
                                            "No matching moments found.</p>")

    def search_finished(self):
        self.hide_search_indicator()
        worker = self._search_worker
        self._search_worker = None
        worker.deleteLater()
        if self._close_when_prepared and not self._preparation_queue:
            self.close()
        else:
            self.start_next_preparation()

    def open_result(self, url):
        """Select the result's video and seek once the player is ready."""
        result = self._result_links.get(url.path()) if url.scheme() == "moment" else None
        if result is None:
            return
        path, start = result
        item = self._video_items.get(path)
        if item is None or item.data(0, STATUS_ROLE) != "ready":
            self.statusBar().showMessage("This video is no longer ready to search.")
            return
        self._pending_seek = (path, int(start * 1000))
        self.seek_timer.start(10000)
        self.ui.videoList.setCurrentItem(item)
        if self.video_path != path:
            self.select_video(item, None)
        self.apply_pending_seek()

    def apply_pending_seek(self):
        if (self._pending_seek is None or self._pending_seek[0] != self.video_path
                or self._loaded_video_path != self.video_path or self.preview_pending):
            return
        if self.player.isSeekable():
            _path, position = self._pending_seek
            self._pending_seek = None
            self.seek_timer.stop()
            self.player.setPosition(position)

    def seek_timed_out(self):
        if self._pending_seek is not None:
            self._pending_seek = None
            self.statusBar().showMessage("Could not seek to that moment in this video.")

    def queue_preparation(self, path):
        """Queue one video for background preparation."""
        self.set_preparation_status(path, "waiting")
        self._preparation_queue.append(("prepare", path, read_chunking_settings(self.settings)))
        self.start_next_preparation()

    def start_next_preparation(self):
        """Run at most one preparation job at a time."""
        if self._preparation_worker is not None or self._search_worker is not None or not self._preparation_queue:
            self.update_search_availability()
            return
        while self._preparation_queue:
            if self._preload_worker is not None:
                index = next((i for i, job in enumerate(self._preparation_queue) if job[0] != "index"), None)
                if index is None:
                    break
                action, path, chunking = self._preparation_queue[index]
                del self._preparation_queue[index]
            else:
                action, path, chunking = self._preparation_queue.popleft()
            if action == "remove":
                self.remove_collection_reference(path)
                continue
            self.set_preparation_status(path, "checking")
            worker = PreparationWorker(path, PROJECT_DIR / "qdrant_data", PROJECT_DIR / CHUNKS_DIR, self,
                                       chunking=chunking, embedding_cache=self._embedding_cache,
                                       check_only=self._preload_worker is not None)
            worker.indexing_started.connect(self.preparation_started, Qt.ConnectionType.QueuedConnection)
            worker.result_ready.connect(self.preparation_result, Qt.ConnectionType.QueuedConnection)
            self._preparation_worker = worker
            self.update_search_availability()
            worker.finished.connect(self.preparation_finished, Qt.ConnectionType.QueuedConnection)
            worker.start()
            return
        self.update_search_availability()
        if self._close_when_prepared:
            self.close()

    def preparation_started(self, path):
        """Show preparation only when a new index is actually being built."""
        item = self._video_items.get(path)
        if item is not None and item.data(0, STATUS_ROLE) != "removing":
            self.set_preparation_status(path, "preparing")

    def preparation_result(self, path, success, error):
        if self._preparation_worker.video_id:
            self._video_items[path].setData(0, VIDEO_ID_ROLE, self._preparation_worker.video_id)
        if self._video_items[path].data(0, STATUS_ROLE) == "removing":
            return
        if success and self._preparation_worker.needs_indexing:
            self.set_preparation_status(path, "waiting")
            self._preparation_queue.append(("index", path, self._preparation_worker.chunking))
            return
        self.set_preparation_status(path, "ready" if success else "failed", error)

    def preparation_finished(self):
        worker = self._preparation_worker
        self._preparation_worker = None
        worker.deleteLater()
        if self._close_when_prepared and not self._preparation_queue:
            self.close()
        else:
            self.start_next_preparation()

    def set_preparation_status(self, path, status, error=""):
        """Update the status shown for a single library item."""
        item = self._video_items[path]
        label = self._status_labels[path]
        text, color = {
            "waiting": ("", "#596579"),
            "checking": ("● Checking…", "#596579"),
            "preparing": ("● Preparing…", "#8a5a00"),
            "ready": ("● Ready", "#166534"),
            "failed": ("● Failed", "#b42318"),
            "removing": ("● Removing…", "#596579"),
        }[status]
        item.setData(0, STATUS_ROLE, status)
        item.setData(0, ERROR_ROLE, error)
        item.setToolTip(0, f"{path}\n{error}" if error else path)
        label.setText(text)
        label.setVisible(bool(text))
        label.setStyleSheet(f"color: {color};")
        item.setSizeHint(0, self.ui.videoList.itemWidget(item, 0).sizeHint())
        self.refresh_preparation_error()
        self.update_search_availability()

    def refresh_preparation_error(self):
        """Show the error and Retry button for a selected failed video."""
        item = self.ui.videoList.currentItem()
        failed = item is not None and item.data(0, STATUS_ROLE) == "failed"
        self.ui.preparationErrorLabel.setText(item.data(0, ERROR_ROLE) if failed else "")
        self.ui.preparationErrorLabel.setVisible(failed)
        self.ui.retryPreparationButton.setVisible(failed)

    def retry_preparation(self):
        item = self.ui.videoList.currentItem()
        if item is not None and item.data(0, STATUS_ROLE) == "failed":
            self.queue_preparation(item.data(0, Qt.ItemDataRole.UserRole))

    def remove_video(self, path):
        """Queue removal of the video from this collection after confirmation."""
        answer = QMessageBox.question(
            self, "Remove video?",
            f"Remove {Path(path).name} from this collection?\n\n"
            "The original video and prepared search data will be kept for reuse.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._preparation_queue = deque(job for job in self._preparation_queue if job[1] != path)
        self.set_preparation_status(path, "removing")
        self._remove_buttons[path].setEnabled(False)
        self._preparation_queue.appendleft(("remove", path, None))
        self.start_next_preparation()

    def remove_collection_reference(self, path):
        """Remove a video from the collection while keeping reusable data."""
        if not self.save_video_list([entry for entry in self._video_items if entry != path]):
            self._remove_buttons[path].setEnabled(True)
            self.set_preparation_status(path, "failed", "The collection could not be saved.")
            return
        item = self._video_items.pop(path)
        self._status_labels.pop(path)
        self._remove_buttons.pop(path)
        if self.video_path == path:
            self.select_video(None, None)
        item.parent().removeChild(item)

    def closeEvent(self, event):
        """Finish the active job before releasing its worker and database."""
        self.voice_recorder.stop(discard=True)
        if (self._preload_worker is not None or self._preparation_worker is not None
                or self._search_worker is not None or self._transcription_worker is not None):
            self._close_when_prepared = True
            self._preparation_queue = deque(job for job in self._preparation_queue if job[0] == "remove")
            self.ui.addVideosButton.setEnabled(False)
            self.ui.newCollectionButton.setEnabled(False)
            self.ui.actionNewCollection.setEnabled(False)
            self.ui.actionOpenCollection.setEnabled(False)
            self.ui.actionSearchSettings.setEnabled(False)
            self.ui.actionChunkingSettings.setEnabled(False)
            self.ui.recentCollectionsMenu.setEnabled(False)
            self.ui.retryPreparationButton.setEnabled(False)
            self.ui.questionInput.setEnabled(False)
            self.ui.attachButton.setEnabled(False)
            self.ui.microphoneButton.setEnabled(False)
            self.update_search_availability()
            for button in self._remove_buttons.values():
                button.setEnabled(False)
            self.statusBar().showMessage("Finishing the current task before closing…")
            event.ignore()
        else:
            self._embedding_cache.release()
            super().closeEvent(event)

    def update_media_status(self, status):
        """Load a muted first frame before showing the player."""
        if (status == QMediaPlayer.MediaStatus.LoadedMedia and self.video_path
                and self._loaded_video_path != self.video_path
                and self.player.source() == QUrl.fromLocalFile(self.video_path)):
            self._loaded_video_path = self.video_path
            resolution = self.player.metaData().value(QMediaMetaData.Key.Resolution)
            if isinstance(resolution, QSize):
                self.set_video_size(resolution)
            self.preview_pending = True
            self.hold_preview_audio()
            self.preview_timer.start(5000)
            self.player.play()
            self.apply_pending_seek()

    def show_video_frame(self, frame):
        """Show a decoded frame and pause after preparing the preview."""
        if not frame.isValid() or not self.video_path or self._loaded_video_path != self.video_path:
            return
        if self.preview_pending:
            self.player.pause()
            self.cancel_preview()
            self.show_playback_controls()
            self.apply_pending_seek()
            self.statusBar().clearMessage()
        self.ui.emptyState.hide()
        self.ui.videoContainer.show()

    def cancel_preview(self):
        """Stop waiting for the first preview frame."""
        self.preview_timer.stop()
        self.preview_pending = False

    def hold_preview_audio(self):
        """Keep automatic preview playback muted until the user presses Play."""
        if not self.preview_audio_held:
            self.preview_was_muted = self.audio_output.isMuted()
            self.preview_audio_held = True
        self.audio_output.setMuted(True)

    def release_preview_audio(self):
        """Restore the user's mute setting after preview playback."""
        if self.preview_audio_held:
            self.preview_audio_held = False
            self.audio_output.setMuted(self.preview_was_muted)
            self.update_volume_icon()

    def preview_timed_out(self):
        """Allow playback if the first frame could not be prepared in time."""
        if self.preview_pending:
            self.player.pause()
            self.cancel_preview()
            self.ui.emptyState.hide()
            self.ui.videoContainer.show()
            self.show_playback_controls()
            self.apply_pending_seek()
            self.statusBar().showMessage("Preview unavailable. Press Play to try playback.")

    def show_playback_controls(self):
        """Enable the playback controls for the selected file."""
        self.ui.playbackControls.show()
        self.ui.playButton.setEnabled(True)
        self.update_seekable(self.player.isSeekable())
        self.resize_video()

    def toggle_playback(self):
        """Play or pause the video with the same button."""
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.release_preview_audio()
            self.player.play()

    def set_player_volume(self, value):
        """Apply the volume slider without changing the user's mute choice."""
        self.audio_output.setVolume(value / 100)
        self.update_volume_icon()

    def toggle_volume_mute(self):
        """Toggle mute while preserving the silent preview."""
        if self.preview_audio_held:
            self.preview_was_muted = not self.preview_was_muted
        else:
            self.audio_output.setMuted(not self.audio_output.isMuted())
        self.update_volume_icon()

    def update_volume_icon(self):
        """Reflect the user's volume and mute choice on the player button."""
        muted = self.preview_was_muted if self.preview_audio_held else self.audio_output.isMuted()
        icon = QStyle.StandardPixmap.SP_MediaVolumeMuted if muted or not self.ui.volumeSlider.value() else QStyle.StandardPixmap.SP_MediaVolume
        self.ui.volumeButton.setIcon(self.style().standardIcon(icon))

    def update_volume_visibility(self):
        """Hide the volume popup when it is no longer hovered or focused."""
        visible = (self.ui.volumeControl.underMouse() or self.ui.volumePopup.underMouse()
                   or self.ui.volumeButton.hasFocus())
        if not visible:
            self.ui.volumePopup.hide()

    def position_volume_popup(self):
        """Place the floating slider below the speaker, within the screen."""
        popup = self.ui.volumePopup
        popup.adjustSize()
        anchor = self.ui.volumeButton.mapToGlobal(QPoint(0, self.ui.volumeButton.height()))
        x = anchor.x() + (self.ui.volumeButton.width() - popup.width()) // 2
        y = anchor.y()
        screen = QApplication.screenAt(anchor) or self.ui.volumeButton.screen()
        if screen is not None:
            bounds = screen.availableGeometry()
            x = max(bounds.left(), min(x, bounds.right() - popup.width() + 1))
            if y + popup.height() > bounds.bottom() + 1:
                y = self.ui.volumeButton.mapToGlobal(QPoint(0, 0)).y() - popup.height()
            y = max(bounds.top(), min(y, bounds.bottom() - popup.height() + 1))
        popup.move(x, y)

    def show_volume_popup(self):
        """Show the slider while the speaker or slider is hovered or focused."""
        self._volume_hide_timer.stop()
        self.position_volume_popup()
        self.ui.volumePopup.show()
        self.ui.volumePopup.raise_()

    def update_play_button(self, state):
        """Keep the button text in sync with the player."""
        self.ui.playButton.setText(
            "Pause" if state == QMediaPlayer.PlaybackState.PlayingState else "Play"
        )

    @staticmethod
    def format_time(milliseconds):
        """Format a position in milliseconds as minutes and seconds."""
        seconds = max(0, milliseconds) // 1000
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

    def update_position(self, position):
        """Update the timeline without interrupting a user's drag."""
        duration = self.player.duration()
        if not self.ui.seekSlider.isSliderDown():
            value = position * self.ui.seekSlider.maximum() // duration if duration > 0 else 0
            self.ui.seekSlider.setValue(value)
            self.ui.timeLabel.setText(f"{self.format_time(position)} / {self.format_time(duration)}")

    def update_duration(self, _duration):
        self.update_position(self.player.position())
        self.update_seekable(self.player.isSeekable())

    def update_seekable(self, seekable):
        self.ui.seekSlider.setEnabled(seekable and self.player.duration() > 0)
        self.apply_pending_seek()

    def show_seek_position(self, value):
        position = value * self.player.duration() // self.ui.seekSlider.maximum()
        self.ui.timeLabel.setText(f"{self.format_time(position)} / {self.format_time(self.player.duration())}")

    def seek_video(self):
        """Seek to the selected timeline position."""
        position = self.ui.seekSlider.value() * self.player.duration() // self.ui.seekSlider.maximum()
        self.player.setPosition(position)

    def set_video_size(self, size):
        """Fit the player to the video's aspect ratio."""
        if size.isValid() and not size.isEmpty():
            self.video_size = size
            self.resize_video()

    def resize_video(self):
        """Center the fitted video and its controls together in the player area."""
        bounds = self.ui.videoContainer.contentsRect().adjusted(12, 12, -12, -12)
        controls_visible = not self.ui.playbackControls.isHidden()
        controls_height = self.ui.playbackControls.sizeHint().height() if controls_visible else 0
        gap = 4 if controls_visible else 0
        available = QSize(bounds.width(), max(0, bounds.height() - controls_height - gap))
        if not available.isEmpty():
            size = (self.video_size.scaled(available, Qt.AspectRatioMode.KeepAspectRatio)
                    if self.video_size.isValid() else available)
            x = bounds.x() + (available.width() - size.width()) // 2
            y = bounds.y() + (bounds.height() - size.height() - controls_height - gap) // 2
            self.video_widget.setGeometry(x, y, size.width(), size.height())
            if controls_visible:
                self.ui.playbackControls.setGeometry(x, y + size.height() + gap, size.width(), controls_height)
                if not self.ui.volumePopup.isHidden():
                    self.position_volume_popup()

    def eventFilter(self, watched, event):
        if watched in (self.ui.videoContainer, self.ui.playbackControls) and event.type() == QEvent.Type.Resize:
            self.resize_video()
        if watched is self.ui.conversationView.viewport() and event.type() == QEvent.Type.Resize:
            self.position_preload_indicator()
        if watched is self.ui.questionInput and event.type() == QEvent.Type.Resize:
            self.position_voice_indicator()
        if watched in (self.ui.volumeControl, self.ui.volumeButton, self.ui.volumePopup, self.ui.volumeSlider):
            if (watched is self.ui.volumeButton and event.type() == QEvent.Type.KeyPress
                    and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)):
                change = 5 if event.key() == Qt.Key.Key_Up else -5
                self.ui.volumeSlider.setValue(self.ui.volumeSlider.value() + change)
                self.show_volume_popup()
                return True
            if event.type() in (QEvent.Type.Enter, QEvent.Type.FocusIn):
                self.show_volume_popup()
            elif event.type() in (QEvent.Type.Leave, QEvent.Type.FocusOut):
                self._volume_hide_timer.start()
        return super().eventFilter(watched, event)

    def show_player_error(self, _error, error_string):
        """Show playback errors in the window's status bar."""
        self.cancel_preview()
        self.player.stop()
        self.release_preview_audio()
        self._pending_seek = None
        self._loaded_video_path = None
        self.seek_timer.stop()
        self.ui.videoContainer.hide()
        self.ui.playbackControls.hide()
        self.ui.emptyStateLabel.setText("Unable to load this video.")
        self.ui.emptyState.show()
        self.video_path = None
        self.ui.videoList.setCurrentItem(None)
        self.update_search_availability()
        self.ui.playButton.setEnabled(False)
        self.ui.seekSlider.setEnabled(False)
        self.statusBar().showMessage(f"Video playback error: {error_string}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
