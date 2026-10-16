"""Local multimedia playback using Qt's installed codec backend."""
from pathlib import Path
import os
import sys
# The Qt wheels on Windows may omit FFmpeg's shared codec libraries.
# Use Windows Media Foundation if embedded VLC is unavailable.
if sys.platform == 'win32':
    os.environ.setdefault('QT_MEDIA_BACKEND', 'windows')
from PyQt6.QtCore import QUrl, Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                            QLabel, QFileDialog, QSlider, QComboBox, QListWidget)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaFormat
from PyQt6.QtMultimediaWidgets import QVideoWidget


class VideoSurface(QVideoWidget):
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.setFullScreen(False)
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.setFullScreen(not self.isFullScreen())


class MediaPlayerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.video = VideoSurface()
        self.backend = 'Qt'
        try:
            from vlc_backend import VLCPlayer
            self.player = VLCPlayer(self.video, self)
            self.backend = 'VLC'
        except (ImportError, OSError, RuntimeError):
            self.player = QMediaPlayer(self)
            self.player.setVideoOutput(self.video)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.7)
        if self.backend == 'VLC':
            self.player.setVolume(0.7)
            self.audio.volumeChanged.connect(self.player.setVolume)
            self.destroyed.connect(self.player.release)
        else:
            self.player.setAudioOutput(self.audio)
        layout.addWidget(self.video, 1)
        row = QHBoxLayout()
        for label, callback in [('Open Media', self.choose_files), ('Play / Pause', self.toggle_play),
                                ('Stop', self.stop), ('Full Screen', self.fullscreen)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        row.addWidget(QLabel('Speed'))
        self.speed = QComboBox()
        self.speed.addItems(['0.5×', '0.75×', '1×', '1.25×', '1.5×', '2×'])
        self.speed.setCurrentIndex(2)
        self.speed.currentTextChanged.connect(lambda text: self.player.setPlaybackRate(float(text[:-1])))
        row.addWidget(self.speed)
        row.addWidget(QLabel('Volume'))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setFixedWidth(110)
        self.volume.valueChanged.connect(lambda value: self.audio.setVolume(value / 100))
        row.addWidget(self.volume)
        layout.addLayout(row)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderMoved.connect(self.player.setPosition)
        layout.addWidget(self.seek)
        self.time = QLabel('00:00 / 00:00')
        layout.addWidget(self.time)
        self.playlist = QListWidget()
        self.playlist.setMaximumHeight(110)
        self.playlist.itemDoubleClicked.connect(lambda item: self.open_file(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.playlist)
        formats = QMediaFormat().supportedFileFormats(QMediaFormat.ConversionMode.Decode)
        names = ', '.join(QMediaFormat.fileFormatName(fmt) for fmt in formats)
        self.status = QLabel(f'{self.backend} player: open a video or audio file. Codec support depends on the installed media backend.' +
                             (f' Available containers: {names}' if names else ''))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.player.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
        self.player.positionChanged.connect(self._position_changed)
        self.player.errorOccurred.connect(lambda error, message: self.status.setText(
            f'Playback failed: {message}. This file may require a codec not available on this system.'))

    def choose_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, 'Open Video or Audio', '',
            'Media (*.mp4 *.mkv *.webm *.avi *.mov *.m4v *.wmv *.flv *.mpg *.mpeg *.ts *.m2ts *.ogv *.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.wma);;All files (*)')
        if files:
            for path in files:
                self.playlist.addItem(Path(path).name)
                self.playlist.item(self.playlist.count() - 1).setData(Qt.ItemDataRole.UserRole, path)
            self.open_file(files[0])

    def open_file(self, path, autoplay=True):
        self.status.setText(Path(path).name)
        self.player.setSource(QUrl.fromLocalFile(str(Path(path).resolve())))
        if autoplay:
            self.player.play()

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def stop(self):
        self.player.stop()
        self.video.setFullScreen(False)

    def fullscreen(self):
        self.video.setFullScreen(not self.video.isFullScreen())

    @staticmethod
    def timestamp(milliseconds):
        seconds = milliseconds // 1000
        return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}' if seconds >= 3600 else f'{seconds // 60:02}:{seconds % 60:02}'

    def _position_changed(self, position):
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        self.time.setText(f'{self.timestamp(position)} / {self.timestamp(self.player.duration())}')
