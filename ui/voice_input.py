"""Record microphone input and transcribe it without blocking the window."""

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QUrl, Signal
from PySide6.QtMultimedia import QAudioInput, QMediaCaptureSession, QMediaDevices, QMediaFormat, QMediaRecorder


class VoiceRecorder(QObject):
    """Record a temporary WAV file using the system's default microphone."""

    recorded = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session = QMediaCaptureSession(self)
        self.audio_input = QAudioInput(self)
        self.recorder = QMediaRecorder(self)
        self.session.setAudioInput(self.audio_input)
        self.session.setRecorder(self.recorder)
        self.recorder.recorderStateChanged.connect(self._state_changed)
        self.recorder.errorOccurred.connect(self._error)
        self.path = None
        self.recording = False
        self._discard = False

    def start(self):
        """Start recording, or report that the microphone is unavailable."""
        if QMediaDevices.defaultAudioInput().isNull():
            self.failed.emit("No microphone is available. Check your audio input settings.")
            return
        media_format = QMediaFormat()
        media_format.setFileFormat(QMediaFormat.FileFormat.Wave)
        media_format.setAudioCodec(QMediaFormat.AudioCodec.Wave)
        if not media_format.isSupported(QMediaFormat.ConversionMode.Encode):
            self.failed.emit("Audio recording is not supported by the installed Qt multimedia backend.")
            return
        try:
            handle, self.path = tempfile.mkstemp(prefix="memento-voice-", suffix=".wav")
            os.close(handle)
        except OSError as exc:
            self.failed.emit(f"Could not create a temporary recording: {exc}")
            return
        self.recorder.setMediaFormat(media_format)
        self.recorder.setOutputLocation(QUrl.fromLocalFile(self.path))
        self.recording = True
        self._discard = False
        self.recorder.record()

    def stop(self, discard=False):
        """Stop recording and either deliver or discard the temporary file."""
        if self.recording:
            self._discard = discard
            self.recorder.stop()

    def _state_changed(self, state):
        if state != QMediaRecorder.RecorderState.StoppedState or not self.recording:
            return
        self.recording = False
        path, self.path = self.path, None
        if self._discard:
            Path(path).unlink(missing_ok=True)
        else:
            self.recorded.emit(path)

    def _error(self, error, message):
        if error == QMediaRecorder.Error.NoError:
            return
        self.recording = False
        if self.path:
            Path(self.path).unlink(missing_ok=True)
            self.path = None
        self.failed.emit(message or "Could not record audio from the microphone.")


class TranscriptionWorker(QThread):
    """Transcribe a recording on the CPU and remove its temporary file."""

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path
        self.text = ""
        self.error = ""

    def run(self):
        try:
            from speech_transcription import Transcriber

            self.text = Transcriber(device="cpu").transcribe(self.path, timestamps=False)
        except Exception as exc:
            self.error = str(exc)
        finally:
            Path(self.path).unlink(missing_ok=True)
