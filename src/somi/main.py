"""Coordinate the wake, capture, conversation and playback stages."""

import json
import logging
import math
from time import perf_counter

import httpx
import sounddevice as sd
import soundfile as sf
from openai import OpenAIError

from somi import dev, settings
from somi.capture import microphone, record_until_silence
from somi.devices import configure_input, recover_input
from somi.llm import ChatError, stream_chat
from somi.play import Interrupted, monitor_response, play
from somi.pipeline import PipelineError, speak
from somi.stt import transcribe
from somi.tts import get_tts_backend
from somi.tts.base import TTSEngine
from somi.wake import FRAME as WAKE_FRAME, listen_for_wake_word

logger = logging.getLogger(__name__)


class EventFormatter(logging.Formatter):
    """Restrict console events to operational fields, excluding conversation data."""

    def format(self, record):
        event = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for key in ("stage", "error", "status", "elapsed_ms", "transcription_ms",
                    "first_token_ms", "first_synthesis_ms", "first_audio_ms"):
            value = getattr(record, key, None)
            if value is not None:
                event[key] = value
        return json.dumps(event)


def is_stop_command(text: str) -> bool:
    words = " ".join(text.casefold().split()).rstrip(".!?").rstrip()
    return words in {"stop", "never mind", "nevermind", "go to sleep"}


def run_turn(tts: TTSEngine, start_timeout_sec=4.0, *, first=False) -> bool:
    audio = None
    start = None
    if first:
        with microphone(blocksize=WAKE_FRAME) as stream:
            recent = listen_for_wake_word(stream=stream)
            start = perf_counter()
            logger.info("recording")
            audio = record_until_silence(
                stream=stream, preroll=recent, start_timeout_sec=start_timeout_sec
            )
    while True:
        try:
            return _respond(tts, audio, start_timeout_sec, start)
        except Interrupted as interruption:
            dev.show("Turn", "interrupted")
            logger.info("interrupted")
            audio = interruption.audio
            start = None


def _failed(stage, error):
    dev.show("Failure", f"{stage} ({type(error).__name__})")
    logger.warning("turn_failed", extra={
        "stage": stage,
        "error": type(error).__name__,
        "status": getattr(error, "status_code", None),
    })
    return False


def _respond(tts, audio, start_timeout_sec, start=None):
    if start is None:
        start = perf_counter()
    stage = "capture"
    try:
        if audio is None:
            audio = record_until_silence(start_timeout_sec=start_timeout_sec)
        if not audio.size:
            logger.info("no_speech")
            return False
        stage = "transcription"
        captured = perf_counter()
        try:
            text = transcribe(audio).strip()
        except (RuntimeError, ValueError, OSError) as exc:
            return _failed(stage, exc)
        timings = {"transcription_ms": round((perf_counter() - captured) * 1000)}
        if not text:
            logger.info("empty_transcript")
            return False
        dev.show("You", text)
        if is_stop_command(text):
            dev.show("Route", "local stop command")
            logger.info("returning_to_wake")
            return False
        stage = "chat"
        with stream_chat(text) as chunks, monitor_response() as listen:
            stage = "playback"
            spoke = speak(chunks, tts, play, listen, timings, captured)
        if not spoke:
            logger.info("no_speakable_reply")
            return False
    except PipelineError as failure:
        # Leave the chat context before handling failures so history rolls back.
        return _failed(failure.stage, failure.error)
    except (OpenAIError, ChatError, httpx.HTTPError, json.JSONDecodeError, sf.SoundFileError) as exc:
        return _failed(stage, exc)
    timings["elapsed_ms"] = round((perf_counter() - start) * 1000)
    logger.info("turn_complete", extra=timings)
    return True


def conversation(tts, follow_up_sec, *, wait_for_wake=False):
    completed = run_turn(tts, first=wait_for_wake)
    while completed and follow_up_sec:
        logger.info("listening_for_follow_up")
        completed = run_turn(tts, follow_up_sec)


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
        try:
            configure_input()
        except sd.PortAudioError:
            recover_input(logger)
        while True:
            try:
                logger.info("listening_for_wake_word")
                conversation(tts, follow_up, wait_for_wake=True)
            except sd.PortAudioError:
                # Unwind all input/output contexts before refreshing devices.
                recover_input(logger)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
