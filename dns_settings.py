"""
dns_settings.py — DNS-over-HTTPS (DoH) configuration for NoTrace browser.
Allows users to choose from preset privacy-focused DNS providers or add custom ones.
Settings are persisted to a JSON config file and applied via Chromium flags at startup.
"""

import os
import json

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QRadioButton, QButtonGroup,
                             QFrame, QLineEdit, QMessageBox, QGroupBox,
                             QWidget, QScrollArea)
from PyQt6.QtCore import Qt


# ── Config persistence ────────────────────────────────────────────
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".notrace")
DNS_CONFIG_FILE = os.path.join(CONFIG_DIR, "dns_config.json")

# ── Preset DNS-over-HTTPS providers ──────────────────────────────
DNS_PROVIDERS = [
    {
        "name": "System Default",
        "description": "Use your operating system's DNS settings",
        "doh_url": "",
        "icon": "🖥️",
    },
    {
        "name": "Cloudflare (1.1.1.1)",
        "description": "Fast & privacy-focused — no logging, APNIC partnership",
        "doh_url": "https://cloudflare-dns.com/dns-query",
        "icon": "🟠",
    },
    {
        "name": "Cloudflare Security",
        "description": "Cloudflare + malware & phishing blocking",
        "doh_url": "https://security.cloudflare-dns.com/dns-query",
        "icon": "🛡️",
    },
    {
        "name": "Cloudflare Family",
        "description": "Cloudflare + malware, phishing & adult content blocking",
        "doh_url": "https://family.cloudflare-dns.com/dns-query",
        "icon": "👨‍👩‍👧‍👦",
    },
    {
        "name": "Google DNS",
        "description": "Google Public DNS — fast, reliable, supports DoH",
        "doh_url": "https://dns.google/dns-query",
        "icon": "🔵",
    },
    {
        "name": "Quad9",
        "description": "Non-profit, blocks malware domains, no personal data logging",
        "doh_url": "https://dns.quad9.net/dns-query",
        "icon": "9️⃣",
    },
    {
        "name": "Quad9 Unsecured",
        "description": "Quad9 without malware blocking — pure DNS",
        "doh_url": "https://dns11.quad9.net/dns-query",
        "icon": "🔓",
    },
    {
        "name": "AdGuard DNS",
        "description": "Blocks ads, trackers & phishing at the DNS level",
        "doh_url": "https://dns.adguard-dns.com/dns-query",
        "icon": "🟢",
    },
    {
        "name": "AdGuard Family",
        "description": "AdGuard + adult content blocking",
        "doh_url": "https://family.adguard-dns.com/dns-query",
        "icon": "👪",
    },
    {
        "name": "Mullvad DNS",
        "description": "Privacy-first from Mullvad VPN — no logging, ad blocking",
        "doh_url": "https://doh.mullvad.net/dns-query",
        "icon": "🟡",
    },
    {
        "name": "NextDNS",
        "description": "Customizable DNS with analytics — free tier available",
        "doh_url": "https://dns.nextdns.io",
        "icon": "🔶",
    },
    {
        "name": "Custom",
        "description": "Enter your own DNS-over-HTTPS URL",
        "doh_url": "custom",
        "icon": "⚙️",
    },
]


def load_dns_config() -> dict:
    """Load saved DNS configuration from disk."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if os.path.exists(DNS_CONFIG_FILE):
        try:
            with open(DNS_CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"provider": "Cloudflare (1.1.1.1)", "custom_url": ""}


def save_dns_config(config: dict):
    """Save DNS configuration to disk."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(DNS_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def get_doh_chromium_args() -> list:
    """Return Chromium command-line args for the current DNS config.
    These should be added to sys.argv BEFORE QApplication is created."""
    config = load_dns_config()
    provider_name = config.get("provider", "Cloudflare (1.1.1.1)")

    if provider_name == "System Default":
        return []

    # Find the DoH URL for the selected provider
    doh_url = ""
    for provider in DNS_PROVIDERS:
        if provider["name"] == provider_name:
            if provider["doh_url"] == "custom":
                doh_url = config.get("custom_url", "")
            else:
                doh_url = provider["doh_url"]
            break

    if not doh_url:
        return []

    return [
        "--enable-features=DnsOverHttps",
        f"--dns-over-https-mode=secure",
        f"--dns-over-https-templates={doh_url}",
    ]


class DNSProviderCard(QFrame):
    """A clickable card representing one DNS provider."""

    def __init__(self, provider: dict, parent=None):
        super().__init__(parent)
        self.provider = provider
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        # Radio button
        self.radio = QRadioButton()
        layout.addWidget(self.radio)

        # Icon
        icon_lbl = QLabel(provider["icon"])
        icon_lbl.setStyleSheet("font-size: 20px;")
        icon_lbl.setFixedWidth(30)
        layout.addWidget(icon_lbl)

        # Text
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        name_lbl = QLabel(provider["name"])
        name_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #cdd6f4;")
        text_layout.addWidget(name_lbl)

        desc_lbl = QLabel(provider["description"])
        desc_lbl.setStyleSheet("font-size: 11px; color: #a6adc8;")
        desc_lbl.setWordWrap(True)
        text_layout.addWidget(desc_lbl)

        layout.addLayout(text_layout, stretch=1)

        self.setStyleSheet("""
            QFrame {
                background: #313244;
                border: 1px solid #45475a;
                border-radius: 10px;
            }
            QFrame:hover {
                border: 1px solid #89b4fa;
                background: #3b3d56;
            }
        """)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        self.radio.setChecked(True)
        super().mousePressEvent(event)


