"""Coordinate the wake, capture, conversation and playback stages."""

if __name__ == "__main__":
    from somi.launch import main as launch

    launch()
    raise SystemExit

import json
from contextlib import nullcontext
import logging
import math
import sqlite3
from time import perf_counter
import webbrowser

import httpx
import sounddevice as sd
import soundfile as sf
from openai import OpenAIError

from somi import dev, settings
from somi.calendar.voice import VoiceCalendar
from somi.capture import microphone, record_until_silence
from somi.devices import configure_input, recover_input
from somi.lifecycle import SpeechMuted, TurnCancelled
from somi.llm import ChatError, reset_weather, stream_chat, weather_context
from somi.play import Interrupted, monitor_response, play
from somi.pipeline import PipelineError, speak
from somi.reminders import AlertDue, Reminders
from somi.stt import transcribe
from somi.tools.web_search import WebConversation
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


def run_turn(tts: TTSEngine, start_timeout_sec=4.0, *,
             first=False, reminders=None, calendar=None, control=None, search=None) -> bool:
    calendar = calendar or VoiceCalendar()
    search = search or WebConversation()
    audio = None
    start = None
    if control:
        control.check()
    if first:
        def check_due():
            control.check()
            if reminders and not control.muted:
                reminders.check()

        due = check_due if control else reminders.check if reminders else None
        options = {"check": control.check} if control else {}
        with microphone(blocksize=WAKE_FRAME) as stream:
            recent = listen_for_wake_word(stream=stream, check_due=due, **options)
            start = perf_counter()
            if control:
                control.phase("listening")
            logger.info("recording")
            audio = record_until_silence(
                stream=stream, preroll=recent, start_timeout_sec=start_timeout_sec, **options
            )
    while True:
        try:
            return _respond(tts, audio, start_timeout_sec, start, reminders, calendar, control, search)
        except Interrupted as interruption:
            dev.show("Turn", "interrupted")
            logger.info("interrupted")
            audio = interruption.audio
            start = None


def _failed(stage, error, control=None):
    if control:
        control.phase("error")
    dev.show("Failure", f"{stage} ({type(error).__name__})")
    logger.warning("turn_failed", extra={
        "stage": stage,
        "error": type(error).__name__,
        "status": getattr(error, "status_code", None),
    })
    return False


def _respond(tts, audio, start_timeout_sec, start, reminders, calendar, control, search):
    measure_capture = audio is None or start is not None
    if start is None:
        start = perf_counter()
    stage = "capture"
    try:
        if audio is None:
            options = {"check": control.check} if control else {}
            if control:
                control.phase("listening")
            audio = record_until_silence(start_timeout_sec=start_timeout_sec, **options)
        if not audio.size:
            logger.info("no_speech")
            return False
        stage = "transcription"
        captured = perf_counter()
        if control:
            control.check()
            control.phase("thinking")
        timings = {}
        if measure_capture:
            timings["capture_ms"] = round((captured - start) * 1000)
        try:
            text = transcribe(audio).strip()
        except (RuntimeError, ValueError, OSError) as exc:
            return _failed(stage, exc, control)
        timings["transcription_ms"] = round((perf_counter() - captured) * 1000)
        if control:
            control.check()
        if not text:
            logger.info("empty_transcript")
            return False
        if is_stop_command(text):
            if reminders:
                reminders.commands.pending = None
            search.clear_subject()
            dev.show("Route", "local stop command")
            logger.info("returning_to_wake")
            return False
        # A scheduling command is executed once on the foreground thread.
        # Never give the provider or a cancelled stream access to the schedule.
        reply = reminders.handle(text) if reminders else None
        browser_url = search.browser.take("" if reply else text)
        if browser_url:
            if control:
                control.check()
            try:
                opened = webbrowser.open(browser_url, new=2)
            except (OSError, webbrowser.Error):
                opened = False
            reply = "I opened the search in your browser." if opened else "I couldn’t open your browser."
        weather, weather_active = weather_context()
        turn = calendar.route(text, weather_active=weather_active) if not reply else None
        web = search.route(text) if not (turn or reply) else None
        search.clear_subject()
        stage = "chat"
        if turn:
            dev.show("Route", f"local calendar ({turn.query.kind})")
            response = nullcontext(turn.chunks(tts, weather))
        elif web is not None:
            calendar.clear()
            dev.show("Route", "public web lookup")
            response = nullcontext(web.chunks(control.check if control else None))
        else:
            calendar.clear()
            dev.show("You", text)
            if reply:
                dev.show("Route", "browser handoff" if browser_url else "local schedule")
            response = nullcontext([reply]) if reply else stream_chat(text)
        spoke = False
        options = {"check": control.check} if control else {}
        try:
            with response as chunks, monitor_response(**options) as listen:
                stage = "playback"
                output = _controlled_play(control) if control else play
                spoke = speak(chunks, tts, output, listen, timings, captured, **options)
                if control:
                    control.check()
        finally:
            if reminders and not spoke:
                reminders.commands.pending = None
                reminders.commands.last_kind = None
        if reply and spoke:
            dev.show("Somi", reply)
        if not spoke:
            logger.info("no_speakable_reply")
            return False
        if web is not None and web.answer:
            search.remember(web)
            if web.browser_url:
                search.browser.offer(web.browser_url)
            if control:
                control.record_conversation(text, web.answer, sources=web.sources, browser_url=web.browser_url)
        if turn or reply or web:
            reset_weather(home=bool(turn and turn.query.kind == "weather" and turn.prior.instant))
        if turn and turn.query.kind not in ("help", "weather"):
            calendar.previous = turn.query
            calendar.focus = turn.result
    except PipelineError as failure:
        # Leave the chat context before handling failures so history rolls back.
        return _failed(failure.stage, failure.error, control)
    except (OpenAIError, ChatError, httpx.HTTPError, json.JSONDecodeError, sf.SoundFileError) as exc:
        return _failed(stage, exc, control)
    timings["elapsed_ms"] = round((perf_counter() - start) * 1000)
    if control:
        control.record_timings(timings)
    logger.info("turn_complete", extra=timings)
    return True


