"""
Voice Command Assistant — Free, offline command parsing.
Listens for a wake word, then processes your voice command.

Usage:
    python assistant.py

Say "hey assistant" (or your configured wake word) to activate,
then speak your command.
"""

import speech_recognition as sr
# Patch speech_recognition to use PyAudioWPatch instead of PyAudio
import pyaudiowpatch as pyaudio
sr.Microphone.get_pyaudio = staticmethod(lambda: pyaudio)
import pyttsx3
import sys
import time
import ctypes
from ctypes import wintypes
from commands import parse_and_execute

# ── Configuration ────────────────────────────────────────────────────
WAKE_WORD = "oi"                  # Say this to activate listening
LISTEN_TIMEOUT = 5                # Seconds to wait for a command after wake word
AMBIENT_DURATION = 1              # Seconds to calibrate for ambient noise

# ── Adaptive threshold (based on user presence) ──────────────────────
IDLE_AWAY_SECONDS = 120           # No input for this long → "user is away"
THRESHOLD_PRESENT = 10            # Sensitive — close-range normal voice
THRESHOLD_AWAY = 150              # Less sensitive — filters YT/TV, you'll shout


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def get_idle_seconds() -> float:
    """Seconds since last keyboard/mouse input on Windows."""
    info = _LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0
    return 0.0


