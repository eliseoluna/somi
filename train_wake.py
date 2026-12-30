"""Train a separate experimental Hey Somi detector using local Kokoro voices."""

from itertools import chain
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build" / "wake"
HELD_OUT = {"af_bella", "af_heart", "am_adam", "am_echo", "bf_alice", "bm_george"}
POSITIVES = ("Hey Somi!", "Hey, Somi.", "Hey Soh mee")
NEGATIVES = ("Hey Sony", "Hey Sammy", "Hey show me", "Hey Sophie", "Somi",
             "Tell me something", "How are you today?", "Okay, so we can go.")
NEW_PHRASES = ("Hey Somi, what time is it?", "Can you set a timer?", "I think so.",
               "That sounds good to me.", "Hey Simon", "Please open the window.")
SAMPLES = 32000


def synthesize():
    from somi.tts.kokoro import _load

    engine = _load()
    voices = sorted(v for v in engine.get_voices() if v[:2] in ("af", "am", "bf", "bm"))
    for index, voice in enumerate(voices):
        print("Preparing", voice, flush=True)
        phrases = POSITIVES + NEGATIVES
        if voice in HELD_OUT:
            phrases += NEW_PHRASES
        for i, phrase in enumerate(phrases):
            prefix = ""
            if i >= len(POSITIVES + NEGATIVES):
                prefix = "extra-"
                i -= len(POSITIVES + NEGATIVES)
            path = BUILD / f"{prefix}{voice}-{i}.npy"
            if path.exists():
                continue
            speed = 1.0 if prefix else 0.95 + .05 * (index % 4)
            audio, rate = engine.create(phrase, voice=voice, speed=speed,
                                        lang="en-gb" if voice.startswith("b") else "en-us")
            samples = resample_poly(audio, 16000, rate)
            np.save(path, samples.astype(np.float32))
    return voices


def augment(audio, rng):
    """Mix variable gain, speed, a delayed reflection and synthetic noise."""
    clip = resample_poly(audio, int(rng.integers(90, 111)), 100)
    clip = clip[:26000] / max(.01, np.abs(clip).max())
    end = SAMPLES - int(rng.integers(800, 5800))
    mixed = rng.normal(0, 10 ** rng.uniform(-4, -1.8), SAMPLES)
    mixed[end-len(clip):end] += clip * rng.uniform(.1, .85)
    delay = rng.integers(200, 1800)
    mixed[delay:] += rng.uniform(0, .35) * mixed[:-delay]
    return (np.clip(mixed, -1, 1) * 32767).astype(np.int16)


def examples(voices, repeats, seed):
    rng = np.random.default_rng(seed)
    for voice in voices:
        for i in range(len(POSITIVES + NEGATIVES)):
            audio = np.load(BUILD / f"{voice}-{i}.npy")
            for _ in range(repeats):
                yield augment(audio, rng), i < len(POSITIVES)
        for _ in range(repeats):
            yield augment(np.zeros(16000), rng), False


def training_examples(voices):
    # The live detector sees partial phrases sliding through its window.
    rng = np.random.default_rng(71)
    for clip, label in examples(voices, 8, 10):
        yield clip, label
        if not label:
            shift = rng.integers(4000, 18000)
            shifted = np.zeros_like(clip)
            if rng.random() < .5:
                shifted[:-shift] = clip[shift:]
            else:
                shifted[shift:] = clip[:-shift]
            yield shifted, False


def fit(voices, extra=()):
    from openwakeword.utils import AudioFeatures
    from sklearn.neural_network import MLPClassifier
    from threadpoolctl import threadpool_limits

    extractor = AudioFeatures()
    batches, labels, clips = [], [], []
    for clip, label in chain(training_examples(voices), extra):
        clips.append(clip)
        labels.append(label)
        if len(clips) == 48:
            batches.append(extractor.embed_clips(np.stack(clips), ncpu=4))
            clips.clear()
    if clips:
        batches.append(extractor.embed_clips(np.stack(clips), ncpu=4))
    x = np.concatenate(batches).reshape(len(labels), -1)
    print("Training on", x.shape, flush=True)
    model = MLPClassifier(hidden_layer_sizes=(48,), random_state=17, max_iter=120)
    with threadpool_limits(2):
        center = x.mean(axis=0)
        scale = np.maximum(x.std(axis=0), .01)
        model.fit((x - center) / scale, labels)
        # Fold standardization into the first linear layer for openWakeWord.
        model.coefs_[0] /= scale[:, None]
        model.intercepts_[0] -= center @ model.coefs_[0]
    return model, x[:32]


def export(model, probe, path):
    import onnx
    import onnxruntime
    from onnx import TensorProto, helper, numpy_helper

    weights = [numpy_helper.from_array(a.astype(np.float32), name) for name, a in
               zip(("w1", "w2", "b1", "b2"), model.coefs_ + model.intercepts_)]
    graph = helper.make_graph([
        helper.make_node("Flatten", ["x"], ["flat"]),
        helper.make_node("Gemm", ["flat", "w1", "b1"], ["hidden"]),
        helper.make_node("Relu", ["hidden"], ["relu"]),
        helper.make_node("Gemm", ["relu", "w2", "b2"], ["logit"]),
        helper.make_node("Sigmoid", ["logit"], ["score"]),
    ], "hey_somi", [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 16, 96])],
       [helper.make_tensor_value_info("score", TensorProto.FLOAT, [1, 1])], weights)
    exported = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    onnx.checker.check_model(exported)
    session = onnxruntime.InferenceSession(exported.SerializeToString())
    actual = [session.run(None, {"x": row.reshape(1, 16, 96)})[0].item() for row in probe]
    np.testing.assert_allclose(actual, model.predict_proba(probe)[:, 1], atol=1e-5)
    onnx.save(exported, path)


def triggered(detector, clip):
    detector.reset()
    fired = set()
    padded = np.pad(clip, (16000, 16000 + (-len(clip)) % 1280))
    for frame in padded.reshape(-1, 1280):
        for name, score in detector.predict(frame).items():
            if score >= .5:
                fired.add(name)
    return fired


def compare(candidate):
    from openwakeword.model import Model

    detector = Model(wakeword_models=[str(ROOT / "assets/wake/hey_somi.onnx"), str(candidate)],
                     inference_framework="onnx")
    for label in (True, False):
        hits = dict.fromkeys(detector.models, 0)
        total = 0
        for clip, positive in examples(sorted(HELD_OUT), 2, 23):
            if positive != label:
                continue
            for name in triggered(detector, clip):
                hits[name] += 1
            total += 1
        print("Wake hits" if label else "False triggers", hits, "out of", total, flush=True)


    for i, phrase in enumerate(NEW_PHRASES):
        hits = dict.fromkeys(detector.models, 0)
        for voice in sorted(HELD_OUT):
            samples = np.load(BUILD / f"extra-{voice}-{i}.npy")
            for name in triggered(detector, (samples * 15000).astype(np.int16)):
                hits[name] += 1
        print(phrase, hits, "out of", len(HELD_OUT))


if __name__ == "__main__":
    BUILD.mkdir(parents=True, exist_ok=True)
    voices = synthesize()
    if not HELD_OUT.issubset(voices):
        raise ValueError("Expected Kokoro v1 English voices")
    candidate = BUILD / "hey_somi_candidate.onnx"
    export(*fit(sorted(set(voices) - HELD_OUT)), candidate)
    compare(candidate)
