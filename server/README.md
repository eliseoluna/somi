# Optional Qwen3-TTS server

The Windows desktop defaults to local Kokoro. The optional Qwen server runs on
the GPU host and receives reply text from Somi. Each request returns a WAV.

## Upgrade and authentication

Upgrade the service and client together. Create a separate random token
(for example, 32 random bytes encoded as hex). Store it on the GPU host as
`SOMI_TTS_TOKEN=your-value` in `/etc/somi-tts.env` owned by root with mode
0600. Use the same value in the desktop process environment. Keep the token
out of the repository, chat, command history and TOML. Never reuse the LLM key.
Startup fails if the server token is missing.

The supplied unit binds to 127.0.0.1. For a separate computer, run
`ssh -N -L 127.0.0.1:8081:127.0.0.1:8081 user@gpu-host` from the desktop
and leave the tunnel open. Alternatively use a trusted HTTPS reverse proxy
and set the speech URL accordingly. The client rejects plaintext LAN URLs
and redirects. Set the following in your existing `[tts]` section.

```toml
backend = "remote"
url = "http://127.0.0.1:8081/v1/audio/speech"
remote_voice = "Serena"
remote_language = "English"
```

One worker loads the model. A lock serializes GPU inference while the event
loop remains available. The endpoint accepts up to 2,000 characters per request.

## Deployment on the GPU host

Review the account and paths in the unit before installing it. Set up the
environment file above first.

```bash
# 1. Create the venv (once)
python3 -m venv ~/tts-venv
~/tts-venv/bin/python -m pip install torch qwen-tts fastapi uvicorn soundfile
# NOTE: do NOT install triton - see tts_server.py header for why

# 2. Copy these files
cp tts_server.py ~/tts_server.py
sudo cp somi-tts.service /etc/systemd/system/somi-tts.service

# 3. Start it
sudo systemctl daemon-reload
sudo systemctl enable somi-tts
sudo systemctl restart somi-tts

# 4. Verify with a token supplied through the shell environment
printf 'Authorization: Bearer %s\n' "$SOMI_TTS_TOKEN" | curl -fsS -H @- -X POST http://127.0.0.1:8081/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{"input":"Hello.","voice":"Serena","language":"English"}' \
  --output /tmp/test.wav
```


## Offline API tests

From the repository root, use `uv sync --locked --group server-test` and
`uv run --offline --no-sync python -m unittest discover -s server -v`.
The [CI workflow](../.github/workflows/tests.yml) uses the same suite on
Windows and Ubuntu. The tests replace GPU inference with a synthetic model.

## Deployment notes

- dtype must be bfloat16, not float16 - float16 overflows for Qwen3-TTS on any GPU (its activations exceed fp16's ~65504 max, producing NaN). bfloat16 keeps float32's exponent range at half the memory. This is a universal model requirement, not specific to this box.
- Why not float32? float32 also works (no overflow) but needs ~5.2GB - that OOMs next to the 27B LLM (18+GB) on a 24GB card. On a 48GB card float32 would be fine.
- Turing caveat - the RTX Titan (sm_75) has no bfloat16 hardware acceleration, so bf16 runs emulated here (still far faster than CPU). Ampere+ cards (RTX 30xx/40xx/50xx, A100/H100) run bf16 at full speed.
- Triton is uninstalled - its JIT needs CUDA dev headers (cuda.h) that require apt install nvidia-cuda-toolkit. torch falls back to native CUDA cleanly without Triton; only reinstall it alongside the toolkit.
- Ports - this server listens on 8081; llama-server uses 8080.

