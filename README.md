# Somi

Somi listens for “Hey Somi”, transcribes speech with Whisper, requests a reply from an OpenAI-compatible model and speaks it using Kokoro. The bundled wake detector is experimental and can trigger unintentionally.

## Windows x64

1. From the repository folder, run `setup.cmd`. The first run needs internet access for uv, Python 3.11, the locked dependencies and speech models. Setup keeps existing configuration files.
2. Run `Run-Somi.cmd`. A new Windows configuration uses DeepSeek Flash. Enter your DeepSeek key once at the hidden prompt. Somi saves it in Windows Credential Manager for future launches. Press Ctrl+C to stop.
3. Say “Hey Somi” and start speaking within four seconds. Somi ends a recording after about 1.3 seconds of silence or 20 seconds total.

With the default Windows setup, audio processing stays local. DeepSeek receives the transcript and up to five previous exchanges. API usage may incur charges. Conversation history is held in memory until the process exits. Console events omit conversation text.

### Control a running instance

On Windows, run `.\Run-Somi.cmd --tray` to open the desktop window and add
the Somi icon to the notification area. Launch it again, click the icon,
or choose **Open Somi** from the tray menu to reopen the window. Use the
window or tray menu to pause listening, mute speech, or quit. Windows
may put the icon under the taskbar overflow arrow. Closing the window
hides it while the tray is available. Without a tray, the window stays
accessible and **Quit Somi** exits.

Home is a compact circular window. Choose **Settings** on its rim to
open a larger circle, then choose **Home** to return to the compact size.
Use the diagonal arrow to expand Settings further when the screen has room.
Change the left and right Home shortcuts under **Settings → Home tool pins**.

Choose **Quick controls** from the tray menu to open the smaller circular
status panel. Hover over an icon to see its action. Drag the background to
move the panel and use **×** or **Esc** to dismiss it.

Use **Settings** in the main window to edit listening, speech, response,
tool and history preferences. **Save settings** updates your local
`config.toml`. Quit and relaunch Somi to apply all changes. Settings
supplied by environment variables are read-only in the window.

Open **Activity** on Home to view:

- **Conversation** shows excerpts from up to five completed chat exchanges
  in the current session.
- **Memory** shows up to 20 recent saved exchanges and the valid entries
  in your local `facts.toml`. Viewing them leaves the archive and fact
  sharing settings untouched.
- **Developer** shows text-free core state changes and the latest turn
  timings after you choose **Enable diagnostics**. Leaving the view,
  minimizing the window, or closing it disables the display and clears
  its contents.

Open **Tools** on Home for the Google Calendar agenda, timers and
reminders, and forecasts. Each view stays inside the circular window.

- **Calendar** loads the primary calendar on request. Switch between a weekly
  agenda and a month grid, then select a date in the grid to see its events.
  **Connect** opens Google’s read-only consent flow and **Disconnect** removes access.
- **Reminders** lists pending timers and reminders from the running
  core. Add a timer with a duration such as `10 minutes`, or give a
  reminder a name and a time such as `tomorrow at 9 am` or
  `every Monday at 9 am`. Confirm before cancelling a listed item.
- **Weather** loads the configured home forecast when opened. **Today** shows
  current conditions, daily highs and lows, and remaining hourly forecasts.
  **Week** shows seven days starting today. Enter a place as
  `City, state, country` and press Enter to look it up. Use **Weather settings**
  to enable Open-Meteo or set a home. Restart the core to apply saved settings
  to voice requests.

The desktop starts the core if needed. If you still need to enter an API key,
start `.\Run-Somi.cmd` in a terminal first. Existing Windows installs can
rerun `setup.cmd` to install the tray dependency.

Windows runs one core per user session. A second launch attaches to the
running core. To apply startup options such as `--dev`, quit and relaunch.
From another PowerShell window in the repository, use these commands.

| Command | Action |
| --- | --- |
| `.\Run-Somi.cmd --core status` | Read the current core state |
| `.\Run-Somi.cmd --core watch` | Follow state changes and reconnect after a restart. Press Ctrl+C to stop watching. |
| `.\Run-Somi.cmd --core pause` or `--core resume` | Release or reopen the microphone |
| `.\Run-Somi.cmd --core mute` or `--core unmute` | Control spoken output independently of listening |
| `.\Run-Somi.cmd --core quit` | Stop the core and keep pending reminders |

