"""Integration checks using the actual Qt WebEngine request and script pipeline."""
import sys
import unittest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import QUrl, QEventLoop, QTimer
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from interceptor import TrackingInterceptor
from ad_blocking import install_ad_scripts


class AdBlockingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.profile = QWebEngineProfile(cls.app)
        cls.interceptor = TrackingInterceptor(cls.profile)
        cls.profile.setUrlRequestInterceptor(cls.interceptor)
        install_ad_scripts(cls.profile)
        cls.page = QWebEnginePage(cls.profile, cls.profile)

    def load(self, html, base='https://www.youtube.com/'):
        loop = QEventLoop()
        self.page.loadFinished.connect(loop.quit)
        self.page.setHtml(html, QUrl(base))
        QTimer.singleShot(10000, loop.quit)
        loop.exec()
        self.page.loadFinished.disconnect(loop.quit)
        self.wait(750)

    def wait(self, ms):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def js(self, source):
        result = []
        loop = QEventLoop()
        self.page.runJavaScript(source, lambda value: (result.append(value), loop.quit()))
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        self.assertTrue(result, 'JavaScript callback timed out')
        return result[0]

    def test_real_network_request_is_blocked(self):
        self.interceptor.reset_stats()
        self.load('<img src="https://googleads.g.doubleclick.net/pagead/test.png">')
        self.assertGreater(self.interceptor.blocked_domains.get('googleads.g.doubleclick.net', 0), 0)

    def test_youtube_ad_handling_and_normal_playback(self):
        self.load('''<div id="movie_player" class="ad-showing"><video></video>
            <button class="ytp-ad-skip-button-modern" onclick="window.skipped=true">Skip</button>
            </div><ytd-ad-slot-renderer>Ad</ytd-ad-slot-renderer>
            <script>const v=document.querySelector('video');
            Object.defineProperty(v,'duration',{value:15});</script>''')
        self.assertTrue(self.js('window.skipped === true'))
        self.assertEqual(self.js("document.querySelector('video').currentTime"), 15)
        self.assertEqual(self.js("getComputedStyle(document.querySelector('ytd-ad-slot-renderer')).display"), 'none')
        self.js("document.querySelector('#movie_player').className=''; document.querySelector('video').currentTime=2")
        self.wait(750)
        self.assertEqual(self.js("document.querySelector('video').currentTime"), 2)

    def test_content_allowed_and_context_rules(self):
        rules = self.interceptor.rules
        self.assertFalse(rules.should_block('https://www.youtube.com/watch?v=example'))
        self.assertFalse(rules.should_block('https://rr1---sn.example.googlevideo.com/videoplayback'))
        # Verify resource options reach the filter matcher without breaking content.
        from adblockparser import AdblockRules
        scoped = AdblockRules(['||example.test/ad.js$script,domain=youtube.com'])
        self.assertTrue(scoped.should_block('https://example.test/ad.js', {'script': True, 'domain': 'www.youtube.com'}))
        self.assertFalse(scoped.should_block('https://example.test/ad.js', {'script': True, 'domain': 'other.test'}))


if __name__ == '__main__':
    unittest.main()
