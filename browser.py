import sys
import urllib.parse
from PyQt6.QtCore import QUrl, QSize, Qt, QTimer
from PyQt6.QtWidgets import (QMainWindow, QToolBar, QLineEdit, QTabWidget,
                             QVBoxLayout, QWidget, QPushButton, QComboBox,
                             QLabel, QMenu, QMessageBox)
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from interceptor import TrackingInterceptor
from ai_aggregator import AIAggregatorWidget
from split_view import SplitViewWidget
from import_dialog import ImportDialog
from history_manager import HistoryManager, HistoryDialog
from bookmark_manager import BookmarkManager, BookmarkDialog
from privacy_dashboard import PrivacyDashboard
from privacy_manager import get_anti_fingerprint_js
from dns_settings import DNSSettingsDialog

# ── Search engine presets ──────────────────────────────────────
SEARCH_ENGINES = {
    "Google":     "https://www.google.com/search?q={}",
    "DuckDuckGo": "https://duckduckgo.com/?q={}",
    "Bing":       "https://www.bing.com/search?q={}",
    "Yahoo":      "https://search.yahoo.com/search?p={}",
    "Brave":      "https://search.brave.com/search?q={}",
}

ENGINE_HOME = {
    "Google":     "https://www.google.com",
    "DuckDuckGo": "https://duckduckgo.com",
    "Bing":       "https://www.bing.com",
    "Yahoo":      "https://search.yahoo.com",
    "Brave":      "https://search.brave.com",
}

# Pages to preload in the background for instant access
PRELOAD_URLS = [
    "https://www.google.com",
    "https://grok.com/",
    "https://chatgpt.com/",
]


class NoTracePage(QWebEnginePage):
    """Custom page that handles createWindow for right-click 'Open in New Tab/Window'."""

    def __init__(self, profile, parent=None, browser_app=None):
        super().__init__(profile, parent)
        self.browser_app = browser_app

    def createWindow(self, window_type):
        """Called when a page wants to open a new tab/window (right-click, target=_blank, etc.)."""
        if self.browser_app is None:
            return None
        # Create a new tab with a blank page
        new_browser = QWebEngineView()
        new_page = NoTracePage(self.profile(), new_browser, browser_app=self.browser_app)
        new_browser.setPage(new_page)

        i = self.browser_app.tabs.addTab(new_browser, "New Tab")
        self.browser_app.tabs.setCurrentIndex(i)

        new_browser.urlChanged.connect(
            lambda qurl, b=new_browser: self.browser_app.update_url_bar(qurl, b)
        )
        new_browser.loadFinished.connect(
            lambda _, b=new_browser: self.browser_app._on_page_loaded(b)
        )

        return new_page


