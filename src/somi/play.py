"""Playback for Somi using sounddevice"""

import io
from contextlib import contextmanager
from time import sleep

import numpy as np
import sounddevice as sd
import soundfile as sf
from scipy.signal import resample_poly

from somi import settings
from somi.capture import Utterance, microphone, read_frame


class Interrupted(Exception):
    """A replacement utterance captured while the assistant was speaking."""

    def __init__(self, audio):
        super().__init__("Speech interrupted")
        self.audio = audio


class _SpeechStarted(Exception):
    pass


@contextmanager
def monitor_response(*, check=None):
    """Use one detector and input stream across generation, synthesis and output."""
    if settings.get("audio", "interruptible").lower() != "true":
        yield None
        return

    speech = Utterance(onset_frames=5, threshold=0.75)
    options = {"check": check} if check else {}
    with microphone() as stream:
        def listen():
            speech.feed(read_frame(stream, **options))
            if speech.frames:
                raise _SpeechStarted

        try:
            yield listen
        except _SpeechStarted:
            # Output and queued work have stopped. Keep recording the same input.
            raise Interrupted(speech.finish(stream, check=check)) from None


def _device_sample_rate() -> int | None:
    """Best-effort device sample rate; None if underterminable."""
    try:
        return int(sd.query_devices(kind="output")["default_samplerate"])
    except Exception:
        return None


def play(wav_bytes: bytes, sample_rate: int, listen=None, *, check=None) -> None:
    audio, sample_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
    if not audio.size:
        raise sf.SoundFileError("Empty audio response")

    # Resample once up front so the OS does zero real-time resampling
    # Kokoro outputs 24kHz; most devices run 44.1/48kHz. Converting here
    # (instead of letting PipeWire do it live under load) is what makes
    # playback stable even when other audio is playing.
    device_rate = _device_sample_rate()
    if device_rate and device_rate != sample_rate:
        gcd = np.gcd(device_rate, sample_rate)
        audio = resample_poly(audio, device_rate // gcd, sample_rate // gcd)
        audio = audio.astype(np.float32)
        sample_rate = device_rate

    if check:
        check()
    sd.play(audio, samplerate=sample_rate, blocksize=4096, latency="high")
    if listen is None and check is None:
        sd.wait()
        return

    output = sd.get_stream()
    try:
        while output.active:
            if check:
                check()
            if listen is None:
                sleep(.01)
            else:
                listen()
    except BaseException:
        output.abort()
        raise
    finally:
        sd.stop()
