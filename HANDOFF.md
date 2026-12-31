# Somi handoff

Phase 3.3.6A and B shipped in `55e4fcd`. Somi accepts more calendar, weather,
timer and reminder phrasing. A completed calendar answer can support a
follow-up about the event time, free time afterward or the weather then.
Calendar references stay local and expire when the topic or wake session changes.

## Next session

1. Continue **3.3.6C** with permission and failure recovery checks. Cover
   expired Google authorization, tool failures and live EarPods follow-ups.
2. Continue **3.3.6D** with capture, Whisper, provider and Kokoro latency
   measurements.
3. Begin **3.4A** with the shared desktop lifecycle. The tray and PySide6/QML
   window follow it.

Google sign-in, token refresh and a read-only primary calendar lookup were
verified live. Live revocation and the new EarPods follow-up flow remain to
be verified.

The baseline is **342 desktop tests and 5 server tests**. See
[ROADMAP.md](ROADMAP.md) for phase details, [DESIGN.md](DESIGN.md) for
architecture and [AGENTS.md](AGENTS.md) for the development workflow.
