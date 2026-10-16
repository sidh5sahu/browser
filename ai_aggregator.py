from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, 
                             QPushButton, QGridLayout, QLabel, QCheckBox,
                             QComboBox, QScrollArea, QFrame, QSplitter,
                             QGroupBox)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtCore import QUrl, Qt, QTimer
from PyQt6 import sip
import urllib.parse


# ──────────────────────────────────────────────────────────────
# Master list of AI / LLM services the user can choose from
# ──────────────────────────────────────────────────────────────
ALL_ENGINES = [
    {"name": "ChatGPT",        "base": "https://chatgpt.com/?q={}",                    "checked": True},
    {"name": "Gemini",         "base": "https://gemini.google.com/app",                 "checked": True,  "inject": True},
    {"name": "Grok",           "base": "https://grok.com/",                             "checked": True,  "inject": True},
    {"name": "Perplexity",     "base": "https://www.perplexity.ai/search?q={}",         "checked": True},
    {"name": "Claude",         "base": "https://claude.ai/new",                         "checked": True,  "inject": True},
    {"name": "DuckDuckGo AI",  "base": "https://duckduckgo.com/?q={}&ia=chat",          "checked": False},
    {"name": "Phind",          "base": "https://www.phind.com/search?q={}",             "checked": False},
    {"name": "You.com",        "base": "https://you.com/search?q={}&tbm=youchat",       "checked": False},
    {"name": "DeepSeek",       "base": "https://chat.deepseek.com/",                    "checked": False, "inject": True},
    {"name": "Microsoft Copilot", "base": "https://copilot.microsoft.com/?q={}",        "checked": False},
    {"name": "Mistral (Le Chat)",  "base": "https://chat.mistral.ai/chat",              "checked": False, "inject": True},
    {"name": "HuggingChat",    "base": "https://huggingface.co/chat/",                  "checked": False, "inject": True},
    {"name": "Poe",            "base": "https://poe.com/",                              "checked": False, "inject": True},
]

# JavaScript to find a chat input and type the query into it
INJECT_JS = """
(function() {
    var query = decodeURIComponent("%s");
    // Try common selectors for chat input fields
    var selectors = [
        'textarea[placeholder]',
        'div[contenteditable="true"]',
        'textarea',
        'input[type="text"]',
        '[role="textbox"]',
        '.ProseMirror',
    ];
    for (var i = 0; i < selectors.length; i++) {
        var el = document.querySelector(selectors[i]);
        if (el) {
            if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
                el.focus();
                el.value = query;
                el.dispatchEvent(new Event('input', {bubbles: true}));
            } else {
                el.focus();
                el.textContent = query;
                el.dispatchEvent(new Event('input', {bubbles: true}));
            }
            return true;
        }
    }
    return false;
})();
"""

# Layout presets  (name → columns)
LAYOUT_OPTIONS = {
    "1 Window":  1,
    "2 Side-by-Side": 2,
    "3 Columns": 3,
    "2×2 Grid":  2,   # 2 cols, rows auto
    "3×2 Grid":  3,   # 3 cols, rows auto
}


