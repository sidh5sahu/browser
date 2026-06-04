import sys
from PyQt6.QtWidgets import QApplication
from browser import BrowserApp
from privacy_manager import setup_privacy_profile
from dns_settings import get_doh_chromium_args

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
}
QToolBar {
    background: #181825;
    border-bottom: 1px solid #313244;
    spacing: 4px;
    padding: 4px;
}
QToolBar QAction {
    color: #cdd6f4;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #45475a;
}
QLineEdit {
    background-color: #181825;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    selection-background-color: #585b70;
}
QTabWidget::pane {
    border: none;
    background: #1e1e2e;
}
QTabBar::tab {
    background: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 14px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #1e1e2e;
    color: #f5c2e7;
    border-bottom: 2px solid #f5c2e7;
}
QTabBar::tab:hover {
    background: #45475a;
}
QComboBox {
    background: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 5px 8px;
}
QComboBox::drop-down {
    border: none;
}
QScrollArea {
    border: none;
}
"""


def main():
    # ── Hardening & Privacy Flags ─────────────────────────────────
    # These flags harden the network stack and hide the device identity
    hardening_args = [
        "--enable-features=HttpsFirstMode,EncryptedClientHello",
        "--ssl-version-min=tls1.3",            # Force TLS 1.3 (encrypts the certificate during handshake to prevent sniffing)
        "--force-webrtc-ip-handling=disable_non_proxied_udp", # Prevent private IP leaks via WebRTC UDP
        "--disable-webrtc",                   # Disable WebRTC entirely to eliminate STUN/TURN leaks
        "--disable-dns-prefetch",             # Prevent pre-resolving domains which leaks visited sites
        "--disable-hyperlink-auditing",       # Disable <a ping> tracking
        "--disable-http-cache",               # Prevent cache-based state tracking and side-channel sniffing
        "--disable-reading-from-canvas",      # Prevent canvas fingerprinting
        "--disable-remote-fonts",             # Prevent font tracking and CSS fingerprinting
        "--disable-webgl",                    # Disable WebGL to eliminate GPU-based tracking and fingerprinting
    ]
    sys.argv.extend(hardening_args)
    print(f"[Hardening] Applied security flags: {len(hardening_args)}")

    # Apply DNS-over-HTTPS Chromium flags BEFORE QApplication
    doh_args = get_doh_chromium_args()
    if doh_args:
        sys.argv.extend(doh_args)
        print(f"[DNS] DoH enabled with args: {doh_args}")
    else:
        print("[DNS] Using system default DNS")

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLESHEET)

    # Configure the global privacy profile
    profile = setup_privacy_profile()

    # Launch browser window
    window = BrowserApp(profile)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
