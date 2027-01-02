# Somi design

Somi is a voice-first desktop assistant. Windows x64 with Python 3.11 is the
primary development target. See [setup and usage](README.md) and the
[development roadmap](ROADMAP.md). Later design sketches below describe
possible features. The roadmap tracks implementation.

## Automated verification

The [test workflow](.github/workflows/tests.yml) runs both offline suites on
Windows and Ubuntu with Python 3.11. Each job installs from the same lockfile
with the optional server test dependencies. Model downloads, voice enrollment
and live endpoints stay outside CI. The workflow has read-only repository
permissions and no publishing or deployment steps. See the
[local commands](README.md#github-actions) for reproducing a failure.

## Windows voice path

| Step | Module | Behavior |
| --- | --- | --- |
| Startup | `launch.py`, `credentials.py`, `devices.py` | Resolve the key, select the microphone and validate 16 kHz mono input. |
| Wake | `wake.py` | Reuse the openWakeWord ONNX model, resetting its state for each wake attempt. |
| Capture | `capture.py` | Run local Silero v6 on 32 ms frames with a short rolling buffer. |
| Transcription | `stt.py` | Run faster-whisper small locally on the CPU with int8 computation. |
| Conversation | `main.py`, `llm.py` | Stream DeepSeek Flash through the OpenAI-compatible client. |
| Read-only tools | `tools/local.py`, `tools/registry.py`, `tools/router.py` | Match complete English requests or assemble provider calls and validate them before local execution. |
| Speech | `sentences.py`, `tts/`, `play.py` | Split at sentence boundaries, synthesize with local Kokoro and resample to the default output rate. |

Wake detection and first capture share a single open input stream. The
last two 80 ms blocks supply up to five 32 ms frames of pre-roll. Only
post-trigger frames count toward Silero onset. The rolling buffer expires
as new samples arrive. Release the stream before transcription.

After "Hey Somi", allow four seconds for speech to start. Three consecutive
voiced frames confirm onset. Capture ends after about 1.3 seconds of silence
or 20 seconds total. Silence and blank transcripts stay local.

Whisper defaults to English. Set `stt.language` to `auto` for detection.
Both the installed console command and the Windows script use `launch.py`.
The speech normalizer cleans individual characters on arrival and expands
numeric expressions after splitting sentences, preserving the raw reply.

After transcription, standalone "stop", "never mind" and "go to sleep"
commands return to wake detection locally. For other requests, `pipeline.py`
uses two workers and the foreground voice loop.

```text
HTTP reader -> up to two queued sentences -> synthesis -> one queued WAV -> playback
                                                                         + mic
```

The reader owns the HTTP stream. Local Kokoro synthesis is serialized across
turns. The remote client allows two concurrent requests so a replacement
can start while an interrupted request finishes. Further requests fail fast
while both slots are occupied. The server still serializes GPU inference.
The foreground loop monitors one microphone stream
while waiting for audio and while playing each sentence. It owns the decision
to add a completed reply to history. Cancellation discards queued work. A
blocking network read or native synthesis call can finish in the background.
Only the foreground loop can play audio. See [timing fields](README.md#development).

An interruption requires five consecutive frames at the higher 0.75
threshold. Keep the start of the new utterance and discard the unfinished
response. After a successful reply, listen for another question for five
seconds by default. Silence or a failed turn returns to wake detection.

Use `audio.input_device` to require an exact input name such as
`Headset (EarPods)`. A named device is pinned by index after each scan.
An empty name uses the system default. A PortAudio failure or two seconds
without input frames ends the current turn. After streams close, the voice
loop refreshes PortAudio and retries selection every two seconds until the
configured input passes the format check. Recovery starts with a new wake.
The refresh uses sounddevice's private initialization functions. Check them
when upgrading sounddevice. Headphones reduce feedback. There is no echo cancellation.
Set `audio.interruptible = false` to disable interruption monitoring and
`audio.follow_up_sec = 0` to disable the extra listening window.

## Configuration and data flow

- `setup.cmd` provisions a new Windows config for DeepSeek Flash. Both installers
  merge missing settings into existing files using the shared template.
  `config_upgrade.py` validates the result, verifies a timestamped backup and
  replaces the file only when needed. Environment variables (`SOMI_<SECTION>_<KEY>`) override
  the TOML configuration, then built-in defaults apply. Both installers use
  `settings.config_dir()` for models and `settings.config_path()` for TOML.
  An absolute `XDG_CONFIG_HOME` replaces `~/.config`. `SOMI_CONFIG` selects
  only the file. The example and built-in server URLs use loopback.
- Both platforms run `setup_models.py` for checked downloads and model
  validation. The desktop uses ONNX Runtime and CTranslate2. PyTorch belongs
  to the optional Qwen server environment.
- `Run-Somi.cmd` uses Windows Credential Manager for the exact DeepSeek
  endpoint. Explicit keys take precedence. Other endpoints require their own
  credentials. Keep secrets out of source, logs and prompts.
- With the Windows defaults, microphone audio stays local. The provider gets
  the system prompt, current transcript and up to five completed exchanges.
  Nearby speech can become a request while interruption or follow-up listening
  is active. The five-turn context lives in memory by default.
  Keep raw reply text for context and sanitize only the version spoken.
- The launcher scopes optional SQLite storage to one session. The same
  completion check gates both in-memory updates and archive writes. A write
  failure emits a generic warning and preserves the current conversation.
  Positive `history.retention_days` enables plaintext storage and pruning
  at startup and on writes. Only `--recall-history` seeds a session from disk.
  `--clear-history` runs independently of key setup and audio initialization.
  See [history controls](README.md#optional-conversation-history).
- At launch, validated tone, response length and unit choices map to fixed
  system instructions. Only explicit `--fact` selections load `facts.toml`.
  Up to three values of 120 characters each accompany the current transcript
  as JSON in the user message. Stateless calls omit facts and prior turns.
  A provider URL change blocks client creation during a fact-enabled session.
  History receives the original transcript and reply. No background process
  extracts facts. See [remembered facts](README.md#remembered-facts).
- Structured events contain operational metadata. The optional per-launch
  `--dev` display prints current transcripts, routing diagnostics and completed
  replies separately on stdout. It omits raw tool payloads and exception text.
  Development delegation follows
  [AGENTS.md](AGENTS.md). DeepSeek Harness receives isolated generic tasks and
  synthetic examples or reviewed source excerpts in separate temporary
  directories. Review outputs locally.
  Harness is separate from the assistant's runtime API client.

## Tool execution

The reader checks local shortcuts before opening an LLM connection. The
registry supplies both the provider schemas and local argument checks.
Automatic tools run locally. The only network exception is the explicit
weather capability described below. No model-provided
name is resolved through imports, shell commands or Python evaluation.

For [provider tool calls](README.md#time-dates-and-calculations), the reader
assembles indexed fragments, accepts at most four calls with 1,024 argument
characters each and waits for the tool finish signal before executing.
Invalid arguments produce a generic error result. A single follow-up request
omits tool schemas to prevent loops. DeepSeek requests disable thinking mode
for this path. Only text goes to the speech pipeline. Tool messages stay
within the turn. Cancelling playback prevents the history commit and stops
the reader when it next regains control.

## Local schedule

After transcription the foreground loop handles explicit timer and reminder
commands before opening a chat stream. No provider tool can mutate the
schedule. Cancellation requires confirmation of one specific pending item.
SQLite stores UTC deadlines and recurrence intervals. Daily and weekly repeats
advance by local calendar days. A transaction reserves due work for two
minutes and successful playback removes or reschedules it.

Wake detection checks an in-memory deadline between frames. When due, the
microphone closes before the normal speech pipeline plays the announcement.
The follow-up window is shortened to the next deadline. Active recordings
and answers finish first. See [timers and reminders](README.md#timers-and-reminders).

## Weather

The launcher creates a session-scoped service only when enabled. The registry
adds a weather schema only for turns with that capability. The reader uses
the same client for local shortcuts and provider calls. The two fixed HTTPS
endpoints accept city searches and numeric forecast coordinates. Redirects
and environment proxies are disabled. Supplied location fields must occur in
the current transcript. Configured location data stays outside tool results.

Bounded in-memory caches share one eight-day forecast across current, hourly
and daily queries. Failures back off for 30 seconds. A turn records its
weather context only after successful playback, separately from SQLite.
See [weather configuration](README.md#weather-and-forecasts).

## Other deployments

| Option | Purpose |
| --- | --- |
| `llm.backend = "api"` | DeepSeek Flash or another configured OpenAI-compatible API |
| `llm.backend = "local"` | Loopback llama-server or an explicitly configured LAN host such as the RTX Titan |
| `llm.backend = "desktop"` | A desktop endpoint such as LM Studio or llama-server |
| `tts.backend = "remote"` | Send reply text to the optional [Qwen3-TTS server](server/README.md) |

Linux setup remains in `setup.sh`. The desktop service manager
checks the loopback model list before launching llama-server and uses psutil
to verify process creation time, executable and arguments before stopping it.
Remote services are managed separately. The optional speech service checks a
dedicated bearer token and serializes inference in a worker thread. The
systemd unit listens on loopback. Use a tunnel or an HTTPS reverse proxy.

## Wake model validation

The optional [personal training workflow](README.md#personal-wake-training)
keeps labeled audio and the resulting ONNX model in the local Somi config
directory. Only explicit recording actions save audio. The final six prompts
are reserved for evaluation.

The bundled model remains experimental. [Synthetic retraining](README.md#experimental-wake-retraining)
produces a separate candidate. It improved isolated wake detection but missed
some wake-plus-question examples and triggered on ordinary speech. Compare
both models on held-out EarPods recordings and long background samples before
replacing the installed model.

## Earlier design decisions

- openWakeWord for wake word — local, low-latency, MIT, no account and no API
  key (replaced Porcupine, which was key-gated and closed-source). Custom "hey
  somi" model trained locally via the openWakeWord pipeline (Piper synthetic
  clips + augmentation), committed to assets/wake/ and installed by setup.sh.
- Custom wake-word model quality - the committed hey_somi model is a SMOKE-TEST
  build (n_samples 2000, empty negative backgrounds) trained to validate the
  pipeline. It works but false-fires more than a full build.
  Retrain at larger scale (n_samples 10000+, real background/RIR data, more steps)
  when convenient and replace assets/wake/hey_somi.onnx{,.data}.
- faster-whisper for STT — CTranslate2 backend is much faster on CPU than
  stock Whisper; no GPU required, so it stays on the desktop.
- Qwen3.6-27B (Q4_K_M) for the LLM — the only machine that fits it is the LLM
  Box. Served over the LAN by llama-server (systemd) rather than loaded into the
  desktop process.
- OpenAI-compatible HTTP everywhere — llama-server and LM Studio both expose
  /v1/chat/completions, which means the LLM client is identical whether the brain
  is local, desktop, or a cloud API. This is what makes the toggle trivial and the
  RAG layer backend-agnostic.
- Kokoro-82M for TTS (default) — 82M-parameter ONNX model running on the
  desktop CPU, faster than real-time, voice quality far above Piper. Replaced
  Qwen3-TTS as the default: Qwen3-TTS on the Titan (bf16 emulated on Turing)
  was ~0.7x real-time (15s for a 10s reply), too slow for conversation. Kokoro
  solves the speed problem with no GPU, no server, no bf16.
- Qwen3-TTS (remote) kept as quality fallback — still the highest-quality
  option, served from the Titan when a natural voice is worth the latency.
  Requires the bfloat16 (not float16) config — float16 overflows on Qwen3-TTS
  (activations exceed fp16's ~65504 max, producing NaN). See server/README.md
  for the full gotchas (Triton removal, Turing caveat).
- config.toml + settings.py — moved config out of env-var-only into a TOML
  file with env-var override, so the settings GUI is just a form over a file.
  Also removed hardcoded paths/keys from committed code.
- Lazy model loading — whisper and Kokoro load on first use, so idle Somi
  uses near-zero resources. This is what makes the on/off switch trivial.
- Resample-to-device-rate playback — Kokoro outputs 24kHz but devices run
  44.1/48kHz; resampling once up front (scipy) instead of letting PipeWire do it
  live under load eliminated choppy/stretched audio when other sources play.

## Unified desktop architecture

**One Somi installation runs one assistant per user session.** The system
tray, main window and optional floating companion all control the same
assistant. Calendar, weather, reminders and future integrations belong inside
Somi. None creates its own tray icon, listener or application lifecycle.

The Windows desktop starts with `Run-Somi.cmd --tray`. See the
[implementation order](ROADMAP.md#desktop-application).

| Interface | Responsibility | Lifetime |
| --- | --- | --- |
| Windows system tray | Show status, open Somi, pause or resume listening, mute speech and quit | Available throughout the desktop session |
| Main window | Show status and edit preferences. Settings, conversations and integrations share this window as they are added | Open from the tray. Close to hide when the tray is available |
| Floating companion | Show a resizable circle, voice activity, brief replies and optional weather or calendar popups | Optional in Phase 4. Hiding it leaves the tray accessible |

For example, clicking the next appointment in the companion opens the
Calendar page of the existing main window. Closing that window returns to
the tray and restores the companion if enabled. The microphone and reminder
scheduler continue running unless explicitly paused or stopped.

### Core and desktop processes

Keep the Python core runnable without Qt for terminal use, development and
offline tests. One core owns microphone capture, loaded models, playback,
conversation state and scheduling. It owns the voice weather and calendar
context. Desktop agenda and forecast reads use the same service implementations
on a separate worker. A second launch should activate or attach
to the running instance before allocating audio devices or loading models.

Use **PySide6 with Qt Quick and QML** for the desktop. One Qt process owns
the tray icon and desktop windows. The main window uses a compact circle
for Home and a larger circle for Settings. Size future pages and panels
as circles where practical, with scrolling for content that exceeds the
available space. The future companion uses a separate frameless window
with docked popups. Keep rendering and input on the Qt event loop. Run
inference, network calls and scheduling outside that loop.

```text
Windows tray       Main window       Floating companion
     |                  |                    |
     +------------------+--------------------+
                        |
              PySide6 desktop controller
                        |
              Local commands and events
                        |
                    Somi core
             /          |          \
       Voice loop   Conversation   Tools and schedules
```

Use a user-scoped local connection between the desktop and core. The desktop
requests a state snapshot on connection, sends named commands and renders
state changes confirmed by the core. Show waiting, listening, thinking,
speaking, paused and error states consistently across views. Send only the
data needed by each view. Keep credentials out of QML, events and logs.
Response popups and developer transcripts require explicit opt-in.

Activity uses the larger circular window for Conversation, Memory and
Developer. Conversation requests bounded excerpts of completed chat turns
from the live core over the user-scoped pipe. Ordinary status and event
responses carry no transcripts. Memory reads the SQLite archive and
`facts.toml` on the desktop worker without recalling or sharing them.
Developer subscribes only while explicitly enabled on its visible tab.
It shows state changes and allowlisted numeric timings, then discards
the displayed data when hidden.

The Windows core reserves a named pipe for its user and session before voice
startup. The pipe accepts local clients from the owning account and carries
bounded JSON requests. The same reservation prevents a second launch from
opening a microphone or creating a reminder scheduler. A repeat launch
sends an activation request to the existing core.

The control protocol returns a snapshot with a core instance ID and a
revision. Clients can read recent state events after a revision and receive
a fresh snapshot if the core restarts or the cursor expires. A pause
request appears immediately in the snapshot. The paused phase is published
after the foreground has released its input stream.

The Windows tray has its own single-instance activation endpoint. It
attaches to the running core or starts it in a background process. Pipe
requests run on a Qt worker thread, and the notification-area menu, quick
controls and main window share the same confirmed snapshot. The future-Y2K desktop
style uses reflective silver spheres, translucent bubbles, and circular
controls on a pale blue and lavender surface. Cyan, magenta, lime and
silver signal core status in the status panel and Qt Quick window.

The settings editor exposes an explicit set of preferences to QML. It
validates edits and replaces the TOML file atomically, preserving comments
and unrelated settings. Environment overrides appear read-only. Restarting
the core applies all saved changes.

### Lifecycle and controls

- Opening a window or reconnecting the desktop must reuse the running core.
  On a lost connection, show a disconnected state and reconnect before
  offering actions that depend on live state.
- Pause listening releases the microphone. Muting speech controls audio
  output independently. Keep the reminder schedule intact under both controls.
- Closing the main window hides it while the tray is available. If the tray
  is unavailable, keep a visible way to reopen controls or quit.
- **Quit Somi** stops capture, playback and background work, closes local
  resources and exits the desktop and core. Preserve pending reminders.
- Backend selection and local server start/stop controls remain separate
  from microphone pause. Use the existing service manager. Cloud fallback
  requires an explicit user preference.
- Validate Windows first. Keep Linux terminal support independent of tray
  availability and test companion positioning on Wayland separately.

### Calendar integration

The read-only core in `somi.calendar` works with one or more calendar
providers. `CalendarManager.schedule(window)` reads a single snapshot.
`Schedule.events` keeps titles for local views. `busy()` and `free(minimum)`
return only time ranges. Transparent events appear on the schedule without
blocking time. Local timers and reminders remain separate.

Ranges use UTC instants and exclude the end. For all-day events, use
`TimeRange.days` with the source calendar's time zone and exclusive end date.
Each provider must fetch all pages, include events already underway, expand
recurring series and apply exceptions. Give each occurrence a stable ID
unique within the provider. The manager ignores cancelled instances and
identical duplicates. Conflicting copies or a failed read from any provider
raise `CalendarUnavailable` so callers cannot mistake missing data for free time.

The Windows launcher offers [Google connection controls](README.md#google-calendar-on-windows).
Desktop OAuth uses the system browser, a random loopback port, state and
PKCE. Only the client credentials and refresh token persist in a dedicated
Windows Credential Manager entry. Access tokens stay in memory. The Google
adapter requests expanded occurrences from the primary calendar with a
restricted field list. Status requests only the time zone. Disconnect removes
the credential locally and attempts Google revocation. The desktop opens
the same connection commands on request and reads a week or month at a time from
the primary calendar. It keeps agenda titles inside the desktop view.

The desktop submits structured timer and reminder commands over the local
core pipe. The foreground scheduler wakes to account for changes and is
the only announcement owner. A cancellation identifies the displayed
occurrence and leaves a reserved delivery alone. Neither agenda rows nor
reminder labels are part of ordinary lifecycle snapshots.

The voice loop checks for calendar commands after timers and reminders and
before entering chat. Recognized commands use fixed English patterns, never
model-generated calls. The pipeline reader fetches events on demand. A
completed spoken reply can retain query parameters, a local day and a single
timed event interval or opening start for follow-ups in this wake session.
Each reader writes to its own result. The foreground loop adopts that
result only after playback. A topic change clears the reference.
Calendar turns bypass chat history and developer transcripts. Remote speech
blocks calendar reads. Availability requests exclude titles at the API level.
An explicit weather follow-up uses the configured home forecast and selects
the hour in the destination time zone locally. No event fields or times enter
the weather API request. Ambiguous references require clarification.

Add creating and editing events after the main window can preview changes.
Request write access separately. Require confirmation of the calendar,
event, date, time zone and affected recurrence before each write. Make
attendee notifications and deletions explicit. Enforce this in the core
for voice and graphical commands alike.

## Longer-term proposals

### RAG (brainstorm)

Retrieval-augmented generation so Somi can answer from your own documents,
notes, and code. One retrieval layer serves all three LLM backends, because all
three are OpenAI-compatible and accept the same messages list.

- Retrieval is local: embeddings + a vector store on the desktop.
- Injection is identical regardless of backend: prepend the top-k retrieved
  chunks to the messages list before calling chat().
- No server-side RAG needed — the desktop retrieves and injects before sending,
  whether the backend is api, local, or desktop.

    query -> embed -> vector search -> inject top-k -> chat(messages)

Phase 5 starts with local retrieval. Sending excerpts to a cloud provider needs
user control. Hybrid search and re-ranking can follow after evaluation.

### Sentry Mode (brainstorm, post-vision)

Unattended-space monitoring. A hybrid detector -> captioner pipeline:

- YOLO watches the video stream cheaply (object detection). Fast but "dumb" —
  it flags "person detected" without describing what's happening.
- Florence-2 provides the detailed description, triggered only when YOLO sees
  something of interest.

    camera -> YOLO (fast, always-on) -> [interesting event] -> Florence-2 -> log/alert

- Compatible with PTZ webcams (e.g. Insta360) that can pan to look around.
  Note: PTZ control is a camera-integration concern, separate from the vision
  pipeline.
- Reality check: YOLO at 60fps is optimistic on the 9600X CPU (~15-30fps);
  60fps needs a GPU (the Titan over LAN, or a future card).
- Privacy: monitoring a shared space (roommates) needs clear consent surfaced
  in the UI, not just the code.

### .somi File Format (brainstorm, post-vision/GUI)

A portable, encrypted container for sharing Somi's output (context, files, voice
notes) between Somi instances.

- Compression: zstd (easy).
- Encryption: the real work is KEY EXCHANGE, not the cipher. Options:
  - shared passphrase -> symmetric (simplest; chacha20-poly1305 or age)
  - per-recipient keys -> asymmetric/PKI (proper, but a real project)
- Framing: it's "encrypted-at-rest, shareable bundle of context + files", not
  merely "a file format". The cipher is ~10% of the work; key exchange is 90%.
