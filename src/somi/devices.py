"""Select and recover the microphone on the voice loop's foreground thread."""

import time

import sounddevice as sd

from somi import settings


def configure_input():
    preferred = settings.get("audio", "input_device").strip()
    if preferred:
        # Pin even a matching default. The OS default may change on disconnect.
        for device in sd.query_devices():
            if device["max_input_channels"] and device["name"].casefold() == preferred.casefold():
                sd.default.device[0] = device["index"]
                break
        else:
            raise sd.PortAudioError("Configured microphone unavailable")
    else:
        sd.default.device[0] = None
    sd.check_input_settings(channels=1, samplerate=16000, dtype="int16")
    print("Microphone:", sd.query_devices(kind="input")["name"])


def recover_input(logger, *, wait=None):
    """Refresh PortAudio's device snapshot only after all streams have closed."""
    logger.warning("waiting_for_microphone")
    while True:
        (wait or time.sleep)(2)
        try:
            # sounddevice caches devices until PortAudio is reinitialized.
            # A failed initialization leaves the reference count at zero.
            if sd._initialized:
                sd._terminate()
            sd._initialize()
            configure_input()
        except sd.PortAudioError:
            continue
        logger.info("microphone_ready")
        return


def read_input(stream, frames, *, check=None):
    """Detect a stalled device before entering an unbounded blocking read."""
    deadline = time.monotonic() + 2
    while stream.read_available < frames:
        if check:
            check()
        if not stream.active or time.monotonic() >= deadline:
            raise sd.PortAudioError("Input stopped delivering samples")
        time.sleep(.01)
    return stream.read(frames)
