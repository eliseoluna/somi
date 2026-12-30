"""Wake word detection for Somi using openWakeWord."""

from functools import lru_cache

import numpy as np
import sounddevice as sd
from openwakeword.model import Model

from somi import settings
from somi.devices import read_input

FRAME = 1280        # 80ms at 16kHz - openWakeWord's native frame size
THRESHOLD = 0.5


@lru_cache(maxsize=1)
def _get_model(wake_word: str) -> Model:
    return Model(
        wakeword_models=[wake_word],
        inference_framework="onnx",
    )


def listen_for_wake_word(
        wake_word: str | None = None,
        threshold: float = THRESHOLD,
) -> None:
    """
    Blocks until the wake word is detected.

    Args:
        wake_word: Name of a built-in wake word model (e.g. "hey_jarvis",
                    "hey_mycroft", "alexa") or path to a custom .tflite/.onnx model.
                    Defaults to settings.get("wake", "word").
        threshold: Detection score 0.0 to 1.0, higher = fewer false positives
    """
    if wake_word is None:
        wake_word = settings.get("wake", "word")

    model = _get_model(wake_word)
    model.reset()  # Discard prior audio and predictions between turns.
    prediction_key = next(iter(model.models))

    stream = sd.RawInputStream(
        channels=1,
        samplerate=16000,
        dtype="int16",
        blocksize=FRAME,
    )


    with stream:
        while True:
            data, _ = read_input(stream, FRAME)
            frame = np.frombuffer(data, dtype=np.int16)

            prediction = model.predict(frame)
            score = prediction[prediction_key]

            if score >= threshold:
                return

# Test block
if __name__ == "__main__":
    listen_for_wake_word()
