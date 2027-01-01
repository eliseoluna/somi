"""Coordinate the wake, capture, conversation and playback stages."""

import json
from contextlib import nullcontext
import logging
import math
import sqlite3
from time import perf_counter

import httpx
import sounddevice as sd
import soundfile as sf
from openai import OpenAIError

from somi import dev, settings
from somi.calendar.voice import VoiceCalendar
from somi.capture import microphone, record_until_silence
from somi.devices import configure_input, recover_input
from somi.llm import ChatError, reset_weather, stream_chat, weather_context
from somi.play import Interrupted, monitor_response, play
from somi.pipeline import PipelineError, speak
from somi.reminders import AlertDue, Reminders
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
        for key in ("stage", "error", "status", "elapsed_ms", "capture_ms", "transcription_ms",
                    "first_token_ms", "first_synthesis_ms", "first_audio_ms", "playback_dispatch_ms"):
            value = getattr(record, key, None)
            if value is not None:
                event[key] = value
        return json.dumps(event)


def is_stop_command(text: str) -> bool:
    words = " ".join(text.casefold().split()).rstrip(".!?").rstrip()
    return words in {"stop", "never mind", "nevermind", "go to sleep"}


def run_turn(tts: TTSEngine, start_timeout_sec=4.0, *, first=False, reminders=None, calendar=None) -> bool:
    calendar = calendar or VoiceCalendar()
    audio = None
    start = None
    if first:
        with microphone(blocksize=WAKE_FRAME) as stream:
            recent = listen_for_wake_word(stream=stream, check_due=reminders.check if reminders else None)
            start = perf_counter()
            logger.info("recording")
            audio = record_until_silence(
                stream=stream, preroll=recent, start_timeout_sec=start_timeout_sec
            )
    while True:
        try:
            return _respond(tts, audio, start_timeout_sec, start, reminders, calendar)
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


def _respond(tts, audio, start_timeout_sec, start, reminders, calendar):
    measure_capture = audio is None or start is not None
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
        timings = {}
        if measure_capture:
            timings["capture_ms"] = round((captured - start) * 1000)
        try:
            text = transcribe(audio).strip()
        except (RuntimeError, ValueError, OSError) as exc:
            return _failed(stage, exc)
        timings["transcription_ms"] = round((perf_counter() - captured) * 1000)
        if not text:
            logger.info("empty_transcript")
            return False
        if is_stop_command(text):
            if reminders:
                reminders.commands.pending = None
            dev.show("Route", "local stop command")
            logger.info("returning_to_wake")
            return False
        # A scheduling command is executed once on the foreground thread.
        # Never give the provider or a cancelled stream access to the schedule.
        reply = reminders.handle(text) if reminders else None
        weather, weather_active = weather_context()
        turn = calendar.route(text, weather_active=weather_active) if not reply else None
        stage = "chat"
        if turn:
            dev.show("Route", f"local calendar ({turn.query.kind})")
            response = nullcontext(turn.chunks(tts, weather))
        else:
            calendar.clear()
            dev.show("You", text)
            if reply:
                dev.show("Route", "local schedule")
            response = nullcontext([reply]) if reply else stream_chat(text)
        spoke = False
        try:
            with response as chunks, monitor_response() as listen:
                stage = "playback"
                spoke = speak(chunks, tts, play, listen, timings, captured)
        finally:
            if reminders and not spoke:
                reminders.commands.pending = None
                reminders.commands.last_kind = None
        if reply and spoke:
            dev.show("Somi", reply)
        if not spoke:
            logger.info("no_speakable_reply")
            return False
        if turn or reply:
            reset_weather(home=bool(turn and turn.query.kind == "weather" and turn.prior.instant))
        if turn and turn.query.kind not in ("help", "weather"):
            calendar.previous = turn.query
            calendar.focus = turn.result
    except PipelineError as failure:
        # Leave the chat context before handling failures so history rolls back.
        return _failed(failure.stage, failure.error)
    except (OpenAIError, ChatError, httpx.HTTPError, json.JSONDecodeError, sf.SoundFileError) as exc:
        return _failed(stage, exc)
    timings["elapsed_ms"] = round((perf_counter() - start) * 1000)
    logger.info("turn_complete", extra=timings)
    return True


def _deliver(tts, reminders):
    def announce(message):
        dev.show("Alert", message)
        try:
            return speak([message], tts, play, None, {}, perf_counter())
        except PipelineError as exc:
            return _failed("announcement", exc.error)
        except (RuntimeError, OSError, ValueError, sf.SoundFileError) as exc:
            return _failed("announcement", exc)

    try:
        reminders.pending_audio(announce)
    except (OSError, sqlite3.Error) as exc:
        _failed("schedule", exc)


def conversation(tts, follow_up_sec, *, wait_for_wake=False, reminders=None):
    reset_weather()
    if reminders:
        reminders.commands.last_kind = None
    calendar = VoiceCalendar()
    completed = run_turn(tts, first=wait_for_wake, reminders=reminders, calendar=calendar)
    while completed and follow_up_sec:
        timeout = follow_up_sec
        if reminders:
            _deliver(tts, reminders)
            timeout = min(timeout, reminders.next_due - reminders.clock())
            if timeout <= 0:
                break
        logger.info("listening_for_follow_up")
        completed = run_turn(tts, timeout, reminders=reminders, calendar=calendar)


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
    reminders = None
    if settings.get("tools", "mode") in ("auto", "local", "enabled"):
        reminders = Reminders(settings.config_dir() / "reminders.sqlite3")
    try:
        try:
            configure_input()
        except sd.PortAudioError:
            recover_input(logger)
        while True:
            try:
                if reminders:
                    _deliver(tts, reminders)
                logger.info("listening_for_wake_word")
                conversation(tts, follow_up, wait_for_wake=True, reminders=reminders)
            except AlertDue:
                continue
            except sd.PortAudioError:
                # Unwind all input/output contexts before refreshing devices.
                recover_input(logger)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
