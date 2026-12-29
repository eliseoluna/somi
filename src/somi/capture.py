"""Record a single utterance with separate start and end timeouts."""

from math import ceil

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000
FRAME = 512  # 32 ms


def record_until_silence(
    threshold_db=-40.0, silence_sec=1.3, max_sec=20.0, start_timeout_sec=4.0
) -> np.ndarray:
    """Return mono samples, or an empty array if speech never starts."""
    if min(silence_sec, max_sec, start_timeout_sec) <= 0:
        raise ValueError("Recording timeouts must be positive.")
    start_limit = ceil(start_timeout_sec * SAMPLE_RATE / FRAME)
    silence_limit = ceil(silence_sec * SAMPLE_RATE / FRAME)
    max_samples = int(max_sec * SAMPLE_RATE)
    chunks = []
    silent = 0
    has_speech = False

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=FRAME
    ) as stream:
        for _ in range(ceil(max_samples / FRAME)):
            data, _ = stream.read(FRAME)
            audio = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            chunks.append(audio)
            rms = np.sqrt(np.mean(audio ** 2))
            if 20 * np.log10(rms + 1e-9) > threshold_db:
                has_speech = True
                silent = 0
            elif has_speech:
                silent += 1
                if silent >= silence_limit:
                    break
            elif len(chunks) >= start_limit:
                break

    if not has_speech:
        return np.empty(0, dtype=np.float32)
    return np.concatenate(chunks)[:max_samples]


if __name__ == "__main__":
    audio = record_until_silence()
    print(f"Captured {len(audio) / SAMPLE_RATE:.1f} seconds")
