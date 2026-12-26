# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QDockWidget, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QMainWindow, QMenu,
    QMenuBar, QPlainTextEdit, QPushButton, QSizePolicy,
    QSlider, QSpacerItem, QStatusBar, QTextBrowser,
    QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget)

class Ui_MomentSearch(object):
    def setupUi(self, MomentSearch):
        if not MomentSearch.objectName():
            MomentSearch.setObjectName(u"MomentSearch")
        MomentSearch.resize(1068, 689)
        MomentSearch.setStyleSheet(u"QPushButton, QToolButton#attachButton, QToolButton#searchModeButton, QToolButton#removeButton {\n"
"    background-color: #f8fbfe; color: #244862; border: 1px solid #bfd3e2; border-radius: 6px; padding: 4px 10px;\n"
"}\n"
"QPushButton:hover, QToolButton#attachButton:hover, QToolButton#searchModeButton:hover, QToolButton#removeButton:hover {\n"
"    background-color: #e4f0f9; border-color: #9fbed5;\n"
"}\n"
"QPushButton:pressed, QToolButton#attachButton:pressed, QToolButton#searchModeButton:pressed, QToolButton#removeButton:pressed {\n"
"    background-color: #d4e5f3;\n"
"}\n"
"QPushButton:disabled, QToolButton:disabled {\n"
"    color: #94a6b5; background-color: #f0f4f7; border-color: #d6e2ec;\n"
"}\n"
"QToolButton#removeButton { padding: 2px 6px; }\n"
"QToolButton#attachButton { background-color: #dceaf5; border: 1px solid #bfd3e2; border-radius: 16px; padding: 0px; font-size: 20px; }\n"
"QToolButton#attachButton:hover { background-color: #cde1f0; }\n"
"QToolButton#attachButton:pressed { background-color: #bd"
                        "d7e9; }\n"
"QToolButton#attachButton::menu-indicator { image: none; }\n"
"QPushButton#sendButton { background-color: #3979ab; border: 1px solid #326b99; border-radius: 16px; padding: 0px; }\n"
"QPushButton#sendButton:hover { background-color: #326e9d; }\n"
"QPushButton#sendButton:pressed { background-color: #285d88; }\n"
"QPushButton#sendButton:disabled { background-color: #edf2f6; border-color: #d6e2ec; }")
        self.actionNewCollection = QAction(MomentSearch)
        self.actionNewCollection.setObjectName(u"actionNewCollection")
        self.actionOpenCollection = QAction(MomentSearch)
        self.actionOpenCollection.setObjectName(u"actionOpenCollection")
        self.actionExit = QAction(MomentSearch)
        self.actionExit.setObjectName(u"actionExit")
        self.actionSearchSettings = QAction(MomentSearch)
        self.actionSearchSettings.setObjectName(u"actionSearchSettings")
        self.actionChunkingSettings = QAction(MomentSearch)
        self.actionChunkingSettings.setObjectName(u"actionChunkingSettings")
        self.centralwidget = QWidget(MomentSearch)
        self.centralwidget.setObjectName(u"centralwidget")
        self.vboxLayout = QVBoxLayout(self.centralwidget)
        self.vboxLayout.setObjectName(u"vboxLayout")
        self.playerPanel = QWidget(self.centralwidget)
        self.playerPanel.setObjectName(u"playerPanel")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.playerPanel.sizePolicy().hasHeightForWidth())
        self.playerPanel.setSizePolicy(sizePolicy)
        self.verticalLayout_3 = QVBoxLayout(self.playerPanel)
        self.verticalLayout_3.setSpacing(4)
        self.verticalLayout_3.setObjectName(u"verticalLayout_3")
        self.verticalLayout_3.setContentsMargins(0, 0, 0, 0)
        self.videoPlayerHeading = QLabel(self.playerPanel)
        self.videoPlayerHeading.setObjectName(u"videoPlayerHeading")
        self.videoPlayerHeading.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout_3.addWidget(self.videoPlayerHeading)

        self.emptyState = QWidget(self.playerPanel)
        self.emptyState.setObjectName(u"emptyState")
        self.emptyState.setStyleSheet(u"QWidget#emptyState { background-color: #f1f6fb; border: 1px solid #d6e2ec; border-radius: 8px; }\n"
"QLabel#emptyStateLabel { color: #64748b; }")
        self.emptyStateLayout = QVBoxLayout(self.emptyState)
        self.emptyStateLayout.setObjectName(u"emptyStateLayout")
        self.emptyStateLayout.setContentsMargins(0, 0, 0, 0)
        self.emptyTopSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.emptyStateLayout.addItem(self.emptyTopSpacer)

        self.emptyStateLabel = QLabel(self.emptyState)
        self.emptyStateLabel.setObjectName(u"emptyStateLabel")
        self.emptyStateLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.emptyStateLayout.addWidget(self.emptyStateLabel)

        self.emptyBottomSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.emptyStateLayout.addItem(self.emptyBottomSpacer)


        self.verticalLayout_3.addWidget(self.emptyState)

        self.videoContainer = QWidget(self.playerPanel)
        self.videoContainer.setObjectName(u"videoContainer")
        self.videoContainer.setStyleSheet(u"QWidget#videoContainer { background-color: #f1f6fb; border: 1px solid #d6e2ec; border-radius: 8px; }")
        self.videoContainer.setMinimumSize(QSize(0, 300))
        self.volumePopup = QFrame(self.videoContainer)
        self.volumePopup.setObjectName(u"volumePopup")
        self.volumePopup.setStyleSheet(u"QFrame#volumePopup { background-color: #e6eef7; border: 1px solid #cbdce9; border-radius: 6px; }\n"
"QSlider#volumeSlider::groove:vertical { width: 4px; background-color: #c1d3e1; border-radius: 2px; }\n"
"QSlider#volumeSlider::add-page:vertical { background-color: #568fb9; border-radius: 2px; }\n"
"QSlider#volumeSlider::handle:vertical { background-color: #568fb9; height: 12px; margin: 0 -4px; border-radius: 6px; }")
        self.volumePopupLayout = QVBoxLayout(self.volumePopup)
        self.volumePopupLayout.setObjectName(u"volumePopupLayout")
        self.volumePopupLayout.setContentsMargins(8, 8, 8, 8)
        self.volumeSlider = QSlider(self.volumePopup)
        self.volumeSlider.setObjectName(u"volumeSlider")
        self.volumeSlider.setMinimumSize(QSize(20, 90))
        self.volumeSlider.setMaximumSize(QSize(20, 90))
        self.volumeSlider.setOrientation(Qt.Orientation.Vertical)
        self.volumeSlider.setMaximum(100)
        self.volumeSlider.setValue(100)

        self.volumePopupLayout.addWidget(self.volumeSlider)

        self.videoLayout = QVBoxLayout(self.videoContainer)
        self.videoLayout.setObjectName(u"videoLayout")
        self.videoLayout.setContentsMargins(0, 0, 0, 0)

        self.verticalLayout_3.addWidget(self.videoContainer)

        self.playbackControls = QWidget(self.playerPanel)
        self.playbackControls.setObjectName(u"playbackControls")
        self.playbackControls.setStyleSheet(u"QWidget#playbackControls { background-color: #e6eef7; border: 1px solid #cbdce9; border-radius: 6px; }\n"
"QPushButton#playButton { background-color: #d4e5f3; color: #244862; border: 1px solid #b8d1e4; border-radius: 6px; padding: 4px 10px; }\n"
"QPushButton#playButton:hover { background-color: #c3dcee; }\n"
"QPushButton#playButton:disabled { color: #8b9eae; background-color: #e3ebf1; }\n"
"QLabel#timeLabel { color: #334e64; background: transparent; border: none; }\n"
"QWidget#volumeControl { background: transparent; border: none; }\n"
"QSlider#seekSlider::groove:horizontal { height: 4px; background-color: #c1d3e1; border-radius: 2px; }\n"
"QSlider#seekSlider::sub-page:horizontal { background-color: #568fb9; border-radius: 2px; }\n"
"QSlider#seekSlider::handle:horizontal { background-color: #568fb9; width: 12px; margin: -4px 0; border-radius: 6px; }\n"
"QSlider#seekSlider:disabled::handle:horizontal { background-color: #a9bac7; }")
        self.playbackLayout = QHBoxLayout(self.playbackControls)
        self.playbackLayout.setObjectName(u"playbackLayout")
        self.playbackLayout.setContentsMargins(10, 6, 10, 6)
        self.playButton = QPushButton(self.playbackControls)
        self.playButton.setObjectName(u"playButton")
        self.playButton.setMinimumSize(QSize(70, 0))
        self.playButton.setMaximumSize(QSize(70, 16777215))
        self.playButton.setEnabled(False)

        self.playbackLayout.addWidget(self.playButton)

        self.seekSlider = QSlider(self.playbackControls)
        self.seekSlider.setObjectName(u"seekSlider")
        self.seekSlider.setOrientation(Qt.Orientation.Horizontal)
        self.seekSlider.setMaximum(1000000)
        self.seekSlider.setEnabled(False)

        self.playbackLayout.addWidget(self.seekSlider)

        self.timeLabel = QLabel(self.playbackControls)
        self.timeLabel.setObjectName(u"timeLabel")

        self.playbackLayout.addWidget(self.timeLabel)

        self.volumeControl = QWidget(self.playbackControls)
        self.volumeControl.setObjectName(u"volumeControl")
        self.volumeLayout = QHBoxLayout(self.volumeControl)
        self.volumeLayout.setSpacing(4)
        self.volumeLayout.setObjectName(u"volumeLayout")
        self.volumeLayout.setContentsMargins(0, 0, 0, 0)
        self.volumeButton = QToolButton(self.volumeControl)
        self.volumeButton.setObjectName(u"volumeButton")
        self.volumeButton.setAutoRaise(True)

        self.volumeLayout.addWidget(self.volumeButton)


        self.playbackLayout.addWidget(self.volumeControl)


        self.verticalLayout_3.addWidget(self.playbackControls)


        self.vboxLayout.addWidget(self.playerPanel)

        MomentSearch.setCentralWidget(self.centralwidget)
        self.libraryDock = QDockWidget(MomentSearch)
        self.libraryDock.setObjectName(u"libraryDock")
        self.libraryDock.setStyleSheet(u"QDockWidget::title { text-align: center; font-weight: bold; }")
        self.libraryPanel = QWidget()
        self.libraryPanel.setObjectName(u"libraryPanel")
        self.libraryPanel.setMinimumSize(QSize(170, 0))
        self.libraryLayout = QVBoxLayout(self.libraryPanel)
        self.libraryLayout.setObjectName(u"libraryLayout")
        self.videoList = QTreeWidget(self.libraryPanel)
        self.videoList.setObjectName(u"videoList")
        self.videoList.setHeaderHidden(True)
        self.videoList.setIndentation(16)
        self.videoList.setAnimated(True)
        self.videoList.setStyleSheet(u"QTreeWidget {\n"
"    background-color: #edf3f8;\n"
"    color: #243547;\n"
"    border: 1px solid #d6e2ec;\n"
"    border-radius: 6px;\n"
"    padding: 4px;\n"
"    selection-background-color: #c9e1f3;\n"
"    selection-color: #183349;\n"
"}")

        self.libraryLayout.addWidget(self.videoList)

        self.newCollectionButton = QPushButton(self.libraryPanel)
        self.newCollectionButton.setObjectName(u"newCollectionButton")

        self.libraryLayout.addWidget(self.newCollectionButton)

        self.addVideosButton = QPushButton(self.libraryPanel)
        self.addVideosButton.setObjectName(u"addVideosButton")

        self.libraryLayout.addWidget(self.addVideosButton)

        self.preparationErrorLabel = QLabel(self.libraryPanel)
        self.preparationErrorLabel.setObjectName(u"preparationErrorLabel")
        self.preparationErrorLabel.setWordWrap(True)
        self.preparationErrorLabel.setTextFormat(Qt.TextFormat.PlainText)

        self.libraryLayout.addWidget(self.preparationErrorLabel)

        self.retryPreparationButton = QPushButton(self.libraryPanel)
        self.retryPreparationButton.setObjectName(u"retryPreparationButton")

        self.libraryLayout.addWidget(self.retryPreparationButton)

        self.libraryDock.setWidget(self.libraryPanel)
        MomentSearch.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.libraryDock)
        self.queryDock = QDockWidget(MomentSearch)
        self.queryDock.setObjectName(u"queryDock")
        self.queryDock.setStyleSheet(u"QDockWidget::title { text-align: center; font-weight: bold; }")
        self.queryPanel = QWidget()
        self.queryPanel.setObjectName(u"queryPanel")
        self.queryPanel.setMinimumSize(QSize(240, 0))
        self.queryLayout = QVBoxLayout(self.queryPanel)
        self.queryLayout.setObjectName(u"queryLayout")
        self.searchScopeHint = QLabel(self.queryPanel)
        self.searchScopeHint.setObjectName(u"searchScopeHint")
        self.searchScopeHint.setWordWrap(True)

        self.queryLayout.addWidget(self.searchScopeHint)

        self.conversationView = QTextBrowser(self.queryPanel)
        self.conversationView.setObjectName(u"conversationView")
        self.conversationView.setOpenLinks(False)
        self.conversationView.setOpenExternalLinks(False)
        self.conversationView.setStyleSheet(u"QTextBrowser { background-color: #f8fafc; border: 1px solid #d6e2ec; border-radius: 6px; padding: 8px; }")

        self.queryLayout.addWidget(self.conversationView)

        self.composerFrame = QFrame(self.queryPanel)
        self.composerFrame.setObjectName(u"composerFrame")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.composerFrame.sizePolicy().hasHeightForWidth())
        self.composerFrame.setSizePolicy(sizePolicy1)
        self.composerFrame.setStyleSheet(u"QFrame#composerFrame { background-color: white; border: 1px solid #c5d2df; border-radius: 8px; }\n"
"QPlainTextEdit#questionInput { background-color: transparent; border: none; padding: 6px; }")
        self.composerLayout = QVBoxLayout(self.composerFrame)
        self.composerLayout.setSpacing(4)
        self.composerLayout.setObjectName(u"composerLayout")
        self.composerLayout.setContentsMargins(0, 0, 0, 0)
        self.attachmentsPanel = QWidget(self.composerFrame)
        self.attachmentsPanel.setObjectName(u"attachmentsPanel")
        self.attachmentsLayout = QVBoxLayout(self.attachmentsPanel)
        self.attachmentsLayout.setSpacing(4)
        self.attachmentsLayout.setObjectName(u"attachmentsLayout")
        self.attachmentsLayout.setContentsMargins(6, 6, 6, 0)

        self.composerLayout.addWidget(self.attachmentsPanel)

        self.questionInput = QPlainTextEdit(self.composerFrame)
        self.questionInput.setObjectName(u"questionInput")
        self.questionInput.setMinimumSize(QSize(0, 58))
        self.questionInput.setMaximumSize(QSize(16777215, 100))

        self.composerLayout.addWidget(self.questionInput)

        self.composerFooter = QFrame(self.composerFrame)
        self.composerFooter.setObjectName(u"composerFooter")
        self.composerFooter.setStyleSheet(u"QFrame#composerFooter { background-color: #edf3f8; border: none; border-top: 1px solid #d6e2ec; border-bottom-left-radius: 5px; border-bottom-right-radius: 5px; }")
        self.sendLayout = QHBoxLayout(self.composerFooter)
        self.sendLayout.setObjectName(u"sendLayout")
        self.sendLayout.setContentsMargins(6, 5, 6, 6)
        self.attachButton = QToolButton(self.composerFooter)
        self.attachButton.setObjectName(u"attachButton")
        self.attachButton.setMinimumSize(QSize(32, 32))
        self.attachButton.setMaximumSize(QSize(32, 32))
        self.attachButton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.sendLayout.addWidget(self.attachButton)

        self.searchStatusLabel = QLabel(self.composerFooter)
        self.searchStatusLabel.setObjectName(u"searchStatusLabel")
        self.searchStatusLabel.setWordWrap(True)

        self.sendLayout.addWidget(self.searchStatusLabel)

        self.sendSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.sendLayout.addItem(self.sendSpacer)

        self.searchModeButton = QToolButton(self.composerFooter)
        self.searchModeButton.setObjectName(u"searchModeButton")
        self.searchModeButton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.sendLayout.addWidget(self.searchModeButton)

        self.microphoneButton = QToolButton(self.composerFooter)
        self.microphoneButton.setObjectName(u"microphoneButton")
        self.microphoneButton.setMinimumSize(QSize(32, 32))
        self.microphoneButton.setAutoRaise(True)

        self.sendLayout.addWidget(self.microphoneButton)

        self.sendButton = QPushButton(self.composerFooter)
        self.sendButton.setObjectName(u"sendButton")
        self.sendButton.setMinimumSize(QSize(32, 32))
        self.sendButton.setMaximumSize(QSize(32, 32))
        self.sendButton.setEnabled(False)

        self.sendLayout.addWidget(self.sendButton)


        self.composerLayout.addWidget(self.composerFooter)


        self.queryLayout.addWidget(self.composerFrame)

        self.queryDock.setWidget(self.queryPanel)
        MomentSearch.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.queryDock)
        self.menubar = QMenuBar(MomentSearch)
        self.menubar.setObjectName(u"menubar")
        self.fileMenu = QMenu(self.menubar)
        self.fileMenu.setObjectName(u"fileMenu")
        self.recentCollectionsMenu = QMenu(self.fileMenu)
        self.recentCollectionsMenu.setObjectName(u"recentCollectionsMenu")
        self.viewMenu = QMenu(self.menubar)
        self.viewMenu.setObjectName(u"viewMenu")
        self.settingsMenu = QMenu(self.menubar)
        self.settingsMenu.setObjectName(u"settingsMenu")
        MomentSearch.setMenuBar(self.menubar)
        self.statusbar = QStatusBar(MomentSearch)
        self.statusbar.setObjectName(u"statusbar")
        MomentSearch.setStatusBar(self.statusbar)

        self.menubar.addAction(self.fileMenu.menuAction())
        self.menubar.addAction(self.viewMenu.menuAction())
        self.menubar.addAction(self.settingsMenu.menuAction())
        self.fileMenu.addAction(self.actionNewCollection)
        self.fileMenu.addAction(self.actionOpenCollection)
        self.fileMenu.addAction(self.recentCollectionsMenu.menuAction())
        self.fileMenu.addSeparator()
        self.fileMenu.addAction(self.actionExit)
        self.settingsMenu.addAction(self.actionChunkingSettings)
        self.settingsMenu.addAction(self.actionSearchSettings)

        self.retranslateUi(MomentSearch)

        QMetaObject.connectSlotsByName(MomentSearch)
    # setupUi

    def retranslateUi(self, MomentSearch):
        MomentSearch.setWindowTitle(QCoreApplication.translate("MomentSearch", u"Memento", None))
        self.actionNewCollection.setText(QCoreApplication.translate("MomentSearch", u"&New Collection\u2026", None))