class VoiceAssistant:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.mic = sr.Microphone()
        self.engine = pyttsx3.init()
        self.running = True

        # Speak a bit faster
        self.engine.setProperty("rate", 175)

        # Use female voice
        voices = self.engine.getProperty("voices")
        for voice in voices:
            if "zira" in voice.name.lower() or "female" in voice.name.lower():
                self.engine.setProperty("voice", voice.id)
                print(f"[*] Voice: {voice.name}")
                break
        else:
            # If no female voice found by name, try the second voice (usually female on Windows)
            if len(voices) > 1:
                self.engine.setProperty("voice", voices[1].id)
                print(f"[*] Voice: {voices[1].name}")

        # Show available microphones
        print("[*] Available microphones:")
        for i, name in enumerate(sr.Microphone.list_microphone_names()):
            print(f"    [{i}] {name}")

        # Allow override: `python assistant.py 5` picks mic index 5
        mic_index = None
        if len(sys.argv) > 1 and sys.argv[1].isdigit():
            mic_index = int(sys.argv[1])
            print(f"[*] Mic index overridden via CLI: [{mic_index}]")

        # Prefer the Windows default input device (follows headset plug-in/out)
        if mic_index is None:
            try:
                pa = pyaudio.PyAudio()
                default_info = pa.get_default_input_device_info()
                mic_index = default_info["index"]
                pa.terminate()
                print(f"[*] Using Windows default input device")
            except Exception as e:
                print(f"[!] Could not get default input device: {e}")

        # Fallback: scan names for a real microphone
        if mic_index is None:
            for i, name in enumerate(sr.Microphone.list_microphone_names()):
                lname = name.lower()
                if "loopback" in lname:
                    continue
                if any(k in lname for k in ("microphone", "headset", "headphone", "mic")):
                    mic_index = i
                    break

        if mic_index is not None:
            names = sr.Microphone.list_microphone_names()
            label = names[mic_index] if mic_index < len(names) else "?"
            print(f"[*] Using mic [{mic_index}]: {label}")
            self.mic = sr.Microphone(device_index=mic_index)
        else:
            print(f"[*] Using default mic (index 0)")
        print()

        # Calibrate for background noise once at startup
        print("[*] Calibrating microphone for ambient noise...")
        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=AMBIENT_DURATION)

        # Raise energy threshold so speaker/video audio doesn't trigger listening
        # Only close-range direct speech (your voice near the mic) will be picked up
        # If music still triggers false commands → increase this number (try 800, 1000, 1500)
        # If it can't hear you → decrease this number (try 150, 100)
        self.recognizer.energy_threshold = max(self.recognizer.energy_threshold, 10)
        self.recognizer.dynamic_energy_threshold = False  # Don't auto-adjust down
        print(f"[*] Energy threshold: {self.recognizer.energy_threshold} (adjust in assistant.py if needed)")
        print("[*] Calibration done.\n")

    def speak(self, text: str):
        """Text-to-speech output."""
        print(f"  >> {text}")
        self.engine.say(text)
        self.engine.runAndWait()

    def listen_with_wake(self, timeout=None, phrase_time_limit=None):
        """
        Listen and return (text, was_unknown).
        text = recognized string or None
        was_unknown = True if mic heard sound but Google couldn't parse it
        """
        with self.mic as source:
            try:
                print("  ... (listening)", end="\r")
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )
                print("  ... (recognizing)", end="\r")
                text = self.recognizer.recognize_google(audio)
                print(f"  [mic] heard: \"{text}\"        ")
                return text.lower(), False
            except sr.WaitTimeoutError:
                return None, False
            except sr.UnknownValueError:
                return None, True  # Heard something — could be "oi!"
            except sr.RequestError as e:
                print(f"[!] Speech recognition service error: {e}")
                return None, False

    def main_loop(self):
        """
        Always listening. Two triggers:
        1. Any short unrecognized sound (like "oi!") → listen for command
        2. Recognized speech with command keyword → execute immediately
        """
        COMMAND_KEYWORDS = [
            "play", "volume", "mute", "unmute",
            "skip", "next", "previous", "go back", "last song", "pause", "resume",
            "rewind", "forward", "fast forward", "jump ahead", "skip ahead",
            "seconds", "second",
            "stop music", "stop song", "stop playing",
            "google", "search", "go to", "stop", "exit",
            "quit", "goodbye", "bye",
            "narcoleptic", "cancel shutdown", "cancel restart",
        ]

        last_threshold = None

        while self.running:
            # Adapt threshold based on user presence (keyboard/mouse activity)
            idle = get_idle_seconds()
            target = THRESHOLD_AWAY if idle >= IDLE_AWAY_SECONDS else THRESHOLD_PRESENT
            if target != last_threshold:
                self.recognizer.energy_threshold = target
                state = "away" if target == THRESHOLD_AWAY else "present"
                print(f"  [presence] user {state} (idle {int(idle)}s) → threshold {target}")
                last_threshold = target

            text, was_unknown = self.listen_with_wake(timeout=None, phrase_time_limit=8)

            if text:
                # Strip wake word prefix if present
                command = text.strip()
                for wake in ("oi ", "oy ", "hoy ", "hey ", "oh i ", "oh "):
                    if command.startswith(wake):
                        command = command[len(wake):].strip()
                        break

                # Execute if it contains a command keyword
                if any(kw in command for kw in COMMAND_KEYWORDS):
                    print(f'  [cmd] "{command}"')
                    self.execute_command(command)
                continue

            if was_unknown:
                # Short sound detected (likely "oi!") — listen for command
                print("  [wake] Heard you! Listening for command...")
                cmd_text, _ = self.listen_with_wake(timeout=LISTEN_TIMEOUT, phrase_time_limit=8)
                if cmd_text:
                    command = cmd_text.strip()
                    for wake in ("oi ", "oy ", "hoy ", "hey ", "oh i ", "oh "):
                        if command.startswith(wake):
                            command = command[len(wake):].strip()
                            break
                    print(f'  [cmd] "{command}"')
                    self.execute_command(command)
                else:
                    print("  [wake] Didn't catch a command.")

    def execute_command(self, text: str) -> bool:
        """Execute a parsed command. Returns False if assistant should stop."""
        # Stop/pause commands — pause music, don't quit
        STOP_WORDS = ["stop", "pause", "shut up", "be quiet", "quiet",
                       "silence", "enough", "stop it", "stop music",
                       "stop playing", "stop the music"]
        if any(text == sw or text.startswith(sw) for sw in STOP_WORDS):
            from commands import media_pause
            media_pause()
            print("  [done] Paused music")
            return True

        # Exit commands — only these quit the program
        if text in ("exit", "quit", "goodbye", "bye", "stop listening", "turn off"):
            self.speak("See you later, Daddy.")
            self.running = False
            return False

        # Parse and execute
        result = parse_and_execute(text)
        if result:
            # Only speak for play/music commands — stay silent for everything else
            if "play" in text:
                self.speak(f"On it, Daddy.")
            else:
                print(f"  [done] {result}")
        else:
            print(f"  [?] Didn't understand: {text}")
        return True

    def run(self):
        """Main loop."""
        print("=" * 55)
        print("  VOICE COMMAND ASSISTANT")
        print("=" * 55)
        print(f'  Wake word : "oi"')
        print(f'  Say "oi stop" to quit')
        print()
        print("  Say 'oi' then a command, or say it all at once:")
        print("    - 'volume 5' / 'mute' / 'unmute'")
        print("    - 'oi play circles by post malone'")
        print("    - 'oi google something'")
        print("    - 'oi go to reddit.com'")
        print("    - 'narcoleptic shutdown' / 'narcoleptic restart' (no 'oi' needed)")
        print("    - 'narcoleptic lock' / 'narcoleptic sleep'")
        print("    - 'cancel shutdown' to abort")
        print("    - 'oi stop' to quit")
        print("=" * 55)
        print()

        print("  [*] Voice assistant is ready. Listening...")

        while self.running:
            try:
                self.main_loop()
            except KeyboardInterrupt:
                print("\n[*] Interrupted by user.")
                self.running = False

        print("\n[*] Assistant stopped.")


if __name__ == "__main__":
    assistant = VoiceAssistant()
    assistant.run()
