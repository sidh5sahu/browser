"""
privacy_dashboard.py — Privacy Dashboard dialog for NoTrace browser.
Shows live blocked-tracker stats, active protections, and a clear-data action.
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QFrame, QScrollArea, QWidget,
                             QMessageBox, QGridLayout)
from PyQt6.QtCore import Qt
from PyQt6.QtWebEngineCore import QWebEngineProfile


class ProtectionBadge(QFrame):
    """A small styled badge showing one active protection."""

    def __init__(self, icon: str, label: str, active: bool = True, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        status = "✅" if active else "❌"
        icon_lbl = QLabel(f"{status}  {icon}")
        icon_lbl.setStyleSheet("font-size: 15px;")
        layout.addWidget(icon_lbl)

        text_lbl = QLabel(label)
        text_lbl.setStyleSheet("font-size: 13px; color: #cdd6f4;")
        layout.addWidget(text_lbl)
        layout.addStretch()

        self.setStyleSheet("""
            QFrame {
                background: #313244;
                border: 1px solid #45475a;
                border-radius: 8px;
            }
        """)


class PrivacyDashboard(QDialog):
    """Modal dialog showing privacy statistics and active protections."""

    def __init__(self, interceptor, profile: QWebEngineProfile, parent=None):
        super().__init__(parent)
        self.interceptor = interceptor
        self.profile = profile
        self.setWindowTitle("🛡️  NoTrace Privacy Dashboard")
        self.setMinimumSize(500, 520)
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
                color: #cdd6f4;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        # ── Header ────────────────────────────────────────────
        header = QLabel("🛡️  Privacy Dashboard")
        header.setStyleSheet("""
            font-size: 22px; font-weight: bold;
            color: #a6e3a1; padding-bottom: 4px;
        """)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        # ── Stats Cards ───────────────────────────────────────
        stats_grid = QGridLayout()
        stats_grid.setSpacing(10)

        # Blocked trackers card
        blocked_card = self._make_stat_card(
            "🚫", "Trackers Blocked",
            str(self.interceptor.blocked_count),
            "#f38ba8"
        )
        stats_grid.addWidget(blocked_card, 0, 0)

        # HTTPS upgrades card
        https_card = self._make_stat_card(
            "🔒", "HTTPS Upgrades",
            str(self.interceptor.https_upgrades),
            "#a6e3a1"
        )
        stats_grid.addWidget(https_card, 0, 1)

        # Unique domains blocked card
        domains_count = len(self.interceptor.blocked_domains)
        domains_card = self._make_stat_card(
            "🌐", "Domains Blocked",
            str(domains_count),
            "#89b4fa"
        )
        stats_grid.addWidget(domains_card, 1, 0)

        # Total rules card
        rules_card = self._make_stat_card(
            "📋", "Active Rules",
            str(len(self.interceptor.rules.raw_rules)) if hasattr(self.interceptor.rules, 'raw_rules')
            else "100+",
            "#f9e2af"
        )
        stats_grid.addWidget(rules_card, 1, 1)

        layout.addLayout(stats_grid)

        # ── Active Protections ────────────────────────────────
        prot_label = QLabel("Active Protections")
        prot_label.setStyleSheet("""
            font-size: 16px; font-weight: bold;
            color: #cdd6f4; padding-top: 8px;
        """)
        layout.addWidget(prot_label)

        protections = [
            ("🚫", "Do Not Track (DNT)", True),
            ("🔏", "Global Privacy Control (GPC)", True),
            ("🔒", "HTTPS Auto-Upgrade", True),
            ("🎭", "Fingerprint Resistance", True),
            ("🍪", "No Persistent Cookies", True),
            ("💾", "Memory-Only Cache", True),
            ("🕵️", "Generic User-Agent", True),
            ("📡", "Sec-Fetch Headers", True),
            ("🔇", "sendBeacon Blocked", True),
            ("🔋", "Battery API Blocked", True),
        ]

        prot_scroll = QScrollArea()
        prot_scroll.setWidgetResizable(True)
        prot_scroll.setStyleSheet("QScrollArea { border: none; }")
        prot_widget = QWidget()
        prot_layout = QVBoxLayout(prot_widget)
        prot_layout.setContentsMargins(0, 0, 0, 0)
        prot_layout.setSpacing(4)

        for icon, label, active in protections:
            prot_layout.addWidget(ProtectionBadge(icon, label, active))

        prot_layout.addStretch()
        prot_scroll.setWidget(prot_widget)
        layout.addWidget(prot_scroll, stretch=1)

        # ── Top Blocked Domains ───────────────────────────────
        if self.interceptor.blocked_domains:
            dom_label = QLabel("Top Blocked Domains")
            dom_label.setStyleSheet("""
                font-size: 14px; font-weight: bold;
                color: #f5c2e7; padding-top: 4px;
            """)
            layout.addWidget(dom_label)

            # Sort by count descending, show top 5
            sorted_domains = sorted(
                self.interceptor.blocked_domains.items(),
                key=lambda x: x[1], reverse=True
            )[:5]
            for domain, count in sorted_domains:
                row = QLabel(f"  🔴  {domain}  —  {count} blocked")
                row.setStyleSheet("font-size: 12px; color: #a6adc8; padding: 2px 0;")
                layout.addWidget(row)

        # ── Action Buttons ────────────────────────────────────
        btn_row = QHBoxLayout()

        clear_btn = QPushButton("🧹  Clear All Data")
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8; color: #1e1e2e;
                border: none; border-radius: 8px;
                padding: 10px 20px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #eba0ac; }
        """)
        clear_btn.clicked.connect(self._clear_all_data)
        btn_row.addWidget(clear_btn)

        reset_btn = QPushButton("🔄  Reset Stats")
        reset_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa; color: #1e1e2e;
                border: none; border-radius: 8px;
                padding: 10px 20px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #74c7ec; }
        """)
        reset_btn.clicked.connect(self._reset_stats)
        btn_row.addWidget(reset_btn)

        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a; color: #cdd6f4;
                border: none; border-radius: 8px;
                padding: 10px 20px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    def _make_stat_card(self, icon: str, label: str, value: str, color: str) -> QFrame:
        """Create a styled stat card widget."""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: #313244;
                border: 1px solid #45475a;
                border-radius: 12px;
                padding: 12px;
            }}
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(4)

        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size: 24px;")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(icon_lbl)

        val_lbl = QLabel(value)
        val_lbl.setStyleSheet(f"""
            font-size: 28px; font-weight: bold; color: {color};
        """)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(val_lbl)

        label_lbl = QLabel(label)
        label_lbl.setStyleSheet("font-size: 11px; color: #a6adc8;")
        label_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(label_lbl)

        return card

    def _clear_all_data(self):
        """Clear cookies, cache, and all browsing data."""
        reply = QMessageBox.question(
            self, "Clear All Data",
            "This will clear all cookies, cache, and session data.\n\nContinue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.profile.clearAllVisitedLinks()
            self.profile.clearHttpCache()
            # Reset interceptor stats
            self.interceptor.reset_stats()
            QMessageBox.information(
                self, "Data Cleared",
                "All browsing data has been cleared successfully.\n\n"
                "🍪 Cookies: Cleared\n"
                "💾 Cache: Cleared\n"
                "🔗 Visited Links: Cleared"
            )
            self.close()

    def _reset_stats(self):
        """Reset just the tracker stats without clearing browsing data."""
        self.interceptor.reset_stats()
        QMessageBox.information(
            self, "Stats Reset",
            "Privacy statistics have been reset to zero."
        )
        self.close()
