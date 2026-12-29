"""Coordinate the wake, capture, conversation and playback stages."""

import json
import logging
import math
import re
from time import perf_counter

import httpx
import sounddevice as sd
from openai import OpenAIError

from somi import settings
from somi.capture import record_until_silence
from somi.llm import ChatError, stream_chat
from somi.play import Interrupted, play
from somi.sentences import split_ready, split_sentences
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


def spoken_sentences(chunks):
    # Retain the last fragment until lookahead resolves decimals and initials.
    pending = ""
    for chunk in chunks:
        pending += re.sub(r"[^\w\s.,!?;:'\"\-]", " ", chunk)
        if any(mark in pending for mark in ".!?"):
            ready, pending = split_ready(pending)
            yield from ready
    yield from split_sentences(pending)


def run_turn(tts: TTSEngine, start_timeout_sec=4.0) -> bool:
    audio = None
    while True:
        try:
            return _respond(tts, audio, start_timeout_sec)
        except Interrupted as interruption:
            logger.info("interrupted")
            audio = interruption.audio


def _respond(tts, audio, start_timeout_sec):
    start = perf_counter()
    stage = "capture"
    try:
        if audio is None:
            audio = record_until_silence(start_timeout_sec=start_timeout_sec)
        if not audio.size:
            logger.info("no_speech")
            return False
        stage = "transcription"
        text = transcribe(audio).strip()
        if not text:
            logger.info("empty_transcript")
            return False
        stage = "chat"
        spoke = False
        with stream_chat(text) as chunks:
            for sentence in spoken_sentences(chunks):
                stage = "synthesis"
                wav, rate = tts.synthesize(sentence)
                stage = "playback"
                play(wav, rate)
                spoke = True
                stage = "chat"
        if not spoke:
            logger.info("no_speakable_reply")
            return False
    except (OpenAIError, ChatError, httpx.HTTPError, json.JSONDecodeError, sd.PortAudioError) as exc:
        logger.warning("turn_failed", extra={
            "stage": stage,
            "error": type(exc).__name__,
            "status": getattr(exc, "status_code", None),
        })
        return False
    logger.info("turn_complete", extra={"elapsed_ms": round((perf_counter() - start) * 1000)})
    return True


def conversation(tts, follow_up_sec):
    logger.info("recording")
    timeout = 4.0
    while run_turn(tts, timeout) and follow_up_sec:
        logger.info("listening_for_follow_up")
        timeout = follow_up_sec


def main() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(EventFormatter())
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    follow_up = float(settings.get("audio", "follow_up_sec"))
    if not math.isfinite(follow_up) or not 0 <= follow_up <= 20:
        raise ValueError("audio.follow_up_sec must be between 0 and 20.")
    tts = get_tts_backend()
    try:
        while True:
            logger.info("listening_for_wake_word")
            listen_for_wake_word()
            conversation(tts, follow_up)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
