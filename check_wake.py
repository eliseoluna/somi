"""Compare local wake detectors on a shared microphone stream. No audio is saved."""

import argparse
from pathlib import Path

import numpy as np
import sounddevice as sd
from openwakeword.model import Model

from somi import settings
from somi.capture import FRAME as VAD_FRAME, VoiceDetector
from somi.devices import configure_input, read_input
from somi.wake import FRAME, THRESHOLD

ROOT = Path(__file__).resolve().parent
FPS = 16000 / FRAME


class Events:
    def __init__(self):
        self.frames = []
        self.quiet = 3
        self.peak = 0.0

    def feed(self, score, index):
        self.peak = max(self.peak, score)
        if score >= THRESHOLD:
            if self.quiet >= 3:
                self.frames.append(index)
            self.quiet = 0
        else:
            self.quiet += 1


def bursts(activity):
    """Merge adjacent voice frames separated by less than 0.64 seconds."""
    groups = []
    for i, score in enumerate(activity):
        if score < .5:
            continue
        if groups and i - groups[-1][1] <= 8:
            groups[-1][1] = i
        else:
            groups.append([i, i])
    return [(start, end) for start, end in groups if end > start]


def measure(model, seconds):
    model.reset()
    results = {name: Events() for name in model.models}
    detector = VoiceDetector()
    tail = np.empty(0, dtype=np.float32)
    activity = []
    scores = {name: [] for name in results}
    maximum = 0
    frames = round(seconds * FPS)
    with sd.RawInputStream(channels=1, samplerate=16000, dtype="int16", blocksize=FRAME) as stream:
        print("Listening", seconds, "seconds", flush=True)
        for index in range(frames):
            data, overflow = read_input(stream, FRAME)
            if overflow:
                raise RuntimeError("Input overflow. Repeat this trial.")
            samples = np.frombuffer(data, dtype=np.int16)
            tail = np.concatenate((tail, samples.astype(np.float32) / 32768))
            count = len(tail) // VAD_FRAME
            activity.append(max(detector(row) for row in tail[:count * VAD_FRAME].reshape(count, VAD_FRAME)))
            tail = tail[count * VAD_FRAME:].copy()
            maximum = max(maximum, int(samples.max()), -int(samples.min()))
            for name, score in model.predict(samples).items():
                scores[name].append(float(score))
                results[name].feed(float(score), index)
    print("Peak input", round(20 * np.log10(maximum / 32768 + 1e-9), 1), "dBFS")
    for name, result in results.items():
        print(name, "peak", round(result.peak, 3), "trigger times (s)",
              [round(i / FPS, 2) for i in result.frames], flush=True)
    for start, end in bursts(activity):
        # Include delayed predictions for up to one second after speech ends.
        stop = end + 1 + round(FPS)
        peaks = {name: round(max(values[start:stop]), 3) for name, values in scores.items()}
        print("Voice (s)", round(start / FPS, 2), round((end + 1) / FPS, 2), peaks)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args()
    if not 2 <= args.seconds <= 3600:
        parser.error("Choose 2 to 3600 seconds.")
    configure_input()
    paths = [ROOT / "assets/wake/hey_somi.onnx"]
    candidate = ROOT / "build/wake/hey_somi_candidate.onnx"
    if candidate.is_file():
        paths.append(candidate)
    personal = settings.config_dir() / "wake-training/hey_somi_personal.onnx"
    if personal.is_file():
        paths.append(personal)
    model = Model(wakeword_models=list(map(str, paths)), inference_framework="onnx")
    results = measure(model, args.seconds)
    if args.background:
        for name, result in results.items():
            print(name, len(result.frames), "events in", args.seconds, "seconds")
            if args.seconds >= 600:
                print("Events/hour", round(len(result.frames) * 3600 / args.seconds, 2))


if __name__ == "__main__":
    main()
