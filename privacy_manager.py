from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings
from ad_blocking import install_ad_scripts


# ── Fingerprint-resistance JavaScript ────────────────────────────
# Injected into every page to spoof common fingerprinting vectors
ANTI_FINGERPRINT_JS = """
(function() {
    'use strict';
    // ── Canvas fingerprint defense ──
    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    HTMLCanvasElement.prototype.toDataURL = function(type) {
        const ctx = this.getContext('2d');
        if (ctx) {
            const imageData = ctx.getImageData(0, 0, this.width, this.height);
            for (let i = 0; i < imageData.data.length; i += 4) {
                imageData.data[i]     ^= 1;  // tiny R noise
                imageData.data[i + 1] ^= 1;  // tiny G noise
            }
            ctx.putImageData(imageData, 0, 0);
        }
        return origToDataURL.apply(this, arguments);
    };

    // ── WebGL renderer spoofing ──
    const getParam = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function(param) {
        // UNMASKED_VENDOR_WEBGL / UNMASKED_RENDERER_WEBGL
        if (param === 0x9245 || param === 0x9246) {
            return 'Generic GPU';
        }
        return getParam.apply(this, arguments);
    };

    // ── Navigator property spoofing ──
    Object.defineProperty(navigator, 'hardwareConcurrency', {
        get: () => 4, configurable: true
    });
    Object.defineProperty(navigator, 'deviceMemory', {
        get: () => 8, configurable: true
    });
    Object.defineProperty(navigator, 'plugins', {
        get: () => [], configurable: true
    });
    Object.defineProperty(navigator, 'languages', {
        get: () => ['en-US', 'en'], configurable: true
    });

    // ── Battery API blocking ──
    if (navigator.getBattery) {
        navigator.getBattery = () => Promise.reject(
            new Error('Battery API disabled for privacy')
        );
    }

    // ── Disable Bluetooth & USB APIs ──
    if (navigator.bluetooth) {
        Object.defineProperty(navigator, 'bluetooth', {
            get: () => undefined, configurable: true
        });
    }
    if (navigator.usb) {
        Object.defineProperty(navigator, 'usb', {
            get: () => undefined, configurable: true
        });
    }

    // ── Notification API spoofing (prevent permission probing) ──
    if (window.Notification) {
        Object.defineProperty(Notification, 'permission', {
            get: () => 'default', configurable: true
        });
    }

    // ── Block sendBeacon tracking ──
    navigator.sendBeacon = function() { return true; };

    // ── Limit screen fingerprinting ──
    Object.defineProperty(screen, 'colorDepth', {
        get: () => 24, configurable: true
    });
    Object.defineProperty(screen, 'pixelDepth', {
        get: () => 24, configurable: true
    });
})();
"""


def setup_privacy_profile() -> QWebEngineProfile:
    """Create a hardened, privacy-first browser profile."""
    profile = QWebEngineProfile()
    install_ad_scripts(profile)

    # ─── 1. No persistent cookies ────────────────────────────
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
    )

    # ─── 2. Memory-only HTTP cache ───────────────────────────
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)

    # ─── 3. Generic User-Agent (reduces fingerprinting) ──────
    generic_ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    profile.setHttpUserAgent(generic_ua)

    # ─── 4. Privacy-friendly Accept-Language ─────────────────
    profile.setHttpAcceptLanguage("en-US,en;q=0.5")

    # ─── 5. Disable spell-check (may leak keystrokes) ────────
    profile.setSpellCheckEnabled(False)

    # ─── 6. Harden WebEngine settings ────────────────────────
    settings = profile.settings()

    # Disable features used for fingerprinting / tracking
    settings.setAttribute(QWebEngineSettings.WebAttribute.ScreenCaptureEnabled, False)

    # Limit local storage to reduce persistent tracking
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)  # needed for many sites

    # Disable auto-loading of remote images in error pages (tracking pixels)
    settings.setAttribute(QWebEngineSettings.WebAttribute.ErrorPageEnabled, False)

    # Allow PDFs to be viewed directly in browser tabs.
    settings.setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)

    # Enable DNS prefetch blocking
    settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, False)

    # Disable WebGL at the profile settings level
    settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, False)

    # Disable Hyperlink Auditing (<a ping>) at the profile settings level
    settings.setAttribute(QWebEngineSettings.WebAttribute.HyperlinkAuditingEnabled, False)

    return profile


def get_anti_fingerprint_js() -> str:
    """Return the anti-fingerprint JavaScript to inject into pages."""
    return ANTI_FINGERPRINT_JS
