"""Optional embedded VLC playback with the small API used by our media tab."""
import sys
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer


class VLCPlayer(QObject):
    durationChanged = pyqtSignal(int)
    positionChanged = pyqtSignal(int)
    errorOccurred = pyqtSignal(object, str)

    def __init__(self, video, parent=None):
        super().__init__(parent)
        import vlc
        self.vlc = vlc
        self.instance = vlc.Instance('--no-video-title-show', '--quiet')
        if self.instance is None:
            raise RuntimeError('VLC could not be initialized')
        self.native = self.instance.media_player_new()
        handle = int(video.winId())
        if sys.platform == 'win32':
            self.native.set_hwnd(handle)
        elif sys.platform == 'darwin':
            self.native.set_nsobject(handle)
        else:
            self.native.set_xwindow(handle)
        self.media = None
        self._rate = 1.0
        self._duration = 0
        self._error = QMediaPlayer.Error.NoError
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(100)

    def setSource(self, url):
        self.stop()
        if self.media:
            self.media.release()
            self.media = None
        self._duration = 0
        self._error = QMediaPlayer.Error.NoError
        self.durationChanged.emit(0)
        if url.isEmpty():
            self.native.set_media(None)
            return
        self.media = self.instance.media_new(url.toLocalFile())
        self.native.set_media(self.media)
        self.media.parse_with_options(self.vlc.MediaParseFlag.local, 5000)

    def play(self):
        self.native.play()
        self.native.set_rate(self._rate)

    def pause(self):
        self.native.set_pause(1)

    def stop(self):
        self.native.stop()

    def playbackState(self):
        state = self.native.get_state()
        if state == self.vlc.State.Playing:
            return QMediaPlayer.PlaybackState.PlayingState
        if state == self.vlc.State.Paused:
            return QMediaPlayer.PlaybackState.PausedState
        return QMediaPlayer.PlaybackState.StoppedState

    def setPlaybackRate(self, rate):
        self._rate = rate
        self.native.set_rate(rate)

    def playbackRate(self):
        return self._rate

    def setVolume(self, volume):
        self.native.audio_set_volume(round(volume * 100))

    def setPosition(self, position):
        self.native.set_time(position)

    def position(self):
        return max(0, self.native.get_time())

    def duration(self):
        return self._duration

    def error(self):
        return self._error

    def _poll(self):
        duration = max(0, self.native.get_length(), self.media.get_duration() if self.media else 0)
        if duration != self._duration:
            self._duration = duration
            self.durationChanged.emit(duration)
        self.positionChanged.emit(self.position())
        if self.native.get_state() == self.vlc.State.Error and self._error == QMediaPlayer.Error.NoError:
            self._error = QMediaPlayer.Error.FormatError
            self.errorOccurred.emit(self._error, 'VLC could not decode this media file')

    def release(self):
        self.timer.stop()
        self.native.stop()
        self.native.release()
        if self.media:
            self.media.release()
            self.media = None
        self.instance.release()
