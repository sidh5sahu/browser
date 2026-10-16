"""Local document text extraction and Windows read-aloud controls."""
from pathlib import Path
from collections import deque
from html.parser import HTMLParser
import zipfile
import xml.etree.ElementTree as ET
import re

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal, pyqtSlot, Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                            QPlainTextEdit, QLabel, QFileDialog, QComboBox, QSlider)
from PyQt6.QtTextToSpeech import QTextToSpeech

DOCUMENT_FILTER = 'Documents (*.pdf *.docx *.txt *.md *.csv *.log *.html *.htm);;All files (*)'


class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        if tag in ('p', 'div', 'br', 'li', 'h1', 'h2', 'tr'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
        if tag in ('p', 'div', 'li', 'tr'):
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def extract_document(path):
    path = Path(path)
    if path.stat().st_size > 25 * 1024 * 1024:
        raise ValueError('Please open a document smaller than 25 MB.')
    suffix = path.suffix.lower()
    if suffix == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('This PDF is password protected. Open an unlocked copy.')
        text = '\n\n'.join(page.extract_text() or '' for page in reader.pages)
        if not text.strip():
            raise ValueError('This PDF contains no readable text. Scanned documents need OCR.')
    elif suffix == '.docx':
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo('word/document.xml')
            if info.file_size > 25 * 1024 * 1024:
                raise ValueError('The document text is too large.')
            root = ET.fromstring(archive.read(info))
        namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        text = '\n'.join(''.join(p.itertext()) for p in root.findall('.//w:p', namespace))
    elif suffix in ('.txt', '.md', '.csv', '.log', '.html', '.htm'):
        raw = path.read_bytes()
        encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            text = raw.decode('cp1252')
        if suffix in ('.html', '.htm'):
            parser = HTMLText()
            parser.feed(text)
            text = ''.join(parser.parts)
    else:
        raise ValueError('Supported documents: PDF, DOCX, TXT, Markdown, CSV and HTML.')
    if len(text) > 2_000_000:
        raise ValueError('The document contains too much text. Open a smaller section.')
    return text.strip()


def speech_chunks(text, size=1500):
    # Prefer sentence boundaries while keeping every chunk bounded.
    text = re.sub(r'\s+', ' ', text).strip()
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = max(text.rfind('. ', start, end), text.rfind(' ', start, end))
            if boundary > start + size // 2:
                end = boundary + 1
        yield text[start:end].strip()
        start = end
        while start < len(text) and text[start].isspace():
            start += 1


class DocumentSignals(QObject):
    loaded = pyqtSignal(str)
    failed = pyqtSignal(str)


class DocumentJob(QRunnable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.signals = DocumentSignals()

    def run(self):
        try:
            self.signals.loaded.emit(extract_document(self.path))
        except Exception as error:
            self.signals.failed.emit(str(error))


class DocumentReader(QWidget):
    def __init__(self, parent=None, speech_engine=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.open_button = QPushButton('Open Document')
        self.open_button.clicked.connect(self.choose_document)
        row.addWidget(self.open_button)
        for label, callback in [('Read Aloud', self.read_aloud), ('Pause', self.pause),
                                ('Resume', self.resume), ('Stop', self.stop)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        controls = QHBoxLayout()
        controls.addWidget(QLabel('Voice'))
        self.voices = QComboBox()
        controls.addWidget(self.voices, 1)
        controls.addWidget(QLabel('Speech speed'))
        self.rate = QSlider(Qt.Orientation.Horizontal)
        self.rate.setRange(-70, 70)
        self.rate.setFixedWidth(150)
        controls.addWidget(self.rate)
        layout.addLayout(controls)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText('Open a document or paste text here. Select a passage to read only that passage.')
        layout.addWidget(self.text, 1)
        self.status = QLabel('PDF • DOCX • TXT • Markdown • CSV • HTML')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        engines = QTextToSpeech.availableEngines()
        engine = speech_engine or next((e for e in ('sapi', 'winrt') if e in engines), '')
        self.speech = QTextToSpeech(engine, self) if engine else QTextToSpeech(self)
        self.queue = deque()
        self.reading = False
        self.speech.stateChanged.connect(self._speech_state)
        self.speech.errorOccurred.connect(lambda reason, message: self._speech_error(message))
        self.voice_list = self.speech.availableVoices()
        for voice in self.voice_list:
            self.voices.addItem(f'{voice.name()} ({voice.locale().name()})')
        self.voices.currentIndexChanged.connect(self._voice_changed)
        self._voice_changed(self.voices.currentIndex())
        self.rate.valueChanged.connect(lambda value: self.speech.setRate(value / 100))
        if self.speech.state() == QTextToSpeech.State.Error:
            self.status.setText('Speech is unavailable. Install a Windows speech voice to enable read aloud.')

    def _voice_changed(self, index):
        if 0 <= index < len(self.voice_list):
            self.speech.setVoice(self.voice_list[index])

    def choose_document(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open Document', '', DOCUMENT_FILTER)
        if path:
            self.load_document(path)

    def load_document(self, path):
        if not self.open_button.isEnabled():
            return
        self.stop()
        self.open_button.setEnabled(False)
        self.status.setText(f'Loading {Path(path).name}…')
        self.job = DocumentJob(path)
        self.job.signals.loaded.connect(self._loaded)
        self.job.signals.failed.connect(self._failed)
        QThreadPool.globalInstance().start(self.job)

    @pyqtSlot(str)
    def _loaded(self, text):
        self.text.setPlainText(text)
        self.open_button.setEnabled(True)
        self.status.setText(f'{len(text):,} characters loaded. Click Read Aloud, or select a passage first.')

    @pyqtSlot(str)
    def _failed(self, error):
        self.open_button.setEnabled(True)
        self.status.setText(f'Could not open document: {error}')

    def read_aloud(self):
        selected = self.text.textCursor().selectedText().replace('\u2029', '\n')
        text = selected or self.text.toPlainText()
        self.stop()
        if not text.strip():
            self.status.setText('Open a document or enter text first.')
            return
        if self.speech.state() == QTextToSpeech.State.Error:
            self.status.setText('Speech is unavailable. Check your installed Windows voices.')
            return
        self.queue = deque(speech_chunks(text))
        self.reading = True
        self._next_chunk()

    def _next_chunk(self):
        if self.reading and self.queue:
            self.status.setText('Reading aloud…')
            self.speech.say(self.queue.popleft())
        elif self.reading:
            self.reading = False
            self.status.setText('Finished reading.')

    def _speech_state(self, state):
        if state == QTextToSpeech.State.Ready:
            self._next_chunk()

    def _speech_error(self, message):
        self.stop()
        self.status.setText(f'Speech error: {message}')

    def pause(self):
        self.speech.pause()

    def resume(self):
        self.speech.resume()

    def stop(self):
        self.reading = False
        self.queue.clear()
        self.speech.stop()