Reminders can still speak while listening is paused. Muting leaves due
reminders queued for delivery once speech is enabled again.

### Configuration and upgrades

Windows setup creates a DeepSeek config. Linux setup and the built-in local
server defaults use `127.0.0.1` on ports 8080 (LLM) and 8081 (remote speech).
For a separate LAN LLM, set its URL in your config. Remote speech requires
a dedicated `SOMI_TTS_TOKEN` and HTTPS or a loopback tunnel. See the
[server upgrade instructions](server/README.md). Existing
configs keep their URLs. Check them before starting Somi on a new network.

Setup and runtime use the same directory for `config.toml`, the bundled wake
detector and Kokoro. The default is `%USERPROFILE%\.config\somi` on Windows
and `~/.config/somi` on Linux. An absolute `XDG_CONFIG_HOME` moves that root
to `$XDG_CONFIG_HOME/somi`. Relative values are ignored. `SOMI_CONFIG` selects
only the config file. Explicit model paths in an existing config still win.
Setup prints the config path and adds missing sections and settings from
`config.example.toml`. It preserves your existing values and comments. Before
changing an existing file, it saves a timestamped backup next to it, such as
`config.toml.20261230-121806-706415.bak`. Keep backups private since they
contain the full original file. An up-to-date file is left alone.

After dependencies are installed, you can update just the configuration
without downloading speech models. On Windows run
`.venv\Scripts\python.exe setup_models.py --deepseek --config-only` from the
repository. On Linux run `uv run setup_models.py --config-only`.
The DeepSeek preset applies only when creating a new file. Restart Somi
after editing your settings.

Run `setup.cmd` or `./setup.sh` to apply the smaller desktop dependency set
and verify model files. The optional Qwen speech server has its own environment.
Both installers use `setup_models.py` to check SHA-256 hashes for Kokoro and
openWakeWord feature files and load Whisper small. Whisper uses its own cache.

If setup reports a checksum mismatch, inspect the named file. Move it aside before rerunning setup if you want a fresh copy. Rerun setup after rebuilding the virtual environment to reinstall the wake models.

### Optional public web lookups

In **Settings → Web search**, enable public web lookups, choose a search backend,
and save. For terminal-only use, configure `[web_search]` in `config.toml` with
`enabled = true` and the corresponding `backend` value.

| Backend | Behavior |
| --- | --- |
| **Auto** (`auto`) | Tries built-in DeepSeek search with the official DeepSeek API, then uses DuckDuckGo if needed. Other model backends start with DuckDuckGo. |
| **DuckDuckGo (DDGS)** (`ddgs`) | Searches DuckDuckGo with no search API key and summarizes results using your configured model. You can select it with any local or API model, including DeepSeek. |
| **DeepSeek** (`deepseek`) | Uses built-in search and your existing key with the official DeepSeek API. |
| **Brave Answers** (`brave`) | Uses a separate Brave Answers API key. |

Say “Look up the Huntsville public library” or “Tell me a little about
the science museum in Huntsville, Alabama.” Somi can combine spelled letters
such as C-O-N-N-E-X when searching. **Activity → Conversation** shows clickable
source links for a sourced answer.
During the same voice conversation, you can follow up with a question like
“Where are their offices?” and Somi will search using the previous lookup’s
subject. If the listening window closes, wake Somi again within 90 seconds
of the last lookup to continue. An unrelated request or a stop command clears
the subject.

If Somi can’t give a sourced answer, say “open in my browser” when prompted
or click **Open in browser** in Activity. Somi opens your system’s default
browser and uses the separate **Browser search engine** setting. It defaults
to Google and also offers DuckDuckGo and Bing. Set `browser_engine` in
`config.toml` for terminal-only use.

Only the lookup query goes to the search provider. With DDGS, Somi sends the
query and a few result excerpts to the configured model for summarization.
That step runs on your machine with a local model or goes to your API provider
with an API model. Chat history and remembered facts stay out of search.
Somi keeps the reply and links in the current Activity session.

