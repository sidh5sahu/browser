"""
bookmark_manager.py - Persistent bookmarks stored in a local JSON file.
"""

import os
import json
from datetime import datetime

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
                             QListWidget, QListWidgetItem, QPushButton, QLabel)
from PyQt6.QtCore import Qt


BOOKMARK_DIR = os.path.join(os.path.expanduser("~"), ".notrace")
BOOKMARK_FILE = os.path.join(BOOKMARK_DIR, "bookmarks.json")


class BookmarkManager:
    """Read / write bookmarks to a JSON file."""

    def __init__(self):
        os.makedirs(BOOKMARK_DIR, exist_ok=True)
        self._entries = self._load()

    def _load(self):
        if os.path.exists(BOOKMARK_FILE):
            try:
                with open(BOOKMARK_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save(self):
        with open(BOOKMARK_FILE, "w", encoding="utf-8") as f:
            json.dump(self._entries, f, ensure_ascii=False, indent=2)

    def add_bookmark(self, url: str, title: str):
        # Don't duplicate
        for entry in self._entries:
            if entry["url"] == url:
                return
        self._entries.insert(0, {
            "url": url,
            "title": title or url,
            "added": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        self._save()

    def remove_bookmark(self, url: str):
        self._entries = [e for e in self._entries if e["url"] != url]
        self._save()

    def is_bookmarked(self, url: str) -> bool:
        return any(e["url"] == url for e in self._entries)

    def get_bookmarks(self):
        return list(self._entries)


class BookmarkDialog(QDialog):
    """Dialog to view, search, and open bookmarks."""

    def __init__(self, bookmark_manager: BookmarkManager, parent=None):
        super().__init__(parent)
        self.bookmark_manager = bookmark_manager
        self.selected_url = None

        self.setWindowTitle("Bookmarks")
        self.resize(600, 450)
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
        """)

        layout = QVBoxLayout(self)

        # Search
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍 Search bookmarks…")
        self.search_box.textChanged.connect(self._filter)
        layout.addWidget(self.search_box)

        # List
        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_item_activated)
        layout.addWidget(self.list_widget, stretch=1)

        # Buttons
        btn_row = QHBoxLayout()
        self.count_label = QLabel("")
        btn_row.addWidget(self.count_label)
        btn_row.addStretch()

        del_btn = QPushButton("🗑 Remove Selected")
        del_btn.setStyleSheet("QPushButton { background: #f38ba8; color: #1e1e2e; font-weight: bold; } QPushButton:hover { background: #eba0ac; }")
        del_btn.clicked.connect(self._remove_selected)
        btn_row.addWidget(del_btn)

        open_btn = QPushButton("Open Selected")
        open_btn.setStyleSheet("QPushButton { background: #a6e3a1; color: #1e1e2e; font-weight: bold; } QPushButton:hover { background: #94e2d5; }")
        open_btn.clicked.connect(self._open_selected)
        btn_row.addWidget(open_btn)

        layout.addLayout(btn_row)
        self._populate()

    def _populate(self):
        self.list_widget.clear()
        entries = self.bookmark_manager.get_bookmarks()
        for entry in entries:
            text = f"{entry['title']}\n{entry['url']}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, entry["url"])
            self.list_widget.addItem(item)
        self.count_label.setText(f"{len(entries)} bookmarks")

    def _filter(self, text):
        text = text.lower()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            item.setHidden(text not in item.text().lower())

    def _on_item_activated(self, item):
        self.selected_url = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def _open_selected(self):
        item = self.list_widget.currentItem()
        if item:
            self.selected_url = item.data(Qt.ItemDataRole.UserRole)
            self.accept()

    def _remove_selected(self):
        item = self.list_widget.currentItem()
        if item:
            url = item.data(Qt.ItemDataRole.UserRole)
            self.bookmark_manager.remove_bookmark(url)
            self._populate()