#if QT_CONFIG(shortcut)
        self.actionNewCollection.setShortcut(QCoreApplication.translate("MomentSearch", u"Ctrl+N", None))
#endif // QT_CONFIG(shortcut)
        self.actionOpenCollection.setText(QCoreApplication.translate("MomentSearch", u"&Open Collection\u2026", None))
#if QT_CONFIG(shortcut)
        self.actionOpenCollection.setShortcut(QCoreApplication.translate("MomentSearch", u"Ctrl+O", None))
#endif // QT_CONFIG(shortcut)
        self.actionExit.setText(QCoreApplication.translate("MomentSearch", u"E&xit", None))
#if QT_CONFIG(shortcut)
        self.actionExit.setShortcut(QCoreApplication.translate("MomentSearch", u"Ctrl+Q", None))
#endif // QT_CONFIG(shortcut)
        self.actionSearchSettings.setText(QCoreApplication.translate("MomentSearch", u"&Search\u2026", None))
        self.actionChunkingSettings.setText(QCoreApplication.translate("MomentSearch", u"&Indexing\u2026", None))
        self.videoPlayerHeading.setText(QCoreApplication.translate("MomentSearch", u"Video Player", None))
        self.emptyStateLabel.setText(QCoreApplication.translate("MomentSearch", u"Create or open a collection to get started", None))
