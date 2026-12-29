# Somi

Somi listens for “Hey Somi”, transcribes speech with Whisper, requests a reply from an OpenAI-compatible model and speaks it using Kokoro. The bundled wake detector is experimental and can trigger unintentionally.

## Windows x64

1. From the repository folder, run `setup.cmd`. The first run needs internet access for uv, Python 3.11, the locked dependencies and speech models. Setup keeps existing configuration files.
2. Run `Run-Somi.cmd`. A new Windows configuration uses DeepSeek Flash. Enter your key at the hidden prompt or set `DEEPSEEK_API_KEY` for the session. Press Ctrl+C to stop.
3. Say “Hey Somi” and start speaking within four seconds. Somi ends a recording after about 1.3 seconds of silence or 20 seconds total.

With the default Windows setup, audio processing stays local. DeepSeek receives the transcript and up to five previous exchanges. API usage may incur charges. Conversation history is held in memory until the process exits. Console events omit conversation text.

Edit `%USERPROFILE%\.config\somi\config.toml` to change providers. See `config.example.toml` for local server options. `SOMI_CONFIG` overrides the file path. A provider-specific key should only be used with its intended endpoint.

If setup reports a checksum mismatch, inspect the named file. Move it aside before rerunning setup if you want a fresh copy. Rerun setup after rebuilding the virtual environment to reinstall the wake models.

## Development

Run the offline tests from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests simulate microphone input, playback and API requests. They do not require credentials.

For Linux, see `setup.sh` and review the local server defaults before running `uv run somi`. See [DESIGN.md](DESIGN.md) for architecture and [server/README.md](server/README.md) for the optional remote speech server.