def _controlled_play(control, *, alert=False):
    def output(wav, rate, listen=None):
        try:
            control.check_output()
            control.phase("speaking")
            play(wav, rate, listen=listen, check=control.check_output)
        except SpeechMuted:
            if alert:
                raise
            control.phase("thinking")
    return output


def _deliver(tts, reminders, control=None):
    if control and control.muted:
        return

    def announce(message):
        dev.show("Alert", message)
        try:
            output = _controlled_play(control, alert=True) if control else play
            options = {"check": control.check_output} if control else {}
            return speak([message], tts, output, None, {}, perf_counter(), **options)
        except SpeechMuted:
            return False
        except PipelineError as exc:
            return _failed("announcement", exc.error, control)
        except (RuntimeError, OSError, ValueError, sf.SoundFileError) as exc:
            return _failed("announcement", exc, control)

    try:
        reminders.pending_audio(announce)
    except (OSError, sqlite3.Error) as exc:
        _failed("schedule", exc, control)


def conversation(tts, follow_up_sec, *, wait_for_wake=False, reminders=None, control=None, search=None):
    reset_weather()
    if reminders:
        reminders.commands.last_kind = None
    calendar = VoiceCalendar()
    search = search or WebConversation()
    search.browser.url = ""
    completed = run_turn(tts, first=wait_for_wake, reminders=reminders, calendar=calendar, control=control,
                         search=search)
    while completed and follow_up_sec:
        timeout = follow_up_sec
        if reminders:
            _deliver(tts, reminders, control)
            if not control or not control.muted:
                timeout = min(timeout, reminders.next_due - reminders.clock())
                if timeout <= 0:
                    break
        logger.info("listening_for_follow_up")
        completed = run_turn(tts, timeout, reminders=reminders, calendar=calendar, control=control, search=search)


def main(control=None) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(EventFormatter())
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    follow_up = float(settings.get("audio", "follow_up_sec"))
    if not math.isfinite(follow_up) or not 0 <= follow_up <= 20:
        raise ValueError("audio.follow_up_sec must be between 0 and 20.")
    tts = get_tts_backend()
    search = WebConversation()
    reminders = None
    if settings.get("tools", "mode") in ("auto", "local", "enabled"):
        reminders = Reminders(settings.config_dir() / "reminders.sqlite3")
    if control:
        control.set_reminders(reminders)

    def recovery_wait(seconds):
        control.wait(seconds)
        control.check()

    configured = recovering = False
    try:
        while True:
            try:
                if control and not control.begin():
                    if reminders:
                        _deliver(tts, reminders, control)
                    control.wait(.25)
                    continue
                if recovering:
                    options = {"wait": recovery_wait} if control else {}
                    recover_input(logger, **options)
                    configured, recovering = True, False
                if not configured:
                    configure_input()
                    configured = True
                if reminders:
                    _deliver(tts, reminders, control)
                if control:
                    control.check()
                    control.phase("waiting")
                logger.info("listening_for_wake_word")
                conversation(tts, follow_up, wait_for_wake=True, reminders=reminders, control=control, search=search)
            except AlertDue:
                continue
            except TurnCancelled:
                search.clear_subject()
                if control.stopping:
                    break
                if reminders:
                    reminders.commands.pending = None
                    reminders.commands.last_kind = None
            except sd.PortAudioError:
                # Unwind all input/output contexts before refreshing devices.
                search.clear_subject()
                recovering = True
                if control:
                    control.phase("error")
    except KeyboardInterrupt:
        pass
    finally:
        if control:
            control.stop()
        logger.info("stopped")
