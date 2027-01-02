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
wake word did not trigger.

## Phase 3.3.6D

Measured two live rounds on Windows with EarPods, local CPU Whisper small
with int8, and local Kokoro. Each round used a clock question, a read-only
Google Calendar request for a free hour tomorrow, an hourly weather
follow-up for that opening, and a one-sentence DeepSeek question about
leaves changing color. The first clock turn includes cold model loads.
The first weather turn made two Open-Meteo requests and the repeat used
the in-memory forecast. Each row is one successful sample. The first
DeepSeek prompt took a second attempt to reach the provider.

| Turn | Capture (ms) | Whisper (ms) | First text (ms) | First Kokoro synthesis (ms) | Capture end to playback dispatch (ms) | VAD end to playback dispatch (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clock, cold | 3,698 | 2,649 | 0 | 3,440 | 6,216 | 7,548 |
| Clock, repeat | 3,040 | 1,202 | 0 | 680 | 2,041 | 3,376 |
| Calendar, first | 4,163 | 1,339 | 586 | 1,871 | 3,954 | 5,294 |
| Calendar, repeat | 4,216 | 1,312 | 499 | 1,760 | 3,739 | 5,064 |
| Weather, uncached | 2,910 | 1,260 | 952 | 1,921 | 4,283 | 5,613 |
| Weather, cached | 3,138 | 1,417 | 1 | 1,701 | 3,249 | 4,579 |
| DeepSeek, first | 5,831 | 1,246 | 1,609 | 1,902 | 5,197 | 6,532 |
| DeepSeek, repeat | 6,257 | 1,491 | 713 | 2,031 | 4,641 | 6,059 |

Capture includes the wait for speech onset, the spoken prompt and the
silence tail. The tail from the last voiced frame detected by Silero to
capture end took 1,325–1,418 ms. First text includes any provider work from
the start of response reading. Playback dispatch measures the call to the
player. Actual device output onset and wake detection latency were outside
this manual-start run. Capture and dispatch timings are now included in the
normal text-free event log.

## Phase 3.4A

The Windows terminal launcher owns one headless core per user session.
The local named pipe provides state snapshots and recent events for the
next desktop controller. The terminal can attach, pause, resume, mute,
unmute, watch and quit. Linux keeps its terminal entry point.

Two simultaneous Windows launches were verified with the EarPods mic
and a temporary reminder database. The first core opened audio and the
second attached. Pause and resume, independent mute, clean quit,
preservation of a pending reminder, and watcher reconnection after
restart all passed. Offline checks cover cancellation while a provider
reply is pending and muting during playback.

## Phase 3.4B

Run `Run-Somi.cmd --tray` on Windows. The PySide6 tray and status panel
share confirmed core state and offer Open Somi, pause or resume listening,
mute or unmute speech, and quit. A second tray launch raises the existing
panel. The future-Y2K style pairs a circular chrome-rimmed status panel and
round controls with translucent bubbles on a pale blue and lavender surface.
Use that direction and the existing status colors for the Qt Quick window.

Before the visual revision, three native Windows launches with EarPods showed the panel in
0.37–0.60 seconds and reached wake listening in 4.76–5.30 seconds. The
tray process working set was 67.1–67.5 MiB after about three seconds idle,
excluding the core process. The icon registered in all three runs.
The live panel verified pause, resume, mute, unmute, and quit. A duplicate
tray launch reused the original core.

## Phase 3.4C

`Run-Somi.cmd --tray` opens the circular Qt Quick window. Home, the
tray menu and the circular Quick controls panel use the same controller
and core connection. Settings edits listening, speech, response, tool
and history preferences. It preserves unrelated TOML entries and honors
environment overrides. Restart Somi to apply all saved changes.

Home uses the Quick controls panel's pearl surface, orbit artwork and
chrome control icons, with angled navigation pills on the rim. The circle
grows or shrinks with a short fade between Home and Settings. Settings
scrolls inside the circle and fits the screen when expanded.
The separate Quick controls panel is 210 by 210 logical pixels with icon
controls and tooltips. Use circular windows for future pages and panels
where practical.

Native Windows verification used isolated named pipes and a synthetic
core. Closing hid the window to the tray, a second desktop launch
reopened it, and mute and quit went through the existing core
connection. Qt tests simulated tray unavailability and verified the
window and its quit control stayed accessible. The phase did not
require live voice input or playback.

One specification-only DeepSeek Harness attempt produced no files.
The QML, Python changes and tests were written and verified locally.

## Phase 3.4D

Open Activity from Home. Conversation shows up to five completed current
chat excerpts. Memory reads up to 20 saved exchanges and validated
entries from `facts.toml` on the desktop worker. Developer is opt-in and
shows core state and allowlisted timings. Leaving the view, hiding or
minimizing the window clears the display and turns diagnostics off.
Conversation text is absent from ordinary status and event replies.

Native Windows verification covered the circular Activity views over
an isolated named pipe with synthetic turns, a temporary archive and
fact file, and diagnostics enablement and minimization. Live speech
was outside this verification. One specification-only DeepSeek
Harness attempt returned no files. Implementation and tests were
completed locally.

## Phase 3.4E

Open Tools from Home. The Calendar tab offers a read-only primary calendar
agenda and Google connection controls. Reminders lists pending timers
and reminders and sends additions and confirmed cancellations through the
running core's scheduler. Weather uses saved preferences and optional
manual places to ask Open-Meteo for current or upcoming forecasts.
Weather settings are available from the tab. The window remains circular.

Native Windows verification covered the layout, week display, weather
settings navigation, and timer creation and confirmed cancellation over an
isolated user-scoped pipe. Calendar events and forecasts used synthetic
data. Live Google sign-in, requests to Open-Meteo and spoken delivery
were outside this verification. One specification-only DeepSeek Harness
attempt returned no files. Implementation and tests were completed locally.

The desktop polish keeps the circle and adds an animated Home orbit, a rounded
silver rim with overlapping controls, and two configurable chrome tool pins.
Quick controls shares Home’s orbit animation and stops it while hidden.
Calendar has a selectable month grid and a combined period toolbar. Weather opens
directly to Today or Week with one location field, illustrated current conditions,
vertical temperature charts, and destination-local dates and times.

## Next session

Public web lookup was added after 3.4E. Enable it in **Settings → Web search**.
Auto tries native search on the official DeepSeek API, then DDGS if needed.
DDGS is also directly selectable with any model. Brave Answers remains a
separate keyed option. The keyless worker returns up to five DuckDuckGo
excerpts for the configured model to summarize. Source links stay in current
Activity. When lookup fails, voice confirmation or the Activity button opens
the system default browser using the selected search engine (Google by default).
Offline fixtures cover the routes, citations, and confirmation. A live public
library query returned five usable DuckDuckGo results from the isolated worker.
Live model summarization, native DeepSeek and Brave were not exercised.
Direct and indirect follow-up questions reuse the last public lookup subject.
It stays in memory across wake activations for 90 seconds after the last lookup.
An unrelated request, stop command, or cancellation clears it.

Begin **3.4F** with calendar creation and editing, separate write
authorization and confirmed previews.

The baseline is **402 desktop tests and 5 server tests**. See
[ROADMAP.md](ROADMAP.md) for phase details, [DESIGN.md](DESIGN.md) for
architecture and [AGENTS.md](AGENTS.md) for the development workflow.