If selecting Brave Answers, supply a key with
[Brave Answers access](https://api-dashboard.search.brave.com/documentation/services/answers).
On Windows, `.\Run-Somi.cmd --set-search-key` saves it at a hidden prompt
and `.\Run-Somi.cmd --forget-search-key` removes it. You can also supply
`SOMI_WEB_SEARCH_API_KEY` in the environment. Provider usage can incur charges.

### Google Calendar on Windows

Calendar access is optional. Somi reads one Google account's primary calendar
on request. Normal voice startup does not contact Google Calendar.

1. Create a **dedicated Somi project** in [Google Cloud](https://console.cloud.google.com/)
   and enable the [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com).
   Use a separate project because [revocation affects all grants for the project](https://developers.google.com/identity/protocols/oauth2/native-app#tokenrevoke).
2. In Google Auth Platform, configure branding and audience. For a personal
   account choose External and add your Google address as a test user.
   Under Data Access add `https://www.googleapis.com/auth/calendar.events.owned.readonly`.
   This permits reading events on calendars you own. Somi queries only the primary one.
3. Under Clients, [create a Desktop app OAuth client](https://developers.google.com/workspace/guides/create-credentials#desktop-app).
   Download the client JSON and save it as
   `%USERPROFILE%\.config\somi\google-calendar.json`, or use the Somi directory
   under your absolute `XDG_CONFIG_HOME`. Keep it private and outside Git.
4. From PowerShell in the repository, run `.\Run-Somi.cmd --calendar connect`.
   Review the permissions in your browser and finish within three minutes.
   Check the terminal for the result. You can remove the JSON after connecting.
   Keep a secure copy for reconnecting.

Run `.\Run-Somi.cmd --calendar status` to check access online without reading
event details. If your external app is in Testing, Google [expires the refresh
token after seven days](https://developers.google.com/identity/protocols/oauth2#expiration).
Run the connect command again to renew access.

Run `.\Run-Somi.cmd --calendar disconnect` before switching accounts.
This removes the saved Windows credential and requests revocation at Google.
If offline or revocation fails, [remove access manually](https://myaccount.google.com/connections).
The DeepSeek key is independent. These commands exit without starting speech.

#### Ask about your calendar

Use local Kokoro speech and tools mode `auto`, `enabled` or `local`. After
“Hey Somi”, try these questions.

| Say | What Somi checks |
| --- | --- |
| “What's on my calendar today?” | Up to four events and a count of any others |
| “What's on my calendar next month?” | The full following calendar month |
| “Can you check about next week?” | Repeat the previous calendar query for next week |
| “When's my next appointment?” | The next event starting in the next 30 calendar days |
| “Am I free tomorrow afternoon?” | Up to three openings without reading titles |
| “What about Friday?” | The same question for Friday afternoon during this conversation |
| “Find me a free hour this week.” | The first available hour from 9 AM to 5 PM, including weekends |

You can also say “Anything planned tomorrow?”, “How busy am I tomorrow?”
or “Do I have anything going on tomorrow?” After a weather question,
“What's tomorrow looking like?” continues the forecast. Otherwise it checks
your schedule.

If Somi reads one timed appointment, try “When does it end?”, “Am I free
afterwards?” or “Am I free that day?” Somi checks openings after the event
until local midnight. If several events match, try “When's my next appointment?”
to select a single event.

With weather enabled and a home city configured, ask “Will it rain then?”
after a single timed event or opening. Somi uses the hour containing the
start time, or the end time if you just asked when the event ends.
It selects the hour locally from the home forecast. It never uses the
event location for this lookup. Multiple openings need a more specific
request. These references expire when the topic changes or Somi goes
back to listening for the wake word.

“This month” covers today through month end. “Check for next month” works
as a follow-up in the same conversation. After a new wake, mention your
calendar again. Times use the computer's local clock. Weeks start Monday. Morning means
6 AM to noon, afternoon noon to 6 PM and evening 6 to 10 PM. A period
overrides the default 9 AM to 5 PM slot search. Availability starts no
earlier than now. Slot suggestions do not reserve time. The next event can
be any calendar entry, including an all-day event. Exact-time questions
and creating or modifying appointments are not supported yet.

Recognized calendar requests bypass the language model and saved history.
Developer mode shows the route without the question or reply. Remote speech
disables calendar reads. Availability requests omit titles. Schedule and
next-event answers speak titles aloud, so consider who can hear them.
The local parser recognizes specific English phrases. Other wording may go
to your configured language model. Use the examples without personal details.

### Time, dates and calculations

Common English requests with numeric digits can skip the LLM entirely. Try
“What time is it in Tokyo?”, “How many days until Christmas?”, “What's 18
percent of 245?” or “Convert 72 degrees Fahrenheit to Celsius.” The clock
uses your computer's local time unless you specify a zone. Run setup again
after upgrading to install the timezone database.

For other phrasing, DeepSeek can request local calculations, date differences,
IANA time zones and conversions between Celsius, Fahrenheit and kelvin,
kilometers, miles, meters and feet, or kilograms and pounds. It receives
the tool results in a second request, which can add latency and token charges.
The calculator supports decimal arithmetic with parentheses and the four
basic operations. It rejects division by zero and expressions over 120 characters.

Set `mode` in the optional `[tools]` section of `config.toml`.

| Mode | Local shortcuts | Provider tool calls |
| --- | --- | --- |
| `auto` (default) | Yes | Only at `https://api.deepseek.com` |
| `local` | Yes | Disabled |
| `enabled` | Yes | Also enabled for compatible custom endpoints |
| `off` | No | Disabled |

**Local shortcuts do not make Somi offline.** Other questions still go to the
configured provider. Completed local exchanges can appear in later conversation
context or saved history. Remote TTS, if enabled, still receives spoken text.

### Timers and reminders

With the default tools mode, say “Hey Somi” and try the following commands.

| Say | Result |
| --- | --- |
| “Set a timer for five minutes.” | Starts a countdown. Multiple timers can run together. |
| “How much time is left?” | Reads active timers and their numbers. |
| “Timer for three minutes.” → “How much longer?” | Starts a timer, then reads the remaining time on active timers. |
| “Add a reminder to walk in ten minutes.” → “Read them back.” | Creates a reminder, then lists pending reminders. |
| “Remind me in 30 minutes to check the laundry.” | Saves a one-time reminder. |
| “Remind me tomorrow at 9 AM to call Alex.” | Uses your computer's local clock. |
| “Remind me every day at noon to stretch.” | Repeats daily. |
| “Remind me every Friday at 6 PM to water the plants.” | Repeats weekly. |
| “List my reminders.” | Reads upcoming reminders and their numbers. |
| “Cancel reminder number two.” | Asks for confirmation. Say “yes” within 30 seconds to cancel the item, including future repeats. |

Use AM or PM for ambiguous hours. Relative durations can be up to 365 days.
Creation takes effect before the spoken confirmation. If you interrupt it,
check the list before asking again. With follow-ups disabled, use the wake
word again to confirm cancellation. “Never mind” leaves the item intact.

**Somi must be running and the computer awake to announce alerts.** Alerts
wait for a conversation turn to finish. Overdue items are announced when
Somi resumes listening or starts again. A missed repeating reminder catches
up once. Failed playback can retry after two minutes. No Windows background
service or notification is installed. Setting `tools.mode = "off"` at launch
pauses both schedule commands and announcements.

Recognized commands stay out of LLM requests and conversation history.
Unsupported phrasing can reach the LLM, which cannot change the schedule.
The configured speech backend receives announcement and confirmation text,
including when using remote TTS. Developer mode displays it in the terminal.
Pending items are stored as unencrypted text in `reminders.sqlite3` in the
Somi config directory, independently of history retention and deletion.
Delivered one-time items and confirmed cancellations are removed.

### Weather and forecasts

Weather is off by default. Add this section to `config.toml` and restart Somi.
Replace the example with your city, full state or region and two-letter
country code. Leave the three location fields empty for named places only.

```toml
[weather]
enabled = true
city = "Portland"
region = "Oregon"
country = "US"
cache_minutes = 10
```

Try “What's the weather outside?”, “What's the weather in Tokyo, Japan?”,
“How about Saturday?”, “What time is sunset tomorrow?” or “What's the UV
index today?” For ambiguous names, repeat the question with city, region and
country, for example “Weather in Portland, Oregon, US.” Forecast days use the
destination's calendar. A short day follow-up can reuse the last completed
weather request for up to two minutes within the same wake session. A new
topic clears that context. Try “Will it rain tomorrow?” or “Do I need an
umbrella tomorrow?” for a daily forecast including precipitation chance.

Set `personality.units` to `metric` or `imperial` to override the default
(imperial for configured country `US`, metric otherwise). Current conditions
refresh after 1–60 minutes, hourly forecasts after 30 and daily forecasts
after 60. Somi caches city lookups and forecasts in memory. If a refresh fails,
Somi can use data up to 30 minutes past expiry and reports its age.

**Network and privacy.** Open-Meteo receives city searches, optional country
codes and forecast coordinates. Somi does not use GPS or an IP location
lookup. With weather enabled, `tools.mode = "local"` still contacts Open-Meteo
for shortcut matches. Set `weather.enabled = false` or `tools.mode = "off"`
to stop weather lookups. More involved questions such as “Will I need a coat
tomorrow afternoon?” can send selected forecast results to the LLM for
advice. Somi omits configured location fields and coordinates from those
results. Places you say aloud and previous exchanges can appear in LLM context.

Weather data from [Open-Meteo](https://open-meteo.com/) and location data
from [GeoNames](https://www.geonames.org/) via [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api).
Somi summarizes conditions and converts units under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The free API is for [noncommercial use within service limits](https://open-meteo.com/en/terms).

### Personality and preferences

Add or edit this section in `config.toml` and restart Somi.

```toml
[personality]
tone = "warm"
length = "brief"
units = "metric"
```

| Setting | Default | Other choices |
| --- | --- | --- |
| `tone` | `neutral` | `warm`, `direct`, `playful` |
| `length` | `standard` (two or three sentences) | `brief` (one), `detailed` (up to six) |
| `units` | `default` | `metric`, `imperial` |

These settings guide the language model. Actual replies can vary.
Change `tts.voice` separately to change the speaking voice.

### Remembered facts

Somi only remembers facts you enter yourself. Create a plain UTF-8 file named
`facts.toml` in the Somi config directory (by default `%USERPROFILE%\.config\somi`
on Windows). This file is unencrypted. Never put secrets in it.

```toml
city = "Oslo"
favorite_food = "Waffles"
```

Start Somi with the keys you want to share. For example, to share just the city,
run `.\Run-Somi.cmd --fact city` on Windows or `uv run somi --fact city` on Linux.
Repeat `--fact` for up to three distinct keys. Each key starts with a lowercase
English letter and uses up to 32 lowercase letters, digits or underscores.
Use a single line of 1–120 printable characters per value.

**Every conversational request during that launch includes the selected facts**
even when the question is unrelated. Check the provider before sharing. With
no `--fact`, Somi leaves the file unopened, including with `--recall-history`.
Stop Somi and edit or remove the file to change or forget facts. History
controls are independent. A reply or transcript that mentions a fact can still
be saved and recalled. Clearing history leaves `facts.toml` intact.

### Optional conversation history

The default keeps the last five exchanges in memory only. To save completed
turns across launches, add this section to `config.toml` and restart Somi.

```toml
[history]
retention_days = 7
```

Choose 1–365 days. Somi stores transcripts and original replies as **unencrypted
text** in `history.sqlite3` under the Somi config directory. It saves no audio.
Expired rows are removed at startup and on each saved turn while enabled.
Setting this back to `0` stops saving, recall and cleanup. Existing rows remain
until cleared or cleanup runs again.

| Windows command | Effect |
| --- | --- |
| `.\Run-Somi.cmd` | Start with fresh context, even when saving is enabled. |
| `.\Run-Somi.cmd --recall-history` | Include up to five recent saved exchanges in requests to the current LLM provider for this session. Requires saving enabled. |
| `.\Run-Somi.cmd --clear-history` | Delete all saved exchanges and exit without starting the mic or asking for a key. Works with saving disabled. |

On Linux, use `uv run somi` with the same flags. Stop running sessions before
clearing so they release their in-memory context and stop writing. All configs
using the same Somi directory share this archive. Check your provider before
recalling conversations. Clearing local history cannot delete provider copies.

### Optional desktop llama-server

For local process management set `llm.backend = "desktop"`, use a loopback
HTTP base URL such as `http://127.0.0.1:8080/v1`, and set `service.model_path`
and `service.llama_server_bin`. Run `uv run python -m somi.service status`.
Use `start`, `stop` or `restart` for a managed instance. A server that already
returns a model list is left running. Somi never takes ownership of it.

If upgrading from a numeric `llama-server.pid`, stop any old server manually
and move the old PID file aside after checking the process. Somi refuses to
signal a process using an unverified PID. DeepSeek and Kokoro need no server.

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

If that microphone is unavailable, Somi waits and checks again every two
seconds. Reconnect it and say "Hey Somi" again. An audio failure ends the
current turn. Somi keeps existing history and returns to wake detection
after the input is available. Press Ctrl+C to quit while waiting. Set
`input_device = ""` to follow the system default. Playback uses the default output.

### Transcription and speech

Whisper defaults to English for short commands. Set `language = "auto"` in
the `[stt]` section of your config to restore automatic detection, or supply
a Whisper language code. `SOMI_STT_LANGUAGE` overrides that setting. This
only affects transcription. The prompt and speech formatting use English.

Somi expands dollar amounts, percentages, temperatures and common arithmetic
operators for playback. It reads decimals digit by digit after “point” and
uses “about” when rounding long temperature readings to two decimal places.
History keeps the original reply. If transcription,
synthesis or audio decoding fails, check the logged stage and error type.
A failed turn returns to wake detection.

### Speaking with Somi

Somi prepares the next sentence while the current one plays. After Whisper
transcribes your request, you can interrupt while Somi waits for a reply,
prepares speech or plays it. Speak your replacement question directly.
Interrupted replies stay out of history.

Say "stop", "never mind" or "go to sleep" on their own to return to wake
detection. Somi handles these commands locally after transcription, including
when you interrupt. They leave existing history intact.

After a successful answer you have five seconds to start another question
without saying "Hey Somi". Silence, a blank transcript or a failed request
returns Somi to wake detection. In-memory context still lasts until exit. Nearby speech
during response generation, playback or the follow-up window can be transcribed and sent to your
configured provider. Use EarPods or other headphones to avoid speaker feedback.
There is no acoustic echo cancellation.

These settings go in the existing `[audio]` section. Set `interruptible = false`
to turn off listening while Somi prepares and speaks a reply and `follow_up_sec = 0` to require the
wake word after each answer. The allowed window is 0 to 20 seconds.

```toml
interruptible = true
follow_up_sec = 5
```

## Development

For live diagnostics, run `.\Run-Somi.cmd --dev` on Windows or
`uv run somi --dev` on Linux. Try “What's the weather for today?” The
terminal shows Whisper's transcript, the route, tool use, weather lookup
status, time to first audio and the completed reply. An Open-Meteo API
line indicates a network attempt. A cached forecast can skip the network.
The reply is shown before speech formatting, after successful playback.

Developer mode applies only to this launch. **Transcripts and replies may
contain private information.** Terminal scrollback, screen sharing and output
redirection can expose it. Somi writes no separate debug file. The flag
doesn't change SQLite retention, recall or the structured event log.
Restart without `--dev` to return to normal.

See [ROADMAP.md](ROADMAP.md) for phase status. Successful turns log durations
in milliseconds without the transcript or reply.

| Field | Measurement |
| --- | --- |
| `capture_ms` | Start of recording to end of capture, including speech onset and trailing silence. Omitted for audio already captured during an interruption. |
| `transcription_ms` | Local Whisper transcription |
| `first_token_ms` | Start of response reading to the first nonempty text chunk, including any provider or tool work before that chunk |
| `first_synthesis_ms` | First call to the speech engine, including any model loading |
| `first_audio_ms` | End of capture to the first synthesized WAV, before device playback |
| `playback_dispatch_ms` | End of capture to the first call to playback, before the OS and device start output |
| `elapsed_ms` | Start of the turn through playback, including initial recording for ordinary turns |


Run the offline tests from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests simulate microphone input, playback and API requests. They do not require credentials.

### GitHub Actions

[Somi tests](.github/workflows/tests.yml) runs on pull requests and pushes
to `master` or `main`. In GitHub, open **Actions → Somi tests** and select a
run to see the Windows and Ubuntu results. Each runner checks the locked
Python 3.11 environment, launcher, desktop tests and speech server tests.
Ubuntu also checks the syntax of `setup.sh`.

To reproduce the checks with uv from the repository root, run these commands.
On Windows, use `.\.uv\uv.exe` in place of `uv` if you used `setup.cmd`.
On Ubuntu, install `libportaudio2` and `libsndfile1` first.

```sh
uv sync --locked --python 3.11 --group server-test
uv pip check
uv run --offline --no-sync somi --help
uv run --offline --no-sync python -m unittest discover -s tests -v
uv run --offline --no-sync python -m unittest discover -s server -v
```

The dependency installation needs network access on a fresh runner. The tests
use synthetic input and a simulated GPU model. They skip model provisioning
and require no personal recordings, provider keys or live services. The
optional `server-test` group keeps FastAPI out of normal desktop installs.
A passing run still leaves physical EarPods, real providers and GPU inference
for manual testing.

### Check the wake word locally

Close any running Somi voice loop. Run this command from the repository root
and wait for "Listening". It uses the selected microphone and compares the
bundled detector with available synthetic and personal candidates. Audio stays in memory. The
check does not transcribe speech, contact a provider or change your settings.

```powershell
.\.venv\Scripts\python.exe check_wake.py --seconds 40
```

Say "Hey Somi" twice, then "Hey Somi, what time is it?" twice, followed by
"I think so" and "Can you set a timer?" Leave three seconds between phrases.
Compare trigger times against the voice intervals. Scores at or above 0.5
trigger the detector. Interval peaks include about one second after speech
to account for delayed detections. Three consecutive frames below threshold
separate events. These are detector events, not counts of full conversations.

For a background check, run the following during normal activity without
saying the wake word. The hourly figure is an estimate. Repeat over longer
sessions before comparing models.

```powershell
.\.venv\Scripts\python.exe check_wake.py --background --seconds 600
```

### Personal wake training

Run `.\.venv\Scripts\python.exe record_wake.py` from PowerShell. Each click
records four seconds. Read the prompt once or stay silent for a room sample.
Previous lets you redo a prompt. The recorder resumes at the first missing
clip. It keeps unencrypted WAV files in `wake-training` under the Somi config
directory. Keep this folder private. Only record people who agree to participate.

Install the ONNX export tools as shown below. Run these commands from the
repository root. Training can take several minutes on CPU.

```powershell
$env:PYTHONPATH = "build\wake-tools"
.\.venv\Scripts\python.exe personalize_wake.py
.\.venv\Scripts\python.exe personalize_wake.py --evaluate-only
```

The first 12 prompts are for training, the final six for testing. A room clip
with detected speech is excluded from noise mixing. The script combines local
clips with synthetic examples, verifies the ONNX export and writes
`wake-training/hey_somi_personal.onnx`. Retraining replaces this file.
Use `check_wake.py` for additional comparisons. To try the candidate for one
PowerShell session with the default Windows config directory, run

```powershell
$env:SOMI_WAKE_WORD = "$HOME\.config\somi\wake-training\hey_somi_personal.onnx"
.\Run-Somi.cmd
Remove-Item Env:SOMI_WAKE_WORD
```

Normal operation needs only the model. You can delete the local training
and test clips after evaluation. Repeating the evaluation requires the test
clips. The six examples alone cannot establish real-world accuracy.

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

For Linux, see `setup.sh` and install PortAudio and curl, then check your local server settings before running `uv run somi`. See [DESIGN.md](DESIGN.md) for architecture and [server/README.md](server/README.md) for the optional remote speech server.
