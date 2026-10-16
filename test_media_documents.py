import sys
import tempfile
import wave
import zipfile
from pathlib import Path
import unittest
import subprocess
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtTextToSpeech import QTextToSpeech
from media_player import MediaPlayerWidget
from document_reader import DocumentReader, extract_document, speech_chunks


class MediaDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def wait_until(self, predicate, timeout=5000):
        loop = QEventLoop()
        timer = QTimer()
        timer.timeout.connect(lambda: loop.quit() if predicate() else None)
        timer.start(25)
        QTimer.singleShot(timeout, loop.quit)
        loop.exec()
        timer.stop()
        return predicate()

    def test_text_html_docx_and_pdf_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            txt = folder / 'sample.txt'
            txt.write_text('Hello document reader.', encoding='utf-8')
            self.assertEqual(extract_document(txt), 'Hello document reader.')
            html = folder / 'sample.html'
            html.write_text('<p>Readable &amp; clear</p><script>hidden</script>', encoding='utf-8')
            self.assertEqual(extract_document(html), 'Readable & clear')
            docx = folder / 'sample.docx'
            with zipfile.ZipFile(docx, 'w') as archive:
                archive.writestr('word/document.xml', '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello DOCX</w:t></w:r></w:p></w:body></w:document>''')
            self.assertEqual(extract_document(docx), 'Hello DOCX')
            from pypdf import PdfWriter
            from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
            writer = PdfWriter()
            page = writer.add_blank_page(width=300, height=200)
            font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
            page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):
                DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
            stream = DecodedStreamObject()
            stream.set_data(b'BT /F1 12 Tf 20 150 Td (Hello PDF) Tj ET')
            page[NameObject('/Contents')] = writer._add_object(stream)
            pdf = folder / 'sample.pdf'
            writer.write(pdf)
            self.assertIn('Hello PDF', extract_document(pdf))

    def test_async_loading_and_speech(self):
        reader = DocumentReader(speech_engine='mock')
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'sample.txt'
                path.write_text('A short document.', encoding='utf-8')
                reader.load_document(path)
                self.assertTrue(self.wait_until(lambda: reader.open_button.isEnabled()))
                self.assertEqual(reader.text.toPlainText(), 'A short document.')
                states = []
                reader.speech.stateChanged.connect(states.append)
                reader.read_aloud()
                self.assertTrue(self.wait_until(lambda: QTextToSpeech.State.Speaking in states))
                reader.stop()
                self.assertFalse(reader.reading)
                self.assertFalse(reader.queue)
                self.assertTrue(self.wait_until(lambda: reader.speech.state() == QTextToSpeech.State.Ready))
        finally:
            reader.stop()
            reader.deleteLater()

    def test_chunks_preserve_text(self):
        text = 'This is a sentence. ' * 200
        chunks = list(speech_chunks(text))
        self.assertTrue(all(len(chunk) <= 1500 for chunk in chunks))
        self.assertEqual(' '.join(chunks), text.strip())

    def test_actual_wav_decoding_and_controls(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sample.wav'
            with wave.open(str(path), 'wb') as file:
                file.setnchannels(1)
                file.setsampwidth(2)
                file.setframerate(8000)
                file.writeframes(b'\x00\x00' * 16000)
            widget = MediaPlayerWidget()
            try:
                widget.open_file(path, autoplay=True)
                self.assertTrue(self.wait_until(lambda: widget.player.duration() > 0), widget.status.text())
                self.assertEqual(widget.player.error(), QMediaPlayer.Error.NoError)
                self.assertAlmostEqual(widget.player.duration(), 2000, delta=100)
                self.assertTrue(self.wait_until(lambda: widget.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState))
                widget.speed.setCurrentText('1.5×')
                self.assertAlmostEqual(widget.player.playbackRate(), 1.5)
                widget.player.setPosition(500)
                self.assertTrue(self.wait_until(lambda: widget.player.position() >= 500))
            finally:
                widget.stop()
                widget.player.setSource(__import__('PyQt6.QtCore', fromlist=['QUrl']).QUrl())
                widget.deleteLater()

    def test_actual_mp4_mkv_webm_video_decoding(self):
        try:
            import imageio_ffmpeg
        except ImportError:
            self.skipTest('Video fixture generation requires imageio-ffmpeg')
        with tempfile.TemporaryDirectory() as folder:
            for extension, codec in [('mp4', 'libx264'), ('mkv', 'libx264'), ('webm', 'libvpx-vp9')]:
                with self.subTest(format=extension):
                    path = Path(folder) / f'sample.{extension}'
                    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error',
                        '-f', 'lavfi', '-i', 'testsrc=size=160x90:rate=10', '-t', '3',
                        '-c:v', codec, '-pix_fmt', 'yuv420p', str(path)], check=True, timeout=20,
                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    widget = MediaPlayerWidget()
                    widget.show()
                    try:
                        widget.open_file(path)
                        self.assertTrue(self.wait_until(lambda: widget.player.duration() > 0), widget.status.text())
                        self.assertTrue(self.wait_until(lambda: widget.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState), widget.status.text())
                        self.assertEqual(widget.player.error(), QMediaPlayer.Error.NoError)
                        if widget.backend == 'VLC':
                            self.assertTrue(self.wait_until(lambda: widget.player.native.video_get_size(0) == (160, 90)))
                    finally:
                        widget.stop()
                        widget.close()
                        widget.player.setSource(__import__('PyQt6.QtCore', fromlist=['QUrl']).QUrl())
                        widget.deleteLater()


if __name__ == '__main__':
    unittest.main()
