"""Authenticated WAV synthesis through the optional Qwen server."""

import io
import os

import httpx
import soundfile as sf

from somi import settings


def synthesize(text: str) -> tuple[bytes, int]:
    token = os.getenv("SOMI_TTS_TOKEN", "").strip()
    if not token:
        raise ValueError("Set SOMI_TTS_TOKEN for remote TTS.")
    url = httpx.URL(settings.get("tts", "url"))
    if url.scheme != "https" and not (
        url.scheme == "http" and url.host in {"127.0.0.1", "localhost", "::1"}
    ):
        raise ValueError("Use HTTPS or a loopback tunnel for remote TTS.")
    if url.userinfo or url.query or url.fragment:
        raise ValueError("Unexpected credentials or parameters in speech endpoint.")

    voice = settings.get("tts", "remote_voice").strip()
    if not voice:
        # Existing configs use Kokoro's af_heart even when switching backends.
        voice = settings.get("tts", "voice")
        if voice == "af_heart":
            voice = "Serena"
    with httpx.Client(timeout=60.0, trust_env=False, follow_redirects=False) as client:
        response = client.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json={"input": text, "voice": voice, "language": settings.get("tts", "remote_language")},
        )
        response.raise_for_status()
    info = sf.info(io.BytesIO(response.content))
    if info.format not in ("WAV", "WAVEX") or not info.frames:
        raise ValueError("Expected a nonempty WAV response.")
    return response.content, info.samplerate
