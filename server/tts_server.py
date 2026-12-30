"""TTS server for Somi - Qwen3-TTS on CUDA, exposed over HTTP.

Runs on the LLM box (RTX Titan 24GB) as a systemd service, alongside llama-server. The desktop's
somi.tts.remote backend POSTs text here and receives WAV bytes back.

Deployment notes (hard-won - read before changing anything):

1. dtype MUST be bfloat16 on RTX Titan (Turing / sm_75):
    - float16 overflow -> "CUDA error: device-side assert triggered"
    - float32 works but ~5.2 GiB -> OOM next to the 27B LLM (18+GiB)
    - bfloat16 = float32's exponent range (no overflow) + half the memory
2. Triton was UNINSTALLED from the tts-venv. Its JIT needs CUDA dev headers
   (cuda.h) which this box doesn't have, and gcc compilation fails. torch falls
   back to native CUDA cleanly without it. Do NOT reinstall triton unless you also apt
   install nvidia-cuda-toolkit.
3. The model downloads ~2.5GB of weights on first startup (one-time).
4. Always restart the service after editing this file (systemd won't hot-reload).

See systemd unit: server/somi-tts.service
"""

import io
import os
import secrets
from contextlib import asynccontextmanager
from threading import Lock

import soundfile as sf
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"


def load_model():
    import torch
    from qwen_tts import Qwen3TTSModel

    return Qwen3TTSModel.from_pretrained(
        MODEL_ID, device_map="cuda:0", dtype=torch.bfloat16,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = os.environ.get("SOMI_TTS_TOKEN", "").strip()
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise RuntimeError("Set SOMI_TTS_TOKEN before starting the speech server.")
    app.state.authorization = f"Bearer {token}".encode("ascii")
    app.state.model = load_model()
    app.state.lock = Lock()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def authenticate(request: Request, call_next):
    supplied = request.headers.get("authorization", "").encode("latin-1")
    if not secrets.compare_digest(supplied, request.app.state.authorization):
        return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, error):
    return Response(status_code=422)


class SpeechRequest(BaseModel):
    input: str = Field(min_length=1, max_length=2000)
    voice: str = Field(default="Serena", min_length=1, max_length=64)
    language: str = Field(default="English", min_length=1, max_length=64)


@app.post("/v1/audio/speech")
def synthesize(req: SpeechRequest, request: Request):
    # FastAPI runs synchronous handlers in its worker pool. Serialize GPU access
    # even when a disconnected client leaves an inference running.
    state = request.app.state
    try:
        with state.lock:
            wavs, sr = state.model.generate_custom_voice(
                text=req.input, language=req.language, speaker=req.voice,
            )
        buf = io.BytesIO()
        sf.write(buf, wavs[0], sr, format="WAV")
    except Exception:
        raise HTTPException(status_code=500, detail="Speech synthesis failed") from None
    return Response(content=buf.getvalue(), media_type="audio/wav")
