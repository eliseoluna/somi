"""Streaming speech detection with faster-whisper's bundled Silero v6 model."""

from collections import deque
from contextlib import nullcontext
from math import ceil

import numpy as np
import sounddevice as sd
from faster_whisper.vad import get_vad_model

from somi.devices import read_input

SAMPLE_RATE = 16000
FRAME = 512  # 32 ms


class VoiceDetector:
    """Keep recurrent state per microphone session, sharing only the ONNX model."""

    def __init__(self):
        self.session = get_vad_model().session
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros_like(self.h)
        self.context = np.zeros(64, dtype=np.float32)

    def __call__(self, frame):
        samples = np.concatenate((self.context, frame))[None, :]
        scores, self.h, self.c = self.session.run(
            None, {"input": samples, "h": self.h, "c": self.c}
        )
        self.context = frame[-64:]
        return scores.item()


def microphone(blocksize=FRAME):
    return sd.RawInputStream(
        samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=blocksize
    )


def read_frame(stream, *, check=None):
    options = {"check": check} if check else {}
    data, _ = read_input(stream, FRAME, **options)
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


class Utterance:
    def __init__(self, onset_frames=3, threshold=0.5):
        self.detect = VoiceDetector()
        self.preroll = deque(maxlen=10)
        self.onset_frames = onset_frames
        self.threshold = threshold
        self.voiced = 0
        self.frames = []
        self.silent = 0

    def feed(self, frame):
        probability = self.detect(frame)
        if self.frames:
            self.frames.append(frame)
            self.silent = self.silent + 1 if probability < 0.35 else 0
        else:
            self.preroll.append(frame)
            self.voiced = self.voiced + 1 if probability >= self.threshold else 0
            if self.voiced >= self.onset_frames:
                self.frames.extend(self.preroll)

    def finish(self, stream, silence_sec=1.3, max_sec=20.0, *, check=None):
        limit = ceil(silence_sec * SAMPLE_RATE / FRAME)
        cap = int(max_sec * SAMPLE_RATE)
        options = {"check": check} if check else {}
        while self.silent < limit and len(self.frames) * FRAME < cap:
            if check:
                check()
            self.feed(read_frame(stream, **options))
        return np.concatenate(self.frames)[:cap]


def record_until_silence(silence_sec=1.3, max_sec=20.0, start_timeout_sec=4.0,
                         *, stream=None, preroll=None, check=None) -> np.ndarray:
    """Allow an onset at the deadline to finish confirmation."""
    if min(silence_sec, max_sec, start_timeout_sec) <= 0:
        raise ValueError("Recording timeouts must be positive.")
    start_limit = ceil(min(start_timeout_sec, max_sec) * SAMPLE_RATE / FRAME)
    speech = Utterance()
    if preroll is not None:
        # Keep the newest complete frames. Never count wake audio as speech.
        tail = preroll[len(preroll) % FRAME:].astype(np.float32) / 32768.0
        speech.preroll.extend(tail.reshape(-1, FRAME))
    end = min(ceil(max_sec * SAMPLE_RATE / FRAME), start_limit + speech.onset_frames - 1)
    source = microphone() if stream is None else nullcontext(stream)
    options = {"check": check} if check else {}
    with source as stream:
        for count in range(1, end + 1):
            if check:
                check()
            speech.feed(read_frame(stream, **options))
            if speech.frames:
                remaining = max_sec - max(0, count - len(speech.frames)) * FRAME / SAMPLE_RATE
                return speech.finish(stream, silence_sec, remaining, check=check)
            if count >= start_limit and not speech.voiced:
                break
    return np.empty(0, dtype=np.float32)


if __name__ == "__main__":
    audio = record_until_silence()
    print(f"Captured {len(audio) / SAMPLE_RATE:.1f} seconds")
