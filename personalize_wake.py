"""Build an opt-in personal detector. No network, microphone or config changes."""

import argparse

import numpy as np
import soundfile as sf
from openwakeword.model import Model

import train_wake as base
from record_wake import PROMPTS, RATE, TRAIN, clip_path
from somi import settings
from somi.capture import FRAME, VoiceDetector


def load_clip(root, index):
    path = clip_path(root, index)
    audio, rate = sf.read(path, dtype="float32")
    if rate != RATE or audio.shape != (4 * RATE,):
        raise ValueError(f"Invalid format for clip {index + 1}")
    return audio


def voice_bounds(audio):
    detector = VoiceDetector()
    voiced = [i for i, row in enumerate(audio.reshape(-1, FRAME)) if detector(row) >= .5]
    if len(voiced) < 4:
        return None
    return max(0, (voiced[0] - 4) * FRAME), min(len(audio), (voiced[-1] + 3) * FRAME)


def training_clips(root):
    recordings = []
    background = None
    for i, (kind, _) in enumerate(TRAIN):
        audio = load_clip(root, i)
        bounds = voice_bounds(audio)
        if kind == "room":
            if bounds is None:
                background = audio
            else:
                print("Skipping room clip containing speech.", flush=True)
            continue
        if bounds is None:
            raise ValueError(f"No clear speech in clip {i + 1}. Record it again.")
        recordings.append((kind, audio[slice(*bounds)]))
    return recordings, background


def personal_examples(recordings, background, repeats=40):
    rng = np.random.default_rng(43)
    duration = int(np.median([len(x) for kind, x in recordings if kind == "wake"]))
    for kind, samples in recordings:
        for _ in range(repeats):
            if kind == "question":
                # Include the start of the next word without learning the whole question.
                clip = samples[:duration + rng.integers(0, RATE // 5)]
            else:
                clip = samples
            audio = base.augment(clip, rng)
            if background is not None:
                start = rng.integers(0, len(background) - base.SAMPLES + 1)
                noise = background[start:start + base.SAMPLES] * rng.uniform(.5, 2)
                audio = np.clip(audio.astype(float) + noise * 32768, -32768, 32767).astype(np.int16)
            yield audio, kind in ("wake", "question")


def compare(root, candidate):
    paths = [base.ROOT / "assets/wake/hey_somi.onnx", base.BUILD / "hey_somi_candidate.onnx", candidate]
    model = Model(wakeword_models=[str(path) for path in paths if path.is_file()],
                  inference_framework="onnx")
    for i in range(len(TRAIN), len(PROMPTS)):
        kind = PROMPTS[i][0]
        if not clip_path(root, i).exists():
            print("Missing evaluation clip", i + 1)
            continue
        samples = load_clip(root, i)
        bounds = voice_bounds(samples)
        if (kind == "room") != (bounds is None):
            print("Excluded inconsistent evaluation clip", i + 1)
            continue
        fired = base.triggered(model, (samples * 32768).astype(np.int16))
        print("Test clip", i + 1, kind, {name: name in fired for name in model.models})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate-only", action="store_true")
    args = parser.parse_args()
    root = settings.config_dir() / "wake-training"
    candidate = root / "hey_somi_personal.onnx"
    if not args.evaluate_only:
        recordings, background = training_clips(root)
        base.BUILD.mkdir(parents=True, exist_ok=True)
        voices = sorted(set(base.synthesize()) - base.HELD_OUT)
        model, probe = base.fit(voices, personal_examples(recordings, background))
        pending = candidate.with_suffix(".tmp")
        base.export(model, probe, pending)
        pending.replace(candidate)
        print("Saved candidate", candidate, flush=True)
    if not candidate.is_file():
        parser.error("Train the personal model before evaluation.")
    compare(root, candidate)


if __name__ == "__main__":
    main()
