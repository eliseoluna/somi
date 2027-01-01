"""Bounded, ordered speech pipeline. Only the caller touches playback."""

from queue import Empty, Full, Queue
from threading import BoundedSemaphore, Event, Lock, Thread
from time import perf_counter

from somi import dev
from somi.sentences import split_ready, split_sentences
from somi.speech_normalizer import clean_chunk, normalize_sentence
from somi.tts import remote

# A cancelled native synthesis call may still be returning on the previous turn.
_engine_lock = Lock()
# Each HTTP call owns its client. Allow one replacement alongside a stale
# request without building an unbounded queue on a stalled server.
_remote_slots = BoundedSemaphore(2)


class PipelineError(Exception):
    def __init__(self, stage, error):
        super().__init__(stage)
        self.stage = stage
        self.error = error


def spoken_sentences(chunks):
    # Retain the last fragment until lookahead resolves decimals and initials.
    pending = ""
    for chunk in chunks:
        pending += clean_chunk(chunk)
        if any(mark in pending for mark in ".!?"):
            ready, pending = split_ready(pending)
            yield from map(normalize_sentence, ready)
    yield from map(normalize_sentence, split_sentences(pending))


def speak(chunks, tts, play, listen, timings, captured, *, check=None):
    """Read ahead while synthesizing and playing. Drop queued work on exit."""
    if check:
        check()
    cancelled = Event()
    sentences = Queue(maxsize=2)
    audio = Queue(maxsize=1)

    def send(queue, item):
        while not cancelled.is_set():
            try:
                queue.put(item, timeout=.05)
                return True
            except Full:
                continue
        return False

    def tokens():
        requested = perf_counter()
        if cancelled.is_set():
            return
        for chunk in chunks:
            if cancelled.is_set():
                return
            if chunk and "first_token_ms" not in timings:
                timings["first_token_ms"] = round((perf_counter() - requested) * 1000)
            yield chunk

    def read():
        try:
            for sentence in spoken_sentences(tokens()):
                if not send(sentences, sentence):
                    return
            send(sentences, None)
        except Exception as error:
            send(sentences, PipelineError("chat", error))
        finally:
            if hasattr(chunks, "close"):
                chunks.close()

    def synthesize():
        try:
            while not cancelled.is_set():
                try:
                    item = sentences.get(timeout=.05)
                except Empty:
                    continue
                if item is None or isinstance(item, PipelineError):
                    send(audio, item)
                    return
                gate = _remote_slots if tts is remote else _engine_lock
                if not gate.acquire(blocking=tts is not remote):
                    raise TimeoutError("Remote speech is busy.")
                try:
                    if cancelled.is_set():
                        return
                    started = perf_counter()
                    wav = tts.synthesize(item)
                    if "first_audio_ms" not in timings:
                        ready = perf_counter()
                        timings["first_synthesis_ms"] = round((ready - started) * 1000)
                        timings["first_audio_ms"] = round((ready - captured) * 1000)
                finally:
                    gate.release()
                if not send(audio, wav):
                    return
        except Exception as error:
            send(audio, PipelineError("synthesis", error))

    reader = Thread(target=dev.reader(read, cancelled), daemon=True, name="somi-chat")
    producer = Thread(target=synthesize, daemon=True, name="somi-synthesis")
    reader.start()
    producer.start()
    spoke = False
    try:
        while True:
            if check:
                check()
            try:
                item = audio.get(timeout=.05 if listen is None else 0)
            except Empty:
                if listen is not None:
                    listen()
                continue
            if item is None:
                return spoke
            if isinstance(item, PipelineError):
                raise item
            if not spoke:
                dev.show("First audio ready", f"{timings['first_audio_ms']} ms after capture")
                timings["playback_dispatch_ms"] = round((perf_counter() - captured) * 1000)
            if listen is None:
                play(*item)
            else:
                play(*item, listen=listen)
            spoke = True
    finally:
        cancelled.set()
        # Resume microphone reads immediately. Each worker has its own queues
        # and exits on cancellation when its current blocking call returns.