class BrowserApp(QMainWindow):
    def __init__(self, profile):
        super().__init__()
        self.profile = profile
        self.history_manager = HistoryManager()
        self.bookmark_manager = BookmarkManager()
        self.preloaded_pages = {}  # url -> QWebEnginePage (background cache)

        # Set up Interceptor for ad/tracking blocking
        self.interceptor = TrackingInterceptor()
        self.profile.setUrlRequestInterceptor(self.interceptor)

        self.setWindowTitle("NoTrace")
        self.resize(1300, 850)

        # ── Tabs ──
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.setCentralWidget(self.tabs)

        # ── "+" button on tab bar (right side, after close buttons) ──
        from PyQt6.QtWidgets import QToolButton
        add_tab_btn = QToolButton()
        add_tab_btn.setText("+")
        add_tab_btn.setFixedSize(30, 26)
        add_tab_btn.setToolTip("New Tab")
        add_tab_btn.setStyleSheet("""
            QToolButton {
                background: #313244; color: #a6e3a1;
                border: 1px solid #45475a; border-radius: 6px;
                font-size: 16px; font-weight: bold;
                margin: 2px;
            }
            QToolButton:hover { background: #45475a; color: #f5c2e7; }
        """)
        add_tab_btn.clicked.connect(lambda: self.add_new_tab(QUrl(self._home_url()), "New Tab"))
        self.tabs.setCornerWidget(add_tab_btn, Qt.Corner.TopRightCorner)

        # ── Navigation Bar ──
        self.nav_bar = QToolBar("Navigation")
        self.nav_bar.setIconSize(QSize(16, 16))
        self.nav_bar.setMovable(False)
        self.addToolBar(self.nav_bar)

        # Standard styled nav button helper
        NAV_BTN_STYLE = """
            QPushButton {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 8px;
                font-size: 14px; font-weight: bold;
                padding: 4px;
                min-width: 32px; min-height: 28px;
            }
            QPushButton:hover { background: #45475a; color: #f5c2e7; }
            QPushButton:pressed { background: #585b70; }
        """

        back_btn = QPushButton("◀")
        back_btn.setToolTip("Back")
        back_btn.setStyleSheet(NAV_BTN_STYLE)
        back_btn.setFixedSize(36, 30)
        back_btn.clicked.connect(lambda: self.current_browser().back() if self.current_browser() else None)
        self.nav_bar.addWidget(back_btn)

        forward_btn = QPushButton("▶")
        forward_btn.setToolTip("Forward")
        forward_btn.setStyleSheet(NAV_BTN_STYLE)
        forward_btn.setFixedSize(36, 30)
        forward_btn.clicked.connect(lambda: self.current_browser().forward() if self.current_browser() else None)
        self.nav_bar.addWidget(forward_btn)

        reload_btn = QPushButton("↻")
        reload_btn.setToolTip("Refresh")
        reload_btn.setStyleSheet(NAV_BTN_STYLE)
        reload_btn.setFixedSize(36, 30)
        reload_btn.clicked.connect(lambda: self.current_browser().reload() if self.current_browser() else None)
        self.nav_bar.addWidget(reload_btn)

        # URL bar
        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("Search or enter URL…")
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        self.nav_bar.addWidget(self.url_bar)

        # ── Bookmark button (⭐) ──
        self.bookmark_btn = QPushButton("☆")
        self.bookmark_btn.setToolTip("Bookmark this page")
        self.bookmark_btn.setFixedSize(32, 32)
        self.bookmark_btn.setStyleSheet("""
            QPushButton {
                background: transparent; color: #cdd6f4;
                border: none; font-size: 20px;
            }
            QPushButton:hover { color: #f9e2af; }
        """)
        self.bookmark_btn.clicked.connect(self.toggle_bookmark)
        self.nav_bar.addWidget(self.bookmark_btn)

        # ── Shield / Privacy button (🛡️) ──
        self.shield_btn = QPushButton("🛡️ 0")
        self.shield_btn.setToolTip("Privacy Dashboard — click to view")
        self.shield_btn.setFixedSize(60, 32)
        self.shield_btn.setStyleSheet("""
            QPushButton {
                background: #313244; color: #a6e3a1;
                border: 1px solid #45475a; border-radius: 8px;
                font-size: 13px; font-weight: bold;
                padding: 2px 6px;
            }
            QPushButton:hover { background: #45475a; color: #f5c2e7; }
        """)
        self.shield_btn.clicked.connect(self.open_privacy_dashboard)
        self.nav_bar.addWidget(self.shield_btn)

        # ── Timer to update shield badge count ──
        self._shield_timer = QTimer(self)
        self._shield_timer.timeout.connect(self._update_shield_badge)
        self._shield_timer.start(2000)  # refresh every 2 seconds

        # ── Search engine selector ──
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(list(SEARCH_ENGINES.keys()))
        self.engine_combo.setCurrentText("Google")
        self.engine_combo.setToolTip("Default search engine")
        self.engine_combo.setStyleSheet("""
            QComboBox {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 4px;
                padding: 4px 8px; font-size: 12px; min-width: 90px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background: #313244; color: #cdd6f4;
                selection-background-color: #45475a;
            }
        """)
        self.nav_bar.addWidget(self.engine_combo)

        # ── Settings menu button (⚙) ──
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setToolTip("Settings & Tools")
        self.settings_btn.setFixedSize(36, 32)
        self.settings_btn.setStyleSheet("""
            QPushButton {
                background: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                font-size: 18px;
            }
            QPushButton:hover { background: #45475a; color: #f5c2e7; }
        """)

        self.settings_menu = QMenu(self)
        self.settings_menu.setStyleSheet("""
            QMenu {
                background: #1e1e2e; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 6px; font-size: 13px;
            }
            QMenu::item { padding: 8px 20px; border-radius: 4px; }
            QMenu::item:selected { background: #45475a; }
            QMenu::separator { height: 1px; background: #313244; margin: 4px 8px; }
        """)

        self.settings_menu.addAction("🤖  AI Hub", self.add_ai_hub_tab)
        self.settings_menu.addAction("🪟  Split View", self.add_split_tab)
        self.settings_menu.addSeparator()
        self.settings_menu.addAction("⭐  Bookmarks", self.open_bookmark_dialog)
        self.settings_menu.addAction("📜  History", self.open_history_dialog)
        self.settings_menu.addSeparator()
        self.settings_menu.addAction("📥  Import Data", self.open_import_dialog)
        self.settings_menu.addSeparator()
        self.settings_menu.addAction("🛡️  Privacy Dashboard", self.open_privacy_dashboard)
        self.settings_menu.addAction("🔒  DNS Settings", self.open_dns_settings)
        self.settings_menu.addAction("🧹  Clear Browsing Data", self.clear_browsing_data)

        self.settings_btn.setMenu(self.settings_menu)
        self.nav_bar.addWidget(self.settings_btn)

        # ── Initial Tab (just home page, no AI Hub auto-open) ──
        self.add_new_tab(QUrl(self._home_url()), "Home")

        # ── Background preloading ──
        self._start_preloading()

    # ── Background preloading ────────────────────────────────────
    def _start_preloading(self):
        """Preload frequently-used pages in background for instant access."""
        for url in PRELOAD_URLS:
            page = NoTracePage(self.profile, browser_app=self)
            page.setUrl(QUrl(url))
            self.preloaded_pages[url] = page
        print(f"Background preloading {len(PRELOAD_URLS)} pages…")

    def _get_preloaded_page(self, url_str):
        """Return a preloaded page if available, otherwise None."""
        return self.preloaded_pages.pop(url_str, None)

    # ── Search helpers ───────────────────────────────────────────
    def _search_url(self):
        engine = self.engine_combo.currentText()
        return SEARCH_ENGINES.get(engine, SEARCH_ENGINES["Google"])

    def _home_url(self):
        engine = self.engine_combo.currentText()
        return ENGINE_HOME.get(engine, ENGINE_HOME["Google"])

    # ── Bookmark helpers ─────────────────────────────────────────
    def toggle_bookmark(self):
        browser = self.current_browser()
        if not browser:
            return
        url = browser.url().toString()
        title = browser.page().title() or url
        if self.bookmark_manager.is_bookmarked(url):
            self.bookmark_manager.remove_bookmark(url)
        else:
            self.bookmark_manager.add_bookmark(url, title)
        self._update_bookmark_icon()

    def _update_bookmark_icon(self):
        browser = self.current_browser()
        if browser and self.bookmark_manager.is_bookmarked(browser.url().toString()):
            self.bookmark_btn.setText("★")
            self.bookmark_btn.setStyleSheet("""
                QPushButton {
                    background: transparent; color: #f9e2af;
                    border: none; font-size: 20px;
                }
                QPushButton:hover { color: #fab387; }
            """)
        else:
            self.bookmark_btn.setText("☆")
            self.bookmark_btn.setStyleSheet("""
                QPushButton {
                    background: transparent; color: #cdd6f4;
                    border: none; font-size: 20px;
                }
                QPushButton:hover { color: #f9e2af; }
            """)

    def open_bookmark_dialog(self):
        dlg = BookmarkDialog(self.bookmark_manager, parent=self)
        if dlg.exec() and dlg.selected_url:
            self.add_new_tab(QUrl(dlg.selected_url), "Loading…")

    # ── Tab helpers ──────────────────────────────────────────────
    def add_new_tab(self, qurl, label="Blank"):
        browser = QWebEngineView()
        url_str = qurl.toString()

        # Check for a preloaded page
        preloaded = self._get_preloaded_page(url_str)
        if preloaded:
            preloaded.setParent(browser)
            preloaded.browser_app = self  # wire up createWindow
            browser.setPage(preloaded)
        else:
            page = NoTracePage(self.profile, browser, browser_app=self)
            browser.setPage(page)
            browser.setUrl(qurl)

        i = self.tabs.addTab(browser, label)
        self.tabs.setCurrentIndex(i)

        browser.urlChanged.connect(lambda qurl, b=browser: self.update_url_bar(qurl, b))
        browser.loadFinished.connect(lambda _, b=browser: self._on_page_loaded(b))

    def _on_page_loaded(self, browser):
        idx = self.tabs.indexOf(browser)
        title = (browser.page().title() or "New Tab")[:30]
        self.tabs.setTabText(idx, title)

        # Inject anti-fingerprint JS into the page
        browser.page().runJavaScript(get_anti_fingerprint_js())

        # Save to history
        url = browser.url().toString()
        self.history_manager.add_entry(url, browser.page().title() or url)

        # Update bookmark icon
        if browser == self.current_browser():
            self._update_bookmark_icon()

    def add_ai_hub_tab(self):
        ai_hub = AIAggregatorWidget(profile=self.profile)
        i = self.tabs.addTab(ai_hub, "🤖 AI Aggregator")
        self.tabs.setCurrentIndex(i)

    def add_split_tab(self):
        split = SplitViewWidget(profile=self.profile)
        i = self.tabs.addTab(split, "🪟 Split View")
        self.tabs.setCurrentIndex(i)

    def open_import_dialog(self):
        dlg = ImportDialog(parent=self)
        dlg.exec()

    def open_history_dialog(self):
        dlg = HistoryDialog(self.history_manager, parent=self)
        if dlg.exec() and dlg.selected_url:
            self.add_new_tab(QUrl(dlg.selected_url), "Loading…")

    def current_browser(self):
        widget = self.tabs.currentWidget()
        if isinstance(widget, QWebEngineView):
            return widget
        return None

    def close_tab(self, i):
        if self.tabs.count() > 1:
            self.tabs.removeTab(i)

    def update_url_bar(self, q, browser=None):
        if browser != self.current_browser():
            return
        self.url_bar.setText(q.toString())
        self.url_bar.setCursorPosition(0)
        self._update_bookmark_icon()

    def tab_changed(self, i):
        browser = self.current_browser()
        if browser:
            self.url_bar.setText(browser.url().toString())
        else:
            self.url_bar.setText("")
        self._update_bookmark_icon()

    def navigate_to_url(self):
        url = self.url_bar.text()
        if not url.startswith("http"):
            if " " in url or "." not in url:
                url = self._search_url().format(urllib.parse.quote(url))
            else:
                url = "https://" + url

        browser = self.current_browser()
        if browser:
            browser.setUrl(QUrl(url))
        else:
            self.add_new_tab(QUrl(url))

    # ── Privacy features ─────────────────────────────────────
    def _update_shield_badge(self):
        """Update the shield button to show current blocked count."""
        count = self.interceptor.blocked_count
        if count >= 1000:
            display = f"{count // 1000}k+"
        else:
            display = str(count)
        self.shield_btn.setText(f"🛡️ {display}")
        self.shield_btn.setToolTip(
            f"Privacy Dashboard\n"
            f"Trackers blocked: {count}\n"
            f"HTTPS upgrades: {self.interceptor.https_upgrades}"
        )

    def open_privacy_dashboard(self):
        """Open the Privacy Dashboard dialog."""
        dlg = PrivacyDashboard(self.interceptor, self.profile, parent=self)
        dlg.exec()
        self._update_shield_badge()  # refresh after potential reset

    def clear_browsing_data(self):
        """Clear all browsing data with confirmation."""
        reply = QMessageBox.question(
            self, "Clear Browsing Data",
            "This will clear all cookies, cache, history, and session data.\n\nContinue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.profile.clearAllVisitedLinks()
            self.profile.clearHttpCache()
            self.history_manager.clear_history()
            self.interceptor.reset_stats()
            self._update_shield_badge()
            QMessageBox.information(
                self, "Data Cleared",
                "All browsing data has been cleared.\n\n"
                "🍪 Cookies: Cleared\n"
                "💾 Cache: Cleared\n"
                "📜 History: Cleared\n"
                "📊 Stats: Reset"
            )

    def open_dns_settings(self):
        """Open the DNS-over-HTTPS settings dialog."""
        dlg = DNSSettingsDialog(parent=self)
        dlg.exec()
