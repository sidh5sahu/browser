from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInterceptor
from PyQt6.QtCore import QUrl
from adblockparser import AdblockRules

# ── Comprehensive tracker / ad / malware blocklist ───────────────────
# Covers: ads, analytics, social trackers, fingerprinting, malware beacons
RAW_RULES = [
    # ── Google / Alphabet ──
    "||google-analytics.com^",
    "||googletagmanager.com^",
    "||googlesyndication.com^",
    "||googleadservices.com^",
    "||googletagservices.com^",
    "||google.com/pagead^",
    "||google.com/adsense^",
    "||googleapis.com/log^",
    # ── Doubleclick / DV360 ──
    "||doubleclick.net^",
    "||doubleclick.com^",
    "||doubleverify.com^",
    # ── Facebook / Meta ──
    "||facebook.net^",
    "||facebook.com/tr^",
    "||facebook.com/plugins^",
    "||connect.facebook.net^",
    "||pixel.facebook.com^",
    "||fbcdn.net/signals^",
    # ── Twitter / X ──
    "||analytics.twitter.com^",
    "||t.co/i/adsct^",
    "||ads-twitter.com^",
    "||static.ads-twitter.com^",
    # ── Amazon ads ──
    "||amazon-adsystem.com^",
    "||adsystem.com^",
    "||assoc-amazon.com^",
    # ── Microsoft ──
    "||bat.bing.com^",
    "||clarity.ms^",
    "||c.bing.com^",
    # ── Analytics platforms ──
    "||scorecardresearch.com^",
    "||quantserve.com^",
    "||quantcount.com^",
    "||segment.io^",
    "||segment.com^",
    "||mixpanel.com^",
    "||amplitude.com^",
    "||hotjar.com^",
    "||hotjar.io^",
    "||fullstory.com^",
    "||heapanalytics.com^",
    "||mouseflow.com^",
    "||luckyorange.com^",
    "||crazyegg.com^",
    "||newrelic.com^",
    "||sentry.io^",
    "||bugsnag.com^",
    # ── Ad networks ──
    "||adform.net^",
    "||advertising.com^",
    "||adnxs.com^",
    "||adsrvr.org^",
    "||bidswitch.net^",
    "||casalemedia.com^",
    "||contextweb.com^",
    "||criteo.com^",
    "||criteo.net^",
    "||demdex.net^",
    "||exelator.com^",
    "||eyeota.net^",
    "||indexexchange.com^",
    "||liadm.com^",
    "||mathtag.com^",
    "||mediamath.com^",
    "||moatads.com^",
    "||mookie1.com^",
    "||openx.net^",
    "||outbrain.com^",
    "||pubmatic.com^",
    "||rfihub.com^",
    "||rlcdn.com^",
    "||rubiconproject.com^",
    "||sharethrough.com^",
    "||smartadserver.com^",
    "||taboola.com^",
    "||tapad.com^",
    "||teads.tv^",
    "||tremorhub.com^",
    "||tribalfusion.com^",
    "||turn.com^",
    "||undertone.com^",
    "||yahoo.com/beacon^",
    "||yieldmanager.com^",
    # ── Fingerprinting / device detection ──
    "||fingerprintjs.com^",
    "||cdn.jsdelivr.net/npm/@aspect-build/fpc^",
    "||deviceatlas.com^",
    "||wurfl.io^",
    # ── Data brokers / cross-site trackers ──
    "||bluekai.com^",
    "||crwdcntrl.net^",
    "||datalogix.com^",
    "||lotame.com^",
    "||liveramp.com^",
    "||acxiom.com^",
    "||oracle.com/oo/^",
    "||adsymptotic.com^",
    # ── Social widgets / trackers ──
    "||platform.twitter.com/widgets^",
    "||platform.linkedin.com^",
    "||snap.licdn.com^",
    "||sc-static.net/scevent^",
    "||tiktok.com/i18n/pixel^",
    # ── Malware / known bad domains ──
    "||tracker.com^",
    "||malware-check.com^",
    "||coinhive.com^",
    "||coin-hive.com^",
    "||jsecoin.com^",
    # ── Generic ad/tracker paths ──
    "/ads.js",
    "/tracker.js",
    "/pixel.gif",
    "/beacon.gif",
    "/analytics.js",
    "/collect?",
    "/pageview?",
    "||cdn.ravenjs.com^",
]


class TrackingInterceptor(QWebEngineUrlRequestInterceptor):
    """Blocks trackers, injects privacy headers (DNT, GPC, Sec-Fetch),
    and upgrades HTTP navigations to HTTPS."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules = AdblockRules(RAW_RULES)
        self.blocked_count = 0
        self.blocked_domains = {}  # domain -> count
        self.https_upgrades = 0
        print(f"Privacy Interceptor initialized with {len(RAW_RULES)} rules.")

    def interceptRequest(self, info):
        url = info.requestUrl().toString()
        request_url = info.requestUrl()

        # ── HTTPS & WSS Upgrade ─────────────────────────────────────
        # Automatically upgrade ALL http:// and ws:// requests to https:// and wss://
        scheme = request_url.scheme()
        if scheme == "http":
            secure_url = QUrl(url.replace("http://", "https://", 1))
            info.redirect(secure_url)
            self.https_upgrades += 1
            print(f"[HTTPS ↑] Upgraded: {url}")
            return
        elif scheme == "ws":
            secure_url = QUrl(url.replace("ws://", "wss://", 1))
            info.redirect(secure_url)
            self.https_upgrades += 1
            print(f"[WSS ↑] Upgraded WebSocket: {url}")
            return

        # ── Tracker Blocking ──────────────────────────────────
        if self.rules.should_block(url):
            info.block(True)
            self.blocked_count += 1
            # Track which domains are blocked
            domain = request_url.host()
            self.blocked_domains[domain] = self.blocked_domains.get(domain, 0) + 1
            return

        # ── Privacy Headers ───────────────────────────────────
        # Do Not Track
        info.setHttpHeader(b"DNT", b"1")
        # Global Privacy Control (legally enforceable in CA & EU)
        info.setHttpHeader(b"Sec-GPC", b"1")
        # Sec-Fetch headers to prevent cross-site embedding attacks
        info.setHttpHeader(b"Sec-Fetch-Dest", b"document")
        info.setHttpHeader(b"Sec-Fetch-Mode", b"navigate")
        info.setHttpHeader(b"Sec-Fetch-Site", b"none")
        info.setHttpHeader(b"Sec-Fetch-User", b"?1")

    def reset_stats(self):
        """Reset all session statistics."""
        self.blocked_count = 0
        self.blocked_domains.clear()
        self.https_upgrades = 0
