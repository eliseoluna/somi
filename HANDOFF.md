# Somi handoff

Phase 3.3.6A and B shipped in `55e4fcd`. Somi accepts more calendar, weather,
timer and reminder phrasing. A completed calendar answer can support a
follow-up about the event time, free time afterward or the weather then.
Calendar references stay local and expire when the topic or wake session changes.

## Phase 3.3.6C

Offline checks pass for missing or expired Google authorization, calendar and
weather failures, and recovery on a new request. The voice path prompts for
calendar reconnection when Google rejects the stored authorization. Failed
calendar lookups supply no availability or event time to follow-ups.

Google Calendar status and a title-free primary calendar lookup passed live.
After account-side revocation, the CLI and the spoken calendar answer on
EarPods both asked to reconnect. The Google reconnect command restored
read-only access, and a spoken calendar query succeeded afterward.

The EarPods test used a single timed appointment in memory to verify the event
end time, weather then, free time afterward and clearing context between
conversations. The test started conversations manually after the normal
wake word did not trigger. Recheck wake activation before running 3.3.6D
measurements that include the wake path.

## Next session

1. Continue **3.3.6D** with capture, Whisper, provider and Kokoro latency
   measurements.
2. Begin **3.4A** with the shared desktop lifecycle. The tray and PySide6/QML
   window follow it.

The baseline is **346 desktop tests and 5 server tests**. See
[ROADMAP.md](ROADMAP.md) for phase details, [DESIGN.md](DESIGN.md) for
architecture and [AGENTS.md](AGENTS.md) for the development workflow.
