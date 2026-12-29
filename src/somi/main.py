"""Coordinate the wake, capture, conversation and playback stages."""

import json
import logging
import re
from time import perf_counter

import httpx
import sounddevice as sd
from openai import OpenAIError

from somi.capture import record_until_silence
from somi.llm import ChatError, chat
from somi.play import play
from somi.sentences import split_sentences
from somi.stt import transcribe
from somi.tts import get_tts_backend
from somi.tts.base import TTSEngine
from somi.wake import listen_for_wake_word

logger = logging.getLogger(__name__)


class EventFormatter(logging.Formatter):
    """Restrict console events to operational fields, excluding conversation data."""

    def format(self, record):
        event = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for key in ("stage", "error", "status", "elapsed_ms"):
            value = getattr(record, key, None)
            if value is not None:
                event[key] = value
        return json.dumps(event)


def sanitize_for_speech(text: str) -> str:
    text = re.sub(r"[^\w\s.,!?;:'\"\-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def run_turn(tts: TTSEngine) -> None:
    start = perf_counter()
    stage = "capture"
    try:
        audio = record_until_silence()
        if not audio.size:
            logger.info("no_speech")
            return
        stage = "transcription"
        text = transcribe(audio).strip()
        if not text:
            logger.info("empty_transcript")
            return
        stage = "chat"
        sentences = split_sentences(sanitize_for_speech(chat(text)))
        if not sentences:
            logger.info("no_speakable_reply")
            return
        for sentence in sentences:
            stage = "synthesis"
            wav, rate = tts.synthesize(sentence)
            stage = "playback"
            play(wav, rate)
    except (OpenAIError, ChatError, httpx.HTTPError, sd.PortAudioError) as exc:
        logger.warning("turn_failed", extra={
            "stage": stage,
            "error": type(exc).__name__,
            "status": getattr(exc, "status_code", None),
        })
        return
    logger.info("turn_complete", extra={"elapsed_ms": round((perf_counter() - start) * 1000)})


def main() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(EventFormatter())
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    tts = get_tts_backend()
    try:
        while True:
            logger.info("listening_for_wake_word")
            listen_for_wake_word()
            logger.info("recording")
            run_turn(tts)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
