"""
split_view.py - A single-tab widget that holds multiple browser views side-by-side.
The user can add / remove panes and navigate independently in each one.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                             QPushButton, QSplitter, QLabel, QToolBar, QFrame)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtCore import QUrl, Qt
import urllib.parse


class SplitPane(QFrame):
    """One pane inside the split-view: its own URL bar + webview."""

    def __init__(self, profile, start_url="https://duckduckgo.com", parent=None):
        super().__init__(parent)
        self.profile = profile
        self.setStyleSheet("QFrame { border: 1px solid #45475a; border-radius: 4px; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        # Mini navigation row
        nav = QHBoxLayout()
        nav.setSpacing(4)

        back_btn = QPushButton("◀")
        back_btn.setFixedSize(28, 28)
        fwd_btn = QPushButton("▶")
        fwd_btn.setFixedSize(28, 28)
        reload_btn = QPushButton("↻")
        reload_btn.setFixedSize(28, 28)

        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("Enter URL…")
        self.url_bar.setStyleSheet("""
            QLineEdit {
                background: #181825; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 4px;
                padding: 3px 6px; font-size: 12px;
            }
        """)

        nav.addWidget(back_btn)
        nav.addWidget(fwd_btn)
        nav.addWidget(reload_btn)
        nav.addWidget(self.url_bar)
        layout.addLayout(nav)

        # WebView
        self.browser = QWebEngineView()
        page = QWebEnginePage(self.profile, self.browser)
        self.browser.setPage(page)
        self.browser.setUrl(QUrl(start_url))
        layout.addWidget(self.browser, stretch=1)

        # Connections
        back_btn.clicked.connect(self.browser.back)
        fwd_btn.clicked.connect(self.browser.forward)
        reload_btn.clicked.connect(self.browser.reload)
        self.url_bar.returnPressed.connect(self._navigate)
        self.browser.urlChanged.connect(
            lambda u: self.url_bar.setText(u.toString())
        )

    def _navigate(self):
        url = self.url_bar.text()
        if not url.startswith("http"):
            if " " in url or "." not in url:
                url = "https://duckduckgo.com/?q=" + urllib.parse.quote(url)
            else:
                url = "https://" + url
        self.browser.setUrl(QUrl(url))


class SplitViewWidget(QWidget):
    """A single tab holding a QSplitter with multiple SplitPanes."""

    def __init__(self, profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.panes = []

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)

        # Toolbar
        toolbar = QHBoxLayout()
        add_btn = QPushButton("+ Add Pane")
        add_btn.setStyleSheet("""
            QPushButton {
                background: #a6e3a1; color: #1e1e2e;
                border: none; border-radius: 5px;
                padding: 6px 14px; font-weight: bold;
            }
            QPushButton:hover { background: #94e2d5; }
        """)
        add_btn.clicked.connect(self.add_pane)

        remove_btn = QPushButton("– Remove Last")
        remove_btn.setStyleSheet("""
            QPushButton {
                background: #f38ba8; color: #1e1e2e;
                border: none; border-radius: 5px;
                padding: 6px 14px; font-weight: bold;
            }
            QPushButton:hover { background: #eba0ac; }
        """)
        remove_btn.clicked.connect(self.remove_pane)

        hor_btn = QPushButton("Horizontal ↔")
        hor_btn.clicked.connect(lambda: self.splitter.setOrientation(Qt.Orientation.Horizontal))
        ver_btn = QPushButton("Vertical ↕")
        ver_btn.clicked.connect(lambda: self.splitter.setOrientation(Qt.Orientation.Vertical))

        toolbar.addWidget(add_btn)
        toolbar.addWidget(remove_btn)
        toolbar.addSpacing(20)
        toolbar.addWidget(hor_btn)
        toolbar.addWidget(ver_btn)
        toolbar.addStretch()
        root.addLayout(toolbar)

        # Splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter, stretch=1)

        # Start with 2 panes
        self.add_pane()
        self.add_pane()

    def add_pane(self):
        pane = SplitPane(self.profile)
        self.splitter.addWidget(pane)
        self.panes.append(pane)

    def remove_pane(self):
        if len(self.panes) > 1:
            pane = self.panes.pop()
            pane.setParent(None)
            pane.deleteLater()
