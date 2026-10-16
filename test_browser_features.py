"""Qt integration coverage for tab lifecycle, page tools and history batching."""
import sys
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QEventLoop, QTimer, QCoreApplication, QEvent
from PyQt6 import sip
from browser import BrowserApp
from privacy_manager import setup_privacy_profile
from history_manager import HistoryManager
from interceptor import IndexedAdblockRules
from adblockparser import AdblockRules


class BrowserFeaturesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.history_patch = patch('browser.HistoryManager')
        self.bookmark_patch = patch('browser.BookmarkManager')
        self.history_patch.start()
        bookmarks = self.bookmark_patch.start()
        bookmarks.return_value.is_bookmarked.return_value = False
        self.profile = setup_privacy_profile()
        self.window = BrowserApp(self.profile)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.profile.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.history_patch.stop()
        self.bookmark_patch.stop()

    def wait(self, ms=300):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def test_startup_is_local_and_shortcuts_registered(self):
        self.wait()
        self.assertEqual(self.window.current_browser().url().toString(), 'about:blank')
        self.assertEqual(self.window.interceptor.blocked_count, 0)
        keys = {key.toString() for action in self.window.actions() for key in action.shortcuts()}
        self.assertTrue({'Ctrl+T', 'Ctrl+W', 'Ctrl+Shift+T', 'Ctrl+F', 'Ctrl+L', 'F11'} <= keys)

    def test_close_deletes_view_and_reopen_restores_tab(self):
        self.window.add_new_tab()
        self.wait()
        view = self.window.current_browser()
        self.window.close_tab(1)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(sip.isdeleted(view))
        self.assertEqual(self.window.tabs.count(), 1)
        self.window.reopen_closed_tab()
        self.assertEqual(self.window.tabs.count(), 2)
        self.window.close_tab(1)
        self.window.close_tab(0)
        self.assertEqual(self.window.tabs.count(), 1)

    def test_find_and_zoom(self):
        view = self.window.current_browser()
        view.setHtml('<p>needle needle haystack</p>')
        self.wait()
        self.window.show()
        self.window.show_find()
        self.assertTrue(self.window.find_bar.isVisible())
        matches = []
        view.page().findTextFinished.connect(lambda result: matches.append(result.numberOfMatches()))
        self.window.find_input.setText('needle')
        self.wait()
        self.assertIn(2, matches)
        self.window.hide_find()
        self.assertFalse(self.window.find_bar.isVisible())
        self.window.change_zoom(0.1)
        self.assertAlmostEqual(view.zoomFactor(), 1.1)
        self.window.change_zoom(reset=True)
        self.assertAlmostEqual(view.zoomFactor(), 1)

    def test_history_batches_and_flushes_without_losing_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'history.json'
            with patch('history_manager.HISTORY_DIR', directory), patch('history_manager.HISTORY_FILE', str(file)):
                manager = HistoryManager()
                manager.add_entry('https://one.test', 'One')
                manager.add_entry('https://two.test', 'Two')
                self.assertFalse(file.exists())
                manager.flush()
                self.assertEqual(len(json.loads(file.read_text())), 2)
                manager.add_entry('https://three.test', 'Three')
                manager.clear_history()
                self.wait(800)
                self.assertEqual(json.loads(file.read_text()), [])

    def test_media_and_reader_tabs_close_cleanly(self):
        media = self.window.add_media_tab()
        self.assertEqual(self.window.tabs.tabText(self.window.tabs.currentIndex()), 'Media Player')
        reader = self.window.add_document_tab()
        self.assertEqual(self.window.tabs.tabText(self.window.tabs.currentIndex()), 'Document Reader')
        self.window.close_tab(self.window.tabs.indexOf(reader))
        self.window.close_tab(self.window.tabs.indexOf(media))
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(sip.isdeleted(reader))
        self.assertTrue(sip.isdeleted(media))
        self.assertEqual(self.window.tabs.count(), 1)

    def test_indexed_rules_preserve_subdomains_and_exceptions(self):
        filters = ['||ads.test^', '@@||ads.test/allowed.js$script',
                   '||other.test/ad.js$script,domain=site.test']
        indexed, original = IndexedAdblockRules(filters), AdblockRules(filters)
        for url in ['https://ads.test/ad.js', 'https://sub.ads.test/ad.js',
                    'https://ads.test/allowed.js', 'https://notads.test/ad.js',
                    'https://other.test/ad.js']:
            for origin in ['site.test', 'different.test']:
                options = {'script': True, 'domain': origin}
                self.assertEqual(indexed.should_block(url, options), original.should_block(url, options))


if __name__ == '__main__':
    unittest.main()