#if QT_CONFIG(accessibility)
        self.volumeSlider.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Volume", None))
#endif // QT_CONFIG(accessibility)
#if QT_CONFIG(tooltip)
        self.volumeSlider.setToolTip(QCoreApplication.translate("MomentSearch", u"Adjust volume", None))
#endif // QT_CONFIG(tooltip)
        self.playButton.setText(QCoreApplication.translate("MomentSearch", u"Play", None))
        self.timeLabel.setText(QCoreApplication.translate("MomentSearch", u"00:00 / 00:00", None))
#if QT_CONFIG(tooltip)
        self.volumeButton.setToolTip(QCoreApplication.translate("MomentSearch", u"Mute or unmute; use Up and Down to adjust volume", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(accessibility)
        self.volumeButton.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Mute or unmute", None))
#endif // QT_CONFIG(accessibility)
        self.libraryDock.setWindowTitle(QCoreApplication.translate("MomentSearch", u"Video Library", None))
        ___qtreewidgetitem = self.videoList.headerItem()
        ___qtreewidgetitem.setText(0, QCoreApplication.translate("MomentSearch", u"Collections", None))
        self.newCollectionButton.setText(QCoreApplication.translate("MomentSearch", u"New Collection", None))
        self.addVideosButton.setText(QCoreApplication.translate("MomentSearch", u"Add Videos", None))
        self.preparationErrorLabel.setText("")
        self.retryPreparationButton.setText(QCoreApplication.translate("MomentSearch", u"Retry", None))
        self.queryDock.setWindowTitle(QCoreApplication.translate("MomentSearch", u"Video Chat", None))
        self.searchScopeHint.setText(QCoreApplication.translate("MomentSearch", u"Select a ready video in the library.", None))
#if QT_CONFIG(accessibility)
        self.conversationView.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Conversation", None))
#endif // QT_CONFIG(accessibility)
        self.questionInput.setPlaceholderText(QCoreApplication.translate("MomentSearch", u"Ask a question about your videos\u2026", None))
#if QT_CONFIG(accessibility)
        self.questionInput.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Your question", None))
#endif // QT_CONFIG(accessibility)
        self.attachButton.setText(QCoreApplication.translate("MomentSearch", u"+", None))
#if QT_CONFIG(tooltip)
        self.attachButton.setToolTip(QCoreApplication.translate("MomentSearch", u"Add an image, video, or audio query", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(accessibility)
        self.attachButton.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Add attachment", None))
#endif // QT_CONFIG(accessibility)
        self.searchStatusLabel.setText("")
        self.searchModeButton.setText(QCoreApplication.translate("MomentSearch", u"Mode", None))
#if QT_CONFIG(tooltip)
        self.searchModeButton.setToolTip(QCoreApplication.translate("MomentSearch", u"Search mode: Fast", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(accessibility)
        self.searchModeButton.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Search Mode", None))
#endif // QT_CONFIG(accessibility)
#if QT_CONFIG(tooltip)
        self.microphoneButton.setToolTip(QCoreApplication.translate("MomentSearch", u"Start voice input", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(accessibility)
        self.microphoneButton.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Start voice input", None))
#endif // QT_CONFIG(accessibility)
#if QT_CONFIG(tooltip)
        self.sendButton.setToolTip(QCoreApplication.translate("MomentSearch", u"Send question", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(accessibility)
        self.sendButton.setAccessibleName(QCoreApplication.translate("MomentSearch", u"Send question", None))
#endif // QT_CONFIG(accessibility)
        self.sendButton.setText("")
        self.fileMenu.setTitle(QCoreApplication.translate("MomentSearch", u"&File", None))
        self.recentCollectionsMenu.setTitle(QCoreApplication.translate("MomentSearch", u"Recent Collections", None))
        self.viewMenu.setTitle(QCoreApplication.translate("MomentSearch", u"&View", None))
        self.settingsMenu.setTitle(QCoreApplication.translate("MomentSearch", u"&Settings", None))
    # retranslateUi

