"""Dialog for creating a named video collection."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout


class NewCollectionDialog(QDialog):
    """Collect the name for a new collection."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Collection")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_input = QLineEdit(self)
        form.addRow("Collection name", self.name_input)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
