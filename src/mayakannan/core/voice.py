"""Optional non-blocking local text-to-speech using PySide6 QtTextToSpeech."""

from __future__ import annotations

import logging
import re

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)

_MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")


def contains_malayalam(text: str) -> bool:
    return bool(_MALAYALAM_RE.search(text))


class LocalVoiceService(QObject):
    """Non-blocking system TTS wrapper with text-only fallback and honest locale checks."""

    speaking_changed = Signal(bool)
    status_message = Signal(str)

    def __init__(
        self,
        *,
        engine_name: str | None = None,
        enabled: bool = False,
        volume: float = 0.7,
        rate: float = 0.0,
        voice_name: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._enabled = bool(enabled)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._rate = max(-1.0, min(1.0, float(rate)))
        self._voice_name = voice_name
        self._tts = None
        self._available = False
        self._init_engine(engine_name)

    def _init_engine(self, engine_name: str | None) -> None:
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            tts = QTextToSpeech(engine_name, self) if engine_name else QTextToSpeech(self)
            tts.stateChanged.connect(self._on_state_changed)
            self._tts = tts
            self._available = True
            self._apply_settings()
        except Exception as exc:
            logger.warning("Local TTS unavailable; running text-only fallback: %s", exc)
            self._tts = None
            self._available = False

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def available_voices(self) -> list[tuple[str, str]]:
        """Return list of (voice_name, locale_tag) installed on this system."""
        if not self._tts:
            return []
        try:
            return [(v.name(), v.locale().name()) for v in self._tts.availableVoices()]
        except Exception:
            return []

    def has_malayalam_voice(self) -> bool:
        return any(loc.lower().startswith("ml") for _, loc in self.available_voices())

    def configure(
        self,
        *,
        enabled: bool,
        volume: float,
        rate: float,
        voice_name: str | None = None,
    ) -> None:
        self._enabled = bool(enabled)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._rate = max(-1.0, min(1.0, float(rate)))
        self._voice_name = voice_name
        if not self._enabled:
            self.stop()
        self._apply_settings()

    def _apply_settings(self) -> None:
        if not self._tts:
            return
        try:
            self._tts.setVolume(self._volume)
            self._tts.setRate(self._rate)
            if self._voice_name:
                for voice in self._tts.availableVoices():
                    if voice.name() == self._voice_name:
                        self._tts.setVoice(voice)
                        break
        except Exception as exc:
            logger.debug("Unable to apply TTS settings: %s", exc)

    def speak(self, text: str, *, force: bool = False) -> bool:
        """Speak text non-blocking. Returns True if playback was dispatched."""
        if (not self._enabled and not force) or not text.strip():
            return False
        if not self._tts or not self._available:
            self.status_message.emit("Voice engine unavailable — showing text only.")
            return False

        if contains_malayalam(text) and not self.has_malayalam_voice():
            msg = "No Malayalam voice installed on Windows — displaying text only."
            logger.info(msg)
            self.status_message.emit(msg)
            return False

        try:
            self._apply_settings()
            self._tts.stop()
            self._tts.say(text)
            return True
        except Exception as exc:
            logger.warning("TTS playback failed: %s", exc)
            self.status_message.emit("Speech playback failed — continuing text-only.")
            return False

    def stop(self) -> None:
        if not self._tts:
            return
        try:
            self._tts.stop()
        except Exception:
            pass

    def _on_state_changed(self, state) -> None:
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            speaking = state == QTextToSpeech.State.Speaking
            self.speaking_changed.emit(speaking)
        except Exception:
            pass
