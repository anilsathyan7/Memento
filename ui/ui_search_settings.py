# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'search_settings.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox,
    QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

class Ui_SearchSettings(object):
    def setupUi(self, SearchSettings):
        if not SearchSettings.objectName():
            SearchSettings.setObjectName(u"SearchSettings")
        self.verticalLayout = QVBoxLayout(SearchSettings)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.formLayout = QFormLayout()
        self.formLayout.setObjectName(u"formLayout")
        self.searchScopeLabel = QLabel(SearchSettings)
        self.searchScopeLabel.setObjectName(u"searchScopeLabel")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.searchScopeLabel)

        self.searchScopeComboBox = QComboBox(SearchSettings)
        self.searchScopeComboBox.addItem("")
        self.searchScopeComboBox.addItem("")
        self.searchScopeComboBox.setObjectName(u"searchScopeComboBox")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.searchScopeComboBox)

        self.resultLimitLabel = QLabel(SearchSettings)
        self.resultLimitLabel.setObjectName(u"resultLimitLabel")

        self.formLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.resultLimitLabel)

        self.resultLimitSpinBox = QSpinBox(SearchSettings)
        self.resultLimitSpinBox.setObjectName(u"resultLimitSpinBox")
        self.resultLimitSpinBox.setMinimum(1)
        self.resultLimitSpinBox.setMaximum(4)
        self.resultLimitSpinBox.setValue(4)

        self.formLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.resultLimitSpinBox)

        self.videoResolutionLabel = QLabel(SearchSettings)
        self.videoResolutionLabel.setObjectName(u"videoResolutionLabel")

        self.formLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.videoResolutionLabel)

        self.videoResolutionComboBox = QComboBox(SearchSettings)
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.addItem("")
        self.videoResolutionComboBox.setObjectName(u"videoResolutionComboBox")

        self.formLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.videoResolutionComboBox)

        self.thinkingLabel = QLabel(SearchSettings)
        self.thinkingLabel.setObjectName(u"thinkingLabel")

        self.formLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.thinkingLabel)

        self.thinkingCheckBox = QCheckBox(SearchSettings)
        self.thinkingCheckBox.setObjectName(u"thinkingCheckBox")

        self.formLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.thinkingCheckBox)

        self.rerankingLabel = QLabel(SearchSettings)
        self.rerankingLabel.setObjectName(u"rerankingLabel")

        self.formLayout.setWidget(4, QFormLayout.ItemRole.LabelRole, self.rerankingLabel)

        self.rerankingCheckBox = QCheckBox(SearchSettings)
        self.rerankingCheckBox.setObjectName(u"rerankingCheckBox")

        self.formLayout.setWidget(4, QFormLayout.ItemRole.FieldRole, self.rerankingCheckBox)

        self.rerankLimitLabel = QLabel(SearchSettings)
        self.rerankLimitLabel.setObjectName(u"rerankLimitLabel")

        self.formLayout.setWidget(5, QFormLayout.ItemRole.LabelRole, self.rerankLimitLabel)

        self.rerankLimitSpinBox = QSpinBox(SearchSettings)
        self.rerankLimitSpinBox.setObjectName(u"rerankLimitSpinBox")
        self.rerankLimitSpinBox.setMinimum(1)
        self.rerankLimitSpinBox.setMaximum(50)
        self.rerankLimitSpinBox.setValue(10)

        self.formLayout.setWidget(5, QFormLayout.ItemRole.FieldRole, self.rerankLimitSpinBox)

        self.videoFpsLabel = QLabel(SearchSettings)
        self.videoFpsLabel.setObjectName(u"videoFpsLabel")

        self.formLayout.setWidget(6, QFormLayout.ItemRole.LabelRole, self.videoFpsLabel)

        self.videoFpsComboBox = QComboBox(SearchSettings)
        self.videoFpsComboBox.addItem("")
        self.videoFpsComboBox.addItem("")
        self.videoFpsComboBox.setObjectName(u"videoFpsComboBox")

        self.formLayout.setWidget(6, QFormLayout.ItemRole.FieldRole, self.videoFpsComboBox)


        self.verticalLayout.addLayout(self.formLayout)

        self.modelNoteLabel = QLabel(SearchSettings)
        self.modelNoteLabel.setObjectName(u"modelNoteLabel")
        self.modelNoteLabel.setWordWrap(False)
        self.modelNoteLabel.setStyleSheet(u"background-color: #f1f6fb; color: #334155; border: 1px solid #d6e2ec; border-radius: 6px; padding: 10px;")

        self.verticalLayout.addWidget(self.modelNoteLabel)

        self.buttonBox = QDialogButtonBox(SearchSettings)
        self.buttonBox.setObjectName(u"buttonBox")
        self.buttonBox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel|QDialogButtonBox.StandardButton.Ok)

        self.verticalLayout.addWidget(self.buttonBox)


        self.retranslateUi(SearchSettings)

        QMetaObject.connectSlotsByName(SearchSettings)
    # setupUi

    def retranslateUi(self, SearchSettings):
        SearchSettings.setWindowTitle(QCoreApplication.translate("SearchSettings", u"Search Settings", None))
        self.searchScopeLabel.setText(QCoreApplication.translate("SearchSettings", u"Search Scope", None))
        self.searchScopeComboBox.setItemText(0, QCoreApplication.translate("SearchSettings", u"Collection", None))
        self.searchScopeComboBox.setItemText(1, QCoreApplication.translate("SearchSettings", u"Video", None))

        self.resultLimitLabel.setText(QCoreApplication.translate("SearchSettings", u"Maximum Candidates", None))
        self.videoResolutionLabel.setText(QCoreApplication.translate("SearchSettings", u"Video Resolution", None))
        self.videoResolutionComboBox.setItemText(0, QCoreApplication.translate("SearchSettings", u"Model Default", None))
        self.videoResolutionComboBox.setItemText(1, QCoreApplication.translate("SearchSettings", u"512 px", None))
        self.videoResolutionComboBox.setItemText(2, QCoreApplication.translate("SearchSettings", u"640 px", None))
        self.videoResolutionComboBox.setItemText(3, QCoreApplication.translate("SearchSettings", u"768 px", None))
        self.videoResolutionComboBox.setItemText(4, QCoreApplication.translate("SearchSettings", u"800 px", None))
        self.videoResolutionComboBox.setItemText(5, QCoreApplication.translate("SearchSettings", u"960 px", None))
        self.videoResolutionComboBox.setItemText(6, QCoreApplication.translate("SearchSettings", u"1152 px", None))
        self.videoResolutionComboBox.setItemText(7, QCoreApplication.translate("SearchSettings", u"1280 px", None))

        self.thinkingLabel.setText(QCoreApplication.translate("SearchSettings", u"Thinking Mode", None))
        self.thinkingCheckBox.setText(QCoreApplication.translate("SearchSettings", u"Enable", None))
        self.rerankingLabel.setText(QCoreApplication.translate("SearchSettings", u"Deep Reranking", None))
        self.rerankingCheckBox.setText(QCoreApplication.translate("SearchSettings", u"Enable", None))
        self.rerankLimitLabel.setText(QCoreApplication.translate("SearchSettings", u"Rerank Candidates", None))
        self.videoFpsLabel.setText(QCoreApplication.translate("SearchSettings", u"Video Frame Rate", None))
        self.videoFpsComboBox.setItemText(0, QCoreApplication.translate("SearchSettings", u"1 FPS", None))
        self.videoFpsComboBox.setItemText(1, QCoreApplication.translate("SearchSettings", u"2 FPS", None))

        self.modelNoteLabel.setText(QCoreApplication.translate("SearchSettings", u"\u2022 Scope: Search the current video or entire collection.\n"
"\u2022 Candidates: Limit results; rerank candidates set the search pool.\n"
"\u2022 Deep reranking and thinking may improve results but take longer.\n"
"\u2022 Fewer clips, lower FPS or resolution can reduce response time and memory usage.", None))
    # retranslateUi

