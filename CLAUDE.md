# Voice Command Assistant

## Project
- **Language**: Python 3.14
- **Platform**: Windows (runs natively, NOT in WSL)
- **Location**: `C:\voice-commands`
- **Purpose**: Always-on voice-controlled PC assistant

## How It Works
1. Always listening via microphone (auto-detects real mic, skips virtual/loopback devices)
2. **Wake word**: "oi" (short sound — Google Speech can't parse it, so any unrecognized short sound triggers command mode)
3. **Two activation modes**:
   - Say "oi" → assistant listens for follow-up command
   - Say a full command with a keyword (e.g. "play circles by post malone") → executes immediately
4. **Stop/pause words** ("stop", "pause", "shut up", "quiet", etc.) work instantly without wake word — pauses YouTube
5. **Exit words** ("exit", "quit", "goodbye", "bye", "turn off") shut down the assistant program

## Key Design Decisions
- **No AI/API needed** — all command parsing is keyword-based (free, offline logic)
- **Speech recognition**: Google's free API via `SpeechRecognition` library (needs internet)
- **PyAudioWPatch** used instead of PyAudio (PyAudio has no wheel for Python 3.14)
- **Browser**: Brave (not Chrome) — all URLs open in Brave
- **YouTube plays in existing tab** — uses Ctrl+L → paste URL → Enter to navigate same tab instead of opening new tabs
- **YouTube video lookup**: Scrapes YouTube search page with urllib to find first videoId, opens direct watch URL
- **Media controls** (skip, pause, previous): Focuses the YouTube/Brave window via Win32 API, sends YouTube keyboard shortcuts (Shift+N, K, Shift+P), then returns focus to previous window
- **TTS voice**: Female (Microsoft Zira on Windows)
- **Voice only speaks** for play commands ("On it, Daddy.") and exit ("See you later, Daddy.") — all other commands execute silently
- **Adaptive energy threshold** based on user presence: detects keyboard/mouse idle via Win32 `GetLastInputInfo`. Idle ≥ 2 min → threshold = 150 (filters YouTube/TV loudness). Active → threshold = 10 (close-range voice). Tunable at top of `assistant.py`.
- User is called **"Daddy"**

## File Structure
```
C:\voice-commands\
├── assistant.py           — Main program: mic listener, wake word detection, command loop
├── commands.py            — All command definitions, parsing, and execution logic
├── requirements.txt       — Python dependencies
├── install.bat            — One-click dependency installer
├── run.bat                — One-click launcher
├── add_to_startup.bat     — Adds VBS script to Windows Startup folder
└── remove_from_startup.bat — Removes from startup
```

## assistant.py Architecture
- `VoiceAssistant` class with:
  - `listen_with_wake()` — returns (text, was_unknown) tuple; was_unknown=True means mic heard sound but Google couldn't parse it (likely "oi")
  - `main_loop()` — always-on loop: recognized speech with command keyword → execute; unrecognized sound → enter command mode
  - `execute_command()` — routes to `parse_and_execute()` in commands.py
- Auto-detects real microphone (looks for "microphone" in name, excludes "loopback")
- Female voice via pyttsx3 (Microsoft Zira)

## commands.py Architecture
- `parse_and_execute(text)` — keyword matching in priority order: volume → media controls → play → YouTube search → Google → websites → narcoleptic system commands
- `focus_youtube()` — Win32 EnumWindows to find window with "youtube" in title (or fallback to "brave"/"chrome")
- `navigate_youtube_tab(url)` — focuses YouTube tab, Ctrl+L, pastes URL via clipboard, Enter, returns focus
- `play_youtube(query)` — scrapes YouTube for first videoId, navigates existing tab (or opens new if no YouTube tab)
- Media functions save/restore foreground window so user's current window isn't disrupted
- `open_in_brave(url)` — all URL opens go through Brave, with webbrowser.open fallback

## Supported Commands
| Trigger | Action |
|---------|--------|
| "play [song name]" | Find on YouTube, play in existing tab |
| "skip" / "next" | YouTube Shift+N (next video) |
| "previous" / "go back" / "last song" | YouTube Shift+P (previous video) |
| "stop" / "pause" / "shut up" / "quiet" | Pause YouTube (no wake word needed) |
| "resume" | Resume YouTube playback |
| "volume [0-10]" | Set system volume (0=min, 10=max); 11-100 still works as legacy 0-100 scale |
| "mute" / "unmute" | Mute/unmute system audio |
| "google [query]" / "search [query]" | Google search in Brave |
| "go to [url]" | Open website in Brave |
| "narcoleptic shutdown" / "narcoleptic restart" | 30-second delayed shutdown/restart |
| "narcoleptic lock" / "narcoleptic sleep" | Lock or sleep PC |
| "cancel shutdown" / "cancel restart" | Abort pending shutdown (no keyword needed) |
| "exit" / "quit" / "goodbye" | Stop the assistant program |

## Dependencies
- `SpeechRecognition` — speech-to-text (Google free API)
- `PyAudioWPatch` — microphone access (fork of PyAudio for newer Python)
- `pyttsx3` — text-to-speech
- `pycaw` + `comtypes` — Windows volume control
- `ctypes` (stdlib) — Win32 API for window management and key simulation

## SAFETY RULES — MUST FOLLOW
- **NO CREATE**: Never create files or folders via voice commands. Risk of accidental data.
- **NO DELETE**: Never delete files, folders, or any user data via voice commands. Protect personal data.
- **NO DESTRUCTIVE ACTIONS**: No formatting, wiping, emptying recycle bin, or anything irreversible.
- **READ-ONLY for files**: Voice commands may OPEN files/folders but never modify, move, rename, or remove them.
- **Shutdown/restart always have 30-second delay** so user can cancel.
- **"narcoleptic" safety keyword required** for shutdown, restart, lock, sleep — prevents accidental triggering from stray speech like "shut down the browser".
- **"cancel shutdown" works WITHOUT the keyword** — safety net must be as easy to trigger as possible.
- **Energy threshold** filters out speaker/video audio — only direct voice triggers commands.

## Explicitly Rejected Features
These were discussed and declined — do NOT re-suggest unless user revisits:
- **App launching/closing** (`open/close [app]`) — removed to reduce attack surface; user launches apps with mouse.
- **Screen recording** — user prefers Windows Game Bar / NVIDIA ShadowPlay manually.
- **Custom mobile→PC YouTube control server** — rejected due to security concerns (auth, LAN exposure, scope creep); use YouTube's built-in Cast feature instead.
- **Auto-apply job bot** — rejected due to ToS/ban risk and low conversion rate.

## Potential Future Commands (open for discussion)

### Window Management
- "minimize" / "maximize" / "snap left" / "snap right" / "show desktop"
- "switch window" / "alt tab"

### Clipboard & Navigation
- "copy" / "paste" / "cut" / "undo" / "redo" / "select all"
- "next tab" / "previous tab" / "refresh" / "new tab" / "close tab"
- "scroll up" / "scroll down" / "zoom in" / "zoom out" / "full screen"

### System Info & Utilities
- "what time is it" / "what's the date" — speak current time/date
- "battery" — speak battery percentage
- "night mode on/off" / "do not disturb on/off"

### Timer & Reminders
- "timer [X] minutes" — countdown with alert
- "remind me in [X] minutes to [thing]"

## Conventions
- Add new command keywords to `COMMAND_KEYWORDS` list in assistant.py main_loop()
- All window focusing saves/restores previous foreground window
- Browser is Brave — change `BRAVE_PATH` and `open_in_brave()` to switch
- Stop/pause words are duplicated in main_loop() and execute_command() (for both wake-word and no-wake-word paths)
- Adaptive threshold constants (`IDLE_AWAY_SECONDS`, `THRESHOLD_PRESENT`, `THRESHOLD_AWAY`) are at top of assistant.py
- **Always check SAFETY RULES before adding any new command**
