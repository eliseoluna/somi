# Somi roadmap

Windows is the primary target. See [DESIGN.md](DESIGN.md) for architecture,
[README.md](README.md) for setup and [AGENTS.md](AGENTS.md) for development.
Checked items have an implementation. Hardware and provider checks are listed separately.

## Phase 1 — Stability · complete

- [x] Recover from API errors and skip empty requests.
- [x] Separate recording start and silence timeouts.
- [x] Bound conversation history and reuse the wake model.
- [x] Add structured logs and an offline test suite.
- [x] Provide Windows setup and launch scripts.

## Phase 2 — Natural conversations · wake validation pending

- [x] Stream DeepSeek responses.
- [x] Speak one sentence at a time with Kokoro.
- [x] Detect speech locally with Silero.
- [x] Interrupt playback with a replacement question.
- [x] Allow follow-ups without repeating the wake word.
- [ ] Validate a production wake model. Synthetic and personal candidates exist. Keep the
  bundled detector until real-world performance supports a change.

## Phase 2.5 — Conversation polish · in progress

- [x] Overlap streaming, synthesis and playback with bounded buffering.
- [x] Detect interruptions while waiting for a response, during synthesis,
  between sentences and during playback. Drop queued speech and keep interrupted replies out of history.
- [x] Handle standalone stop, never mind and go to sleep commands locally.
- [x] Measure transcription, first token, first audio and total turn time
  without recording speech or text in logs.
- [x] Recover from a disconnected microphone without silently switching inputs.
- [ ] Compare wake recall, clipped first words and false wakes per hour on real
  EarPods speech, ordinary conversation and background noise. Initial live
  trials found missed wake-plus-question attempts. Use the [local check](README.md#check-the-wake-word-locally)
  for more trials and longer background measurements. Offline replay
  preserved first words on both held-out questions. Live handoff and
  sustained false-wake measurements remain open.

Before closing this phase, run the offline suite and a live Windows session.
Check early interruptions, multiple follow-ups, silence, a provider failure,
device reconnection and both listening settings. Compare response latency and
gaps between sentences against the sequential implementation.

## Phase 2.6 — Code quality and reliability

- [x] Batch 1. Recover from speech model and decoding failures, normalize
  spoken replies, configure Whisper language and unify the launcher.
- [x] Batch 2. Trim desktop dependencies, verify a clean install and align
  default endpoints, configuration paths and model downloads.
- [x] Batch 3. Repair desktop service management and harden remote TTS.
- [x] Batch 4. Share the wake and capture stream, train a personal candidate
  and compare on held-out speech. Longer live checks remain in Phase 2.5.
- [x] Batch 5. Configure [GitHub Actions](.github/workflows/tests.yml) for Windows
  and Ubuntu, document local reproduction and update the roadmap.

After the workflow is pushed, confirm both hosted jobs pass on a fresh checkout.
Keep live device and wake validation tracked separately under Phase 2.5.

## Phase 3 — Personal assistant · in progress

- [x] Add opt-in [SQLite history](README.md#optional-conversation-history)
  with retention, deletion and per-launch recall controls.
- [x] Configure [tone, reply length and units](README.md#personality-and-preferences).
  Keep manually maintained facts separate from conversation history. Share up
  to three explicitly selected facts per launch.
- [x] 3.3.1. Register read-only tools, validate streamed calls and bound follow-up requests.
- [x] 3.3.2. Add [time, dates, calculations and conversions](README.md#time-dates-and-calculations)
  with local shortcuts. Live provider and voice checks remain open.
- [x] 3.3.3. Add [opt-in Open-Meteo weather](README.md#weather-and-forecasts),
  local shortcuts, conversational follow-ups and caching. Live Tokyo checks
  covered the provider and local synthesis. Live DeepSeek and mic checks remain open.
- [x] 3.3.4. Add [persistent timers and reminders](README.md#timers-and-reminders),
  daily and weekly repeats, confirmed cancellation and missed-alert recovery.
  Validate live wake-to-alert timing on EarPods. Background startup and
  notifications remain future Windows tray work.
- [ ] 3.3.5. Connect a calendar with read-only access first.
- [ ] 3.3.6. Validate multi-tool reliability, permissions and latency.
- [ ] 3.3.7. Benchmark optional semantic routing against shortcuts and DeepSeek.
  Compare a small local classifier, embeddings, Jev and OpenJEV on synthetic
  utterances. Measure errors, latency, memory, CPU/GPU use, privacy and cost
  before adopting another runtime. Keep permissions deterministic.
- [ ] Add a Windows tray control, then a settings and conversation window.
- [ ] Support authorized local actions with clear permission boundaries.

## Later proposals

| Phase | Scope |
| --- | --- |
| 4 | Floating companion, response popups and glance views |
| 5 | Local document retrieval with explicit control over cloud context |
| 6 | Opt-in screen awareness |
| 7 | Advanced automation and optional sentry mode |
| 8 | Portable `.somi` profiles and distribution |
