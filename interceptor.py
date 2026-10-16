from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInterceptor
from PyQt6.QtCore import QUrl
from adblockparser import AdblockRules
from pathlib import Path
from PyQt6.QtWebEngineCore import QWebEngineUrlRequestInfo
import re
from functools import lru_cache
from urllib.parse import urlsplit


class IndexedAdblockRules(AdblockRules):
    """Match simple domain rules with a set instead of a huge regex."""

    def __init__(self, rules):
        self.blocked_hosts = set()
        remaining = []
        for rule in rules:
            match = re.fullmatch(r'\|\|([a-zA-Z0-9.-]+)\^', rule)
            if match:
                self.blocked_hosts.add(match.group(1).lower())
            else:
                remaining.append(rule)
        super().__init__(remaining)

    def _is_blacklisted(self, url, options):
        host = (urlsplit(url).hostname or '').lower()
        while host:
            if host in self.blocked_hosts:
                return True
            host = host.partition('.')[2]
        return super()._is_blacklisted(url, options)

    @lru_cache(maxsize=4096)
    def matches_request(self, url, domain, resource, third_party):
        options = {key: key == resource for key in self.rule_cls.BINARY_OPTIONS}
        options.update({'domain': domain, 'third-party': third_party})
        return self.should_block(url, options)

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
        filter_file = Path(__file__).parent / 'filters' / 'easylist.txt'
        extra_rules = filter_file.read_text(encoding='utf-8').splitlines() if filter_file.exists() else []
        network_rules = [r for r in extra_rules if r and not r.startswith(('!', '['))
                         and not any(marker in r for marker in ('##', '#@#', '#?#', '#$#'))]
        self.rules = IndexedAdblockRules(RAW_RULES + network_rules)
        self.rule_count = len(self.rules.rules) + len(self.rules.blocked_hosts)
        self.blocked_count = 0
        self.blocked_domains = {}  # domain -> count
        self.https_upgrades = 0
        print(f"Privacy Interceptor initialized with {self.rule_count} network rules.")

    def interceptRequest(self, info):
        url = info.requestUrl().toString()
        request_url = info.requestUrl()

        # Supply request context so resource-type and domain filter rules work.
        resource = info.resourceType().name.removeprefix('ResourceType').lower()
        resource = {'subframe': 'subdocument', 'mainframe': 'document',
                    'xhr': 'xmlhttprequest', 'favicon': 'image'}.get(resource, resource)
        origin_host = info.firstPartyUrl().host()
        target_host = request_url.host()
        same_site = (origin_host == target_host or
                     target_host.endswith('.' + origin_host) or
                     origin_host.endswith('.' + target_host)) if origin_host and target_host else True
        if self.rules.matches_request(url, origin_host, resource, not same_site):
            info.block(True)
            self.blocked_count += 1
            self.blocked_domains[target_host] = self.blocked_domains.get(target_host, 0) + 1
            return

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
        # ── Privacy Headers ───────────────────────────────────
        # Do Not Track
        info.setHttpHeader(b"DNT", b"1")
        # Global Privacy Control (legally enforceable in CA & EU)
        info.setHttpHeader(b"Sec-GPC", b"1")
        # Chromium supplies accurate Sec-Fetch metadata for each resource.

    def reset_stats(self):
        """Reset all session statistics."""
        self.blocked_count = 0
        self.blocked_domains.clear()
        self.https_upgrades = 0