class AIAggregatorWidget(QWidget):
    """Aggregator tab: pick LLMs from a sidebar list, choose a layout,
    type one query, and see answers side-by-side."""

    def __init__(self, profile=None, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.active_views = []       # list of (engine_dict, QWebEngineView)
        self.checkboxes = []         # list of (engine_dict, QCheckBox)
        self._pending_query = ""     # query to inject after page loads
        self._query_version = 0
        self._build_ui()

    # ── UI Construction ────────────────────────────────────────
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        # ─── LEFT SIDEBAR: LLM picker + layout chooser ───────
        sidebar = QVBoxLayout()
        sidebar.setContentsMargins(8, 8, 4, 8)

        # Layout selector
        lbl_layout = QLabel("Layout")
        lbl_layout.setStyleSheet("font-weight:bold; font-size:13px;")
        sidebar.addWidget(lbl_layout)

        self.layout_combo = QComboBox()
        self.layout_combo.addItems(list(LAYOUT_OPTIONS.keys()))
        self.layout_combo.setCurrentText("2×2 Grid")
        sidebar.addWidget(self.layout_combo)

        sidebar.addSpacing(10)

        # LLM checkboxes
        lbl_llm = QLabel("Choose AI / LLMs")
        lbl_llm.setStyleSheet("font-weight:bold; font-size:13px;")
        sidebar.addWidget(lbl_llm)

        # Quick select buttons
        sel_row = QHBoxLayout()
        sel_all = QPushButton("All")
        sel_all.setFixedWidth(50)
        sel_all.clicked.connect(lambda: self._toggle_all(True))
        sel_none = QPushButton("None")
        sel_none.setFixedWidth(50)
        sel_none.clicked.connect(lambda: self._toggle_all(False))
        sel_row.addWidget(sel_all)
        sel_row.addWidget(sel_none)
        sel_row.addStretch()
        sidebar.addLayout(sel_row)

        # Scrollable checkbox list
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFixedWidth(200)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(4, 4, 4, 4)

        for engine in ALL_ENGINES:
            cb = QCheckBox(engine["name"])
            cb.setChecked(engine["checked"])
            scroll_layout.addWidget(cb)
            self.checkboxes.append((engine, cb))

        scroll_layout.addStretch()
        scroll_area.setWidget(scroll_content)
        sidebar.addWidget(scroll_area)

        sidebar.addSpacing(10)

        # Apply / Refresh button
        apply_btn = QPushButton("▶  Load Selected")
        apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
        """)
        apply_btn.clicked.connect(self._rebuild_grid)
        sidebar.addWidget(apply_btn)

        sidebar.addStretch()

        # Wrap sidebar in a frame
        sidebar_frame = QFrame()
        sidebar_frame.setFixedWidth(220)
        sidebar_frame.setLayout(sidebar)
        sidebar_frame.setStyleSheet("""
            QFrame {
                background-color: #1e1e2e;
                border-right: 1px solid #333;
            }
            QLabel { color: #cdd6f4; }
            QCheckBox { color: #cdd6f4; spacing: 6px; padding: 3px 0; }
            QComboBox {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 4px; padding: 4px;
            }
        """)
        root.addWidget(sidebar_frame)

        # ─── RIGHT AREA: search bar + grid of webviews ───────
        right = QVBoxLayout()
        right.setContentsMargins(4, 8, 8, 8)

        # Search bar
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type your question and press Enter or Ask…")
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: #181825; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 8px 12px; font-size: 14px;
            }
        """)
        self.search_input.returnPressed.connect(self.perform_search)

        ask_btn = QPushButton("Ask")
        ask_btn.setStyleSheet("""
            QPushButton {
                background-color: #a6e3a1; color: #1e1e2e;
                border: none; border-radius: 6px;
                padding: 8px 18px; font-weight: bold; font-size: 14px;
            }
            QPushButton:hover { background-color: #94e2d5; }
        """)
        ask_btn.clicked.connect(self.perform_search)

        search_row.addWidget(self.search_input)
        search_row.addWidget(ask_btn)
        right.addLayout(search_row)

        # Grid container (will be rebuilt dynamically)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 4, 0, 0)
        self.grid_layout.setSpacing(4)
        right.addWidget(self.grid_container, stretch=1)

        right_widget = QWidget()
        right_widget.setLayout(right)
        root.addWidget(right_widget, stretch=1)

        # Build initial grid with default-checked engines
        self._rebuild_grid()

    # ── Helpers ─────────────────────────────────────────────────
    def _toggle_all(self, state: bool):
        for _, cb in self.checkboxes:
            cb.setChecked(state)

    def _rebuild_grid(self):
        """Tear down old webviews and create fresh ones for the selected LLMs."""
        # Clear existing views
        for _, view in self.active_views:
            view.setParent(None)
            view.deleteLater()
        self.active_views.clear()

        # Remove residual grid items
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        # Determine selected engines
        selected = [eng for eng, cb in self.checkboxes if cb.isChecked()]
        if not selected:
            lbl = QLabel("← Select at least one AI from the sidebar")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color:#888; font-size:16px;")
            self.grid_layout.addWidget(lbl, 0, 0)
            return

        # Determine columns from layout preset
        layout_name = self.layout_combo.currentText()
        cols = LAYOUT_OPTIONS.get(layout_name, 2)

        row, col = 0, 0
        for engine in selected:
            # Container with label + webview
            container = QFrame()
            container.setStyleSheet("""
                QFrame {
                    border: 1px solid #45475a;
                    border-radius: 6px;
                    background: #181825;
                }
            """)
            c_layout = QVBoxLayout(container)
            c_layout.setContentsMargins(2, 2, 2, 2)
            c_layout.setSpacing(0)

            title = QLabel(engine["name"])
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            title.setStyleSheet("""
                color: #f5c2e7; font-weight: bold;
                font-size: 12px; padding: 3px;
                background: #313244; border-radius: 4px;
            """)
            c_layout.addWidget(title)

            view = QWebEngineView()
            if self.profile:
                page = QWebEnginePage(self.profile, view)
                view.setPage(page)
            if engine.get('inject'):
                view.loadFinished.connect(lambda ok, v=view:
                    self._inject_query(v, self._pending_query, self._query_version)
                    if ok and self._pending_query else None)
            c_layout.addWidget(view, stretch=1)

            self.grid_layout.addWidget(container, row, col)
            self.active_views.append((engine, view))

            col += 1
            if col >= cols:
                col = 0
                row += 1

    def perform_search(self):
        query = self.search_input.text().strip()
        if not query:
            return

        self._pending_query = query
        self._query_version += 1
        encoded = urllib.parse.quote(query)

        for engine, view in self.active_views:
            url_template = engine["base"]
            if "{}" in url_template:
                # Engine supports URL-based query
                url_str = url_template.format(encoded)
                view.setUrl(QUrl(url_str))
            else:
                # Load homepage, then inject query via JS after page loads
                target = QUrl(url_template)
                if view.url().host() == target.host() and not view.page().isLoading():
                    self._inject_query(view, query, self._query_version)
                else:
                    view.setUrl(target)

    def _inject_query(self, view, query, version):
        """Inject the query into the chat input of the loaded page."""
        safe_query = urllib.parse.quote(query)
        js = INJECT_JS % safe_query

        # Try injection after a short delay to let SPA frameworks render
        def try_inject():
            if not sip.isdeleted(view) and version == self._query_version:
                view.page().runJavaScript(js)

        # Try at 1s, 2s, and 3s to handle slow-loading SPAs
        QTimer.singleShot(1000, try_inject)
        QTimer.singleShot(2000, try_inject)
        QTimer.singleShot(3500, try_inject)