class DNSSettingsDialog(QDialog):
    """Dialog to select a DNS-over-HTTPS provider for privacy."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔒  DNS-over-HTTPS Settings")
        self.setMinimumSize(520, 620)
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
                color: #cdd6f4;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        header = QLabel("🔒  DNS-over-HTTPS (DoH)")
        header.setStyleSheet("""
            font-size: 22px; font-weight: bold;
            color: #89b4fa; padding-bottom: 2px;
        """)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        # Info text
        info = QLabel(
            "DNS-over-HTTPS encrypts your DNS queries so your ISP and "
            "network observers cannot see which websites you visit. "
            "Choose a provider below:"
        )
        info.setStyleSheet("font-size: 12px; color: #a6adc8; padding: 4px 0 8px 0;")
        info.setWordWrap(True)
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info)

        # Load current config
        config = load_dns_config()
        current_provider = config.get("provider", "System Default")

        # Provider cards with radio buttons
        self.button_group = QButtonGroup(self)
        self.cards = []

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(6)

        for i, provider in enumerate(DNS_PROVIDERS):
            card = DNSProviderCard(provider)
            self.button_group.addButton(card.radio, i)
            scroll_layout.addWidget(card)
            self.cards.append(card)

            # Select current provider
            if provider["name"] == current_provider:
                card.radio.setChecked(True)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll, stretch=1)

        # Custom URL input (shown when "Custom" is selected)
        custom_group = QGroupBox("Custom DoH URL")
        custom_group.setStyleSheet("""
            QGroupBox {
                color: #cdd6f4; font-weight: bold;
                border: 1px solid #45475a; border-radius: 8px;
                margin-top: 8px; padding-top: 14px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px; padding: 0 6px;
            }
        """)
        custom_layout = QVBoxLayout(custom_group)
        self.custom_url_input = QLineEdit()
        self.custom_url_input.setPlaceholderText("https://your-dns-provider.com/dns-query")
        self.custom_url_input.setStyleSheet("""
            QLineEdit {
                background: #181825; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px;
                padding: 8px 12px; font-size: 13px;
            }
        """)
        self.custom_url_input.setText(config.get("custom_url", ""))
        custom_layout.addWidget(self.custom_url_input)
        layout.addWidget(custom_group)

        # Toggle custom URL visibility
        self.button_group.idToggled.connect(self._on_provider_changed)
        self._on_provider_changed(self.button_group.checkedId(), True)

        # Buttons
        btn_layout = QHBoxLayout()

        # Current status
        self.status_label = QLabel(f"Current: {current_provider}")
        self.status_label.setStyleSheet("font-size: 12px; color: #a6adc8;")
        btn_layout.addWidget(self.status_label)
        btn_layout.addStretch()

        save_btn = QPushButton("💾  Save & Apply")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #a6e3a1; color: #1e1e2e;
                border: none; border-radius: 8px;
                padding: 10px 20px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #94e2d5; }
        """)
        save_btn.clicked.connect(self._save_and_apply)
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a; color: #cdd6f4;
                border: none; border-radius: 8px;
                padding: 10px 20px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _on_provider_changed(self, id_, checked):
        """Show/hide custom URL input based on selected provider."""
        if not checked:
            return
        if id_ >= 0 and id_ < len(DNS_PROVIDERS):
            is_custom = DNS_PROVIDERS[id_]["name"] == "Custom"
            self.custom_url_input.setVisible(is_custom)
            self.custom_url_input.parentWidget().setVisible(is_custom)

    def _save_and_apply(self):
        """Save the selected DNS provider to config."""
        selected_id = self.button_group.checkedId()
        if selected_id < 0:
            return

        provider = DNS_PROVIDERS[selected_id]
        config = {
            "provider": provider["name"],
            "custom_url": "",
        }

        if provider["name"] == "Custom":
            custom_url = self.custom_url_input.text().strip()
            if not custom_url.startswith("https://"):
                QMessageBox.warning(
                    self, "Invalid URL",
                    "Custom DoH URL must start with https://\n\n"
                    "Example: https://dns.example.com/dns-query"
                )
                return
            config["custom_url"] = custom_url

        save_dns_config(config)

        restart_msg = (
            f"DNS provider set to: {provider['name']}\n\n"
        )
        if provider["name"] != "System Default":
            doh_url = config["custom_url"] if provider["name"] == "Custom" else provider["doh_url"]
            restart_msg += (
                f"DoH URL: {doh_url}\n\n"
            )
        restart_msg += "⚠️  Please restart NoTrace for the DNS changes to take effect."

        QMessageBox.information(self, "DNS Settings Saved", restart_msg)
        self.accept()
