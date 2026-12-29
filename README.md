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

### Speaking with Somi

Somi starts speaking as complete sentences arrive. During playback, speak over
Somi to interrupt and ask a new question. The microphone remains open for that
utterance. Interrupted replies stay out of conversation history. Interruption
only works during playback, so wait until you hear speech.

After a successful answer you have five seconds to start another question
without saying "Hey Somi". Silence, a blank transcript or a failed request
returns Somi to wake detection. History still lasts until exit. Nearby speech
during playback or the follow-up window can be transcribed and sent to your
configured provider. Use EarPods or other headphones to avoid speaker feedback.
There is no acoustic echo cancellation.

These settings go in the existing `[audio]` section. Set `interruptible = false`
to turn off listening during playback and `follow_up_sec = 0` to require the
wake word after each answer. The allowed window is 0 to 20 seconds.

```toml
interruptible = true
follow_up_sec = 5
```

## Development

Run the offline tests from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests simulate microphone input, playback and API requests. They do not require credentials.

### Experimental wake retraining

After Windows setup, run the following in PowerShell from the repository root.
The export libraries go in the ignored build folder. The training script uses
local Kokoro and openWakeWord models, with no microphone or API calls.

```powershell
.\.uv\uv.exe pip install --python .venv\Scripts\python.exe --target build\wake-tools --no-deps onnx==1.17.0 protobuf==5.29.6
$env:PYTHONPATH = "build\wake-tools"
.\.venv\Scripts\python.exe train_wake.py
```

The script caches synthesized phrases under `build/wake`, trains a classifier
on openWakeWord embeddings and checks ONNX predictions against the classifier.
Use a fresh cache if changing phrases or Kokoro models. The candidate is
`build/wake/hey_somi_candidate.onnx`. It does not replace the installed detector.
The comparison counts clips triggering at least once at 0.5 on six held-out
synthetic voices. This cannot estimate false wakes per hour in a real room.
Full-scale retraining still needs diverse speech, real background noise,
room impulse responses and independent microphone evaluation.

On the first local comparison after adding shifted negatives, the candidate
detected 35/36 isolated wake clips and triggered on 5/108 negatives. The bundled
detector scored 15/36 and 15/108. On separate phrases the candidate detected
4/6 wake words followed by a question and triggered on 4/30 negatives, including
three "I think so" clips. The bundled detector scored 5/6 and 2/30. These are
small synthetic checks. Keep the bundled detector as the default.

For Linux, see `setup.sh` and review the local server defaults before running `uv run somi`. See [DESIGN.md](DESIGN.md) for architecture and [server/README.md](server/README.md) for the optional remote speech server.
