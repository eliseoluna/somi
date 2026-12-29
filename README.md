# Somi

Somi listens for “Hey Somi”, transcribes speech with Whisper, requests a reply from an OpenAI-compatible model and speaks it using Kokoro. The bundled wake detector is experimental and can trigger unintentionally.

## Windows x64

1. From the repository folder, run `setup.cmd`. The first run needs internet access for uv, Python 3.11, the locked dependencies and speech models. Setup keeps existing configuration files.
2. Run `Run-Somi.cmd`. A new Windows configuration uses DeepSeek Flash. Enter your DeepSeek key once at the hidden prompt. Somi saves it in Windows Credential Manager for future launches. Press Ctrl+C to stop.
3. Say “Hey Somi” and start speaking within four seconds. Somi ends a recording after about 1.3 seconds of silence or 20 seconds total.

With the default Windows setup, audio processing stays local. DeepSeek receives the transcript and up to five previous exchanges. API usage may incur charges. Conversation history is held in memory until the process exits. Console events omit conversation text.

Edit `%USERPROFILE%\.config\somi\config.toml` to change providers. See `config.example.toml` for local server options. `SOMI_CONFIG` overrides the file path. A provider-specific key should only be used with its intended endpoint.

If setup reports a checksum mismatch, inspect the named file. Move it aside before rerunning setup if you want a fresh copy. Rerun setup after rebuilding the virtual environment to reinstall the wake models.

### Key and microphone settings

From PowerShell in the Somi folder, run `.\Run-Somi.cmd --set-key` to add or replace
the saved DeepSeek key, or `.\Run-Somi.cmd --forget-key` to remove it. Neither
command starts listening. The saved key applies only to `https://api.deepseek.com`.
An explicit `SOMI_LLM_API_KEY`, configured API key, or `DEEPSEEK_API_KEY` overrides
the saved key. Other API endpoints use a session prompt.

The launcher prints the selected microphone. To require a particular input for
wake detection and recording, set its exact name in your local config.

```toml
[audio]
input_device = "Headset (EarPods)"
```

If that microphone is unavailable, reconnect it and restart Somi. Set
`input_device = ""` to follow the system default. Playback uses the default output.

## Development

Run the offline tests from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests simulate microphone input, playback and API requests. They do not require credentials.

For Linux, see `setup.sh` and review the local server defaults before running `uv run somi`. See [DESIGN.md](DESIGN.md) for architecture and [server/README.md](server/README.md) for the optional remote speech server.
