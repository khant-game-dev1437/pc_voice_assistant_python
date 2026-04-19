# Voice Command Assistant

Always-on voice-controlled PC assistant for Windows. Listens via microphone, parses speech with Google's free API, executes commands via keyword matching (no LLM, no API key).

- **Language**: Python 3.14
- **Platform**: Windows (runs natively — NOT in WSL)
- **Location**: `C:\voice-commands`

## Quick Start

```
install.bat    # install deps (once)
run.bat        # start the assistant
```

## How It Works

Two ways to trigger a command:

1. **Wake word path** — say `"oi"` (or any short unrecognized sound). Assistant prints `[wake] Heard you!` and listens for your follow-up command.
2. **Direct path** — say the full command. If it contains a known command keyword, it executes immediately without needing "oi" first.

**Stop/pause words** and **sensitive commands** always fire without a wake word (see below).

The voice only talks back on:
- **Play commands** → "On it, Daddy."
- **Exit** → "See you later, Daddy."

Everything else executes silently (prints to console).

## Features at a Glance

- **YouTube playback** — play, pause/resume, skip, previous, seek forward/back, stop music
- **Instant pause** — `stop` / `shut up` / `quiet` / `pause` fires without wake word
- **Volume** — `volume 0–10` scale + mute/unmute
- **Web** — Google search, YouTube search, `go to [url]` in Brave
- **Sensitive system ops** — shutdown, restart, lock, sleep (require `"narcoleptic"` keyword)
- **Safety net** — `cancel shutdown` works without the keyword
- **Adaptive mic sensitivity** — threshold auto-adjusts based on whether you're at the keyboard
- **Wake word** — `"oi"` or any short unrecognized sound
- **Silent by default** — TTS only speaks on `play` and exit ("On it, Daddy." / "See you later, Daddy.")

Full command list below.

## Commands

### Playback (YouTube)

| Say | What it does |
|---|---|
| `play [song/query]` | Scrapes YouTube for first video, plays in existing Brave tab |
| `skip` / `next` | Shift+N on YouTube (next video) |
| `previous` / `go back` / `last song` | Shift+P on YouTube |
| `pause` / `resume` | K on YouTube (toggle play/pause) |
| `stop music` / `stop song` / `stop playing` | Media stop key |
| `forward [N] seconds` / `skip ahead [N]` / `jump ahead [N]` | Press L (10s fwd) N/10 times |
| `rewind [N] seconds` / `back [N] seconds` | Press J (10s back) N/10 times |

### Pause (no wake word needed)

These fire instantly without `"oi"`:

`stop` · `pause` · `shut up` · `be quiet` · `quiet` · `silence` · `enough` · `stop it` · `stop music` · `stop playing` · `stop the music`

All of these pause YouTube.

### Volume

| Say | What it does |
|---|---|
| `volume [0-10]` | Set system volume (0 = min, 10 = max). `volume 5` → 50% |
| `volume [11-100]` | Legacy 0-100 scale still works (`volume 50` → 50%) |
| `mute` | Mute system audio |
| `unmute` | Unmute system audio |

Number words also work: `volume five`, `volume ten`.

### Search & Web

| Say | What it does |
|---|---|
| `google [query]` / `search for [query]` / `search [query]` | Google search in Brave |
| `search youtube [query]` / `youtube search [query]` | YouTube results page in Brave |
| `go to [url]` | Open URL in Brave |

### Sensitive System Commands (require `"narcoleptic"` keyword)

Safety prefix prevents accidental triggering from stray speech. These fire **without** `"oi"`:

| Say | What it does |
|---|---|
| `narcoleptic shutdown` / `narcoleptic shut down` | 30-second delayed shutdown |
| `narcoleptic restart` / `narcoleptic reboot` | 30-second delayed restart |
| `narcoleptic lock` | Lock the workstation |
| `narcoleptic sleep` | Sleep the PC |
| `cancel shutdown` / `cancel restart` | Abort pending shutdown (**no keyword needed** — safety net) |

### Exit the Assistant

Say any of: `exit` · `quit` · `goodbye` · `bye` · `stop listening` · `turn off`

Assistant says "See you later, Daddy." and quits.

## Adaptive Presence Detection

Mic sensitivity auto-adjusts based on whether you're at the keyboard:

| State | Threshold | Behavior |
|---|---|---|
| **Active** (kb/mouse input recently) | `10` | Sensitive — close-range normal voice |
| **Away** (idle ≥ 2 min) | `150` | Less sensitive — filters YouTube/TV blasting so only your shout passes through |

Detected via Win32 `GetLastInputInfo` (keyboard/mouse). Prints `[presence] user present/away` when state flips.

Tune at top of `assistant.py`:
- `IDLE_AWAY_SECONDS` (default 120)
- `THRESHOLD_PRESENT` (default 10)
- `THRESHOLD_AWAY` (default 150)

## Safety Rules

- **Read-only** for files/folders — voice commands can **open** but never modify, move, rename, or delete.
- **No create / delete / destructive actions** via voice.
- **No app launching** — removed to reduce attack surface. Use the mouse.
- **Shutdown/restart** always have a 30-second delay so you can cancel.
- **`"narcoleptic"` keyword** required for shutdown / restart / lock / sleep.
- **`"cancel shutdown"` works without the keyword** — safety nets must be easy to hit.
- **Adaptive energy threshold** filters speaker/video audio so only direct voice triggers commands.

## Testing Checklist (for finding plotholes)

Go through each section above — say each phrase and confirm the printed output matches the expected action. Things to watch for:

- Phrases that contain a command word inside them (e.g. "play it cool" triggering `play`)
- Numbers spelled out vs digits (`volume five` vs `volume 5`)
- Sensitive commands: verify `narcoleptic` is **required** and `cancel shutdown` still works without it
- Background audio / TV talking → should NOT trigger commands (energy threshold)
- Wake word path vs direct path: `oi shutdown` should do nothing (no narcoleptic), `narcoleptic shutdown` alone should fire
- Presence detection: walk away for 2+ minutes, confirm `[presence] user away` prints and threshold jumps to 150. Move mouse → back to `present` / 10.

## File Layout

```
C:\voice-commands\
├── assistant.py              Main loop: mic listener, wake word, keyword dispatch
├── commands.py               All command definitions and execution
├── requirements.txt          Python deps
├── install.bat               One-click installer
├── run.bat                   One-click launcher
├── add_to_startup.bat        Add to Windows Startup
├── remove_from_startup.bat   Remove from Startup
├── CLAUDE.md                 Agent guidance
└── README.md                 This file
```

## Dependencies

- `SpeechRecognition` — speech-to-text (Google free API, needs internet)
- `PyAudioWPatch` — mic access (PyAudio replacement for Python 3.14)
- `pyttsx3` — text-to-speech (Microsoft Zira female voice)
- `pycaw` + `comtypes` — Windows volume control
- `ctypes` (stdlib) — Win32 API for window focus and key simulation
