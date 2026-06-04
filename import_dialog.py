"""
import_dialog.py - GUI dialogs for importing history and passwords from other browsers,
                   and for displaying a saved-passwords vault (in-memory only).
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QTableWidget, QTableWidgetItem,
                             QHeaderView, QTabWidget, QWidget, QCheckBox,
                             QMessageBox, QProgressBar, QGroupBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from browser_import import get_all_history, get_all_passwords


# ──────────────────────────────────────────────────
# Worker thread so the UI doesn't freeze
# ──────────────────────────────────────────────────
class ImportWorker(QThread):
    finished = pyqtSignal(list, list)   # history, passwords

    def __init__(self, import_history=True, import_passwords=True):
        super().__init__()
        self.import_history = import_history
        self.import_passwords = import_passwords

    def run(self):
        history = get_all_history() if self.import_history else []
        passwords = get_all_passwords() if self.import_passwords else []
        self.finished.emit(history, passwords)


# ──────────────────────────────────────────────────
# Import Dialog
# ──────────────────────────────────────────────────
class ImportDialog(QDialog):
    """Dialog that imports and displays history & passwords from Chrome, Edge, Firefox."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import from Other Browsers")
        self.setMinimumSize(900, 600)
        self.history_data = []
        self.password_data = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Options
        opts = QHBoxLayout()
        self.cb_history = QCheckBox("Import History")
        self.cb_history.setChecked(True)
        self.cb_passwords = QCheckBox("Import Saved Passwords")
        self.cb_passwords.setChecked(True)
        opts.addWidget(self.cb_history)
        opts.addWidget(self.cb_passwords)
        opts.addStretch()

        self.import_btn = QPushButton("🔍  Scan & Import")
        self.import_btn.setStyleSheet("""
            QPushButton {
                background: #2563eb; color: white; border: none;
                border-radius: 6px; padding: 8px 20px;
                font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background: #1d4ed8; }
        """)
        self.import_btn.clicked.connect(self._start_import)
        opts.addWidget(self.import_btn)
        layout.addLayout(opts)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)   # indeterminate
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # Tabs for history / passwords
        self.result_tabs = QTabWidget()

        # -- History tab --
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(4)
        self.history_table.setHorizontalHeaderLabels(["Browser", "Title", "URL", "Visited"])
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.doubleClicked.connect(self._on_history_double_click)
        self.result_tabs.addTab(self.history_table, "History")

        # -- Passwords tab --
        self.password_table = QTableWidget()
        self.password_table.setColumnCount(4)
        self.password_table.setHorizontalHeaderLabels(["Browser", "Website", "Username", "Password"])
        self.password_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.password_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.password_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.result_tabs.addTab(self.password_table, "Saved Passwords")

        layout.addWidget(self.result_tabs, stretch=1)

        # Bottom info
        self.status_lbl = QLabel("Click 'Scan & Import' to read data from installed browsers.")
        self.status_lbl.setStyleSheet("color:#888; font-size:12px; padding: 4px;")
        layout.addWidget(self.status_lbl)

    def _start_import(self):
        self.import_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.status_lbl.setText("Scanning browser databases…")

        self.worker = ImportWorker(
            import_history=self.cb_history.isChecked(),
            import_passwords=self.cb_passwords.isChecked(),
        )
        self.worker.finished.connect(self._import_finished)
        self.worker.start()

    def _import_finished(self, history, passwords):
        self.progress.setVisible(False)
        self.import_btn.setEnabled(True)
        self.history_data = history
        self.password_data = passwords

        # Fill history table
        self.history_table.setRowCount(len(history))
        for row, item in enumerate(history):
            self.history_table.setItem(row, 0, QTableWidgetItem(item["browser"]))
            self.history_table.setItem(row, 1, QTableWidgetItem(item["title"]))
            self.history_table.setItem(row, 2, QTableWidgetItem(item["url"]))
            self.history_table.setItem(row, 3, QTableWidgetItem(item["visit_time"]))

        # Fill password table
        self.password_table.setRowCount(len(passwords))
        for row, item in enumerate(passwords):
            self.password_table.setItem(row, 0, QTableWidgetItem(item["browser"]))
            self.password_table.setItem(row, 1, QTableWidgetItem(item["url"]))
            self.password_table.setItem(row, 2, QTableWidgetItem(item["username"]))
            # Mask password by default
            pw_item = QTableWidgetItem("••••••••")
            pw_item.setData(Qt.ItemDataRole.UserRole, item["password"])
            self.password_table.setItem(row, 3, pw_item)

        total = len(history) + len(passwords)
        self.status_lbl.setText(
            f"Imported {len(history)} history entries and {len(passwords)} saved passwords. "
            f"Double-click a history row to open it."
        )

    def _on_history_double_click(self, index):
        row = index.row()
        if row < len(self.history_data):
            url = self.history_data[row]["url"]
            # Signal back to the parent browser to open this URL
            parent = self.parent()
            if parent and hasattr(parent, "add_new_tab"):
                from PyQt6.QtCore import QUrl
                parent.add_new_tab(QUrl(url), self.history_data[row]["title"][:30])
                self.close()

    def get_selected_url(self):
        """Return the URL from the currently selected history row, if any."""
        rows = self.history_table.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self.history_data):
            return self.history_data[rows[0].row()]["url"]
        return None
