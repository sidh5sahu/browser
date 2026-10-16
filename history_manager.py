"""
history_manager.py - Persistent browser history using a local JSON file.
"""

import os
import json
from datetime import datetime

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
                             QListWidget, QListWidgetItem, QPushButton, QLabel)
from PyQt6.QtCore import Qt, QUrl, QTimer


HISTORY_DIR = os.path.join(os.path.expanduser("~"), ".notrace")
HISTORY_FILE = os.path.join(HISTORY_DIR, "history.json")


class HistoryManager:
    """Read / write browsing history to a JSON file."""

    def __init__(self):
        os.makedirs(HISTORY_DIR, exist_ok=True)
        self._entries = self._load()
        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save)

    # ── persistence ────────────────────────────────────────────
    def _load(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save(self):
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self._entries, f, ensure_ascii=False, indent=2)

    # ── public API ─────────────────────────────────────────────
    def add_entry(self, url: str, title: str):
        """Record a page visit."""
        if not url or url in ("about:blank", ""):
            return
        entry = {
            "url": url,
            "title": title or url,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._entries.insert(0, entry)          # newest first
        # keep max 5000 entries
        if len(self._entries) > 5000:
            self._entries = self._entries[:5000]
        # Batch rapid navigations instead of rewriting the full file per load.
        self._save_timer.start(750)

    def flush(self):
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save()

    def get_history(self):
        return list(self._entries)

    def clear_history(self):
        self._save_timer.stop()
        self._entries.clear()
        self._save()


class HistoryDialog(QDialog):
    """Modal dialog that shows browsing history with search and click-to-open."""

    def __init__(self, history_manager: HistoryManager, parent=None):
        super().__init__(parent)
        self.history_manager = history_manager
        self.selected_url = None

        self.setWindowTitle("Browsing History")
        self.resize(650, 500)
        self.setStyleSheet("""
            QDialog { background: #1e1e2e; color: #cdd6f4; }
            QLineEdit {
                background: #181825; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 8px 12px; font-size: 13px;
            }
            QListWidget {
                background: #181825; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                font-size: 13px; padding: 4px;
            }
            QListWidget::item { padding: 6px 4px; border-bottom: 1px solid #313244; }
            QListWidget::item:hover { background: #313244; }
            QListWidget::item:selected { background: #45475a; }
            QPushButton {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 6px 14px; font-size: 13px;
            }
            QPushButton:hover { background: #45475a; }
            QLabel { color: #cdd6f4; font-size: 13px; }
        """)

        layout = QVBoxLayout(self)

        # Search bar
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍 Search history…")
        self.search_box.textChanged.connect(self._filter)
        layout.addWidget(self.search_box)

        # History list
        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_item_activated)
        layout.addWidget(self.list_widget, stretch=1)

        # Bottom buttons
        btn_row = QHBoxLayout()
        self.count_label = QLabel("")
        btn_row.addWidget(self.count_label)
        btn_row.addStretch()

        clear_btn = QPushButton("🗑  Clear History")
        clear_btn.setStyleSheet("""
            QPushButton { background: #f38ba8; color: #1e1e2e; font-weight: bold; }
            QPushButton:hover { background: #eba0ac; }
        """)
        clear_btn.clicked.connect(self._clear_history)
        btn_row.addWidget(clear_btn)

        open_btn = QPushButton("Open Selected")
        open_btn.setStyleSheet("""
            QPushButton { background: #a6e3a1; color: #1e1e2e; font-weight: bold; }
            QPushButton:hover { background: #94e2d5; }
        """)
        open_btn.clicked.connect(self._open_selected)
        btn_row.addWidget(open_btn)

        layout.addLayout(btn_row)

        self._populate()

    def _populate(self):
        self.list_widget.clear()
        entries = self.history_manager.get_history()
        for entry in entries:
            text = f"{entry['timestamp']}   {entry['title']}\n{entry['url']}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, entry["url"])
            self.list_widget.addItem(item)
        self.count_label.setText(f"{len(entries)} entries")

    def _filter(self, text):
        text = text.lower()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            visible = text in item.text().lower()
            item.setHidden(not visible)

    def _on_item_activated(self, item):
        self.selected_url = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def _open_selected(self):
        item = self.list_widget.currentItem()
        if item:
            self.selected_url = item.data(Qt.ItemDataRole.UserRole)
            self.accept()

    def _clear_history(self):
        self.history_manager.clear_history()
        self._populate()
