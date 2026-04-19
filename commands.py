"""
Command definitions and parsing for voice assistant.
Add new commands here — each command has trigger phrases and an action.
"""

import subprocess
import webbrowser
import os
import re
import urllib.request
import urllib.parse
import json
import ctypes

# ── Default browser ──────────────────────────────────────────────────
BRAVE_PATH = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"


def open_in_brave(url: str):
    """Open a URL in Brave browser."""
    try:
        subprocess.Popen([BRAVE_PATH, url])
    except Exception:
        # Fallback to default browser
        webbrowser.open(url)


# ── Media key simulation (works globally on Windows) ─────────────────
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3


def press_media_key(vk_code):
    """Simulate a global media key press."""
    ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY, 0)
    ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)


def focus_youtube():
    """Find the Chrome window with YouTube and bring it to the foreground."""
    import time
    EnumWindows = ctypes.windll.user32.EnumWindows
    GetWindowTextW = ctypes.windll.user32.GetWindowTextW
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    ShowWindow = ctypes.windll.user32.ShowWindow
    IsWindowVisible = ctypes.windll.user32.IsWindowVisible
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))

    youtube_hwnd = None
    chrome_hwnd = None

    def enum_callback(hwnd, lParam):
        nonlocal youtube_hwnd, chrome_hwnd
        if IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(512)
            GetWindowTextW(hwnd, title, 512)
            t = title.value.lower()
            # Prefer window with YouTube in title
            if "youtube" in t:
                youtube_hwnd = hwnd
                return False
            # Fallback to any Brave/Chrome window
            if ("brave" in t or "chrome" in t) and chrome_hwnd is None:
                chrome_hwnd = hwnd
        return True

    EnumWindows(WNDENUMPROC(enum_callback), 0)

    target = youtube_hwnd or chrome_hwnd
    if target:
        SetForegroundWindow(target)
        time.sleep(0.2)
        # Send the key, then give focus back to previous window
        return True
    return False


def send_key(vk_code, shift=False):
    """Send a keypress to the focused window."""
    if shift:
        ctypes.windll.user32.keybd_event(0x10, 0, 0, 0)  # Shift down
    ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)
    if shift:
        ctypes.windll.user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)  # Shift up


def media_next():
    """Skip to next video on YouTube — focus YouTube, send Shift+N, then return focus."""
    import time
    # Remember current foreground window
    GetForegroundWindow = ctypes.windll.user32.GetForegroundWindow
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    prev_hwnd = GetForegroundWindow()

    if focus_youtube():
        time.sleep(0.2)
        send_key(0x4E, shift=True)  # Shift+N
        time.sleep(0.3)
        # Return focus to where user was
        if prev_hwnd:
            SetForegroundWindow(prev_hwnd)
        return "Skipping to next"
    return "Couldn't find YouTube window"


def media_prev():
    """Previous video on YouTube — focus YouTube, send Shift+P, then return focus."""
    import time
    GetForegroundWindow = ctypes.windll.user32.GetForegroundWindow
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    prev_hwnd = GetForegroundWindow()

    if focus_youtube():
        time.sleep(0.2)
        send_key(0x50, shift=True)  # Shift+P
        time.sleep(0.3)
        if prev_hwnd:
            SetForegroundWindow(prev_hwnd)
        return "Going back"
    return "Couldn't find YouTube window"


def media_pause():
    """Pause/play on YouTube — focus YouTube, send K, then return focus."""
    import time
    GetForegroundWindow = ctypes.windll.user32.GetForegroundWindow
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    prev_hwnd = GetForegroundWindow()

    if focus_youtube():
        time.sleep(0.2)
        send_key(0x4B)  # K = toggle play/pause
        time.sleep(0.3)
        if prev_hwnd:
            SetForegroundWindow(prev_hwnd)
        return "Toggled play/pause"
    return "Couldn't find YouTube window"


def media_seek(seconds: int, forward: bool = True):
    """Seek YouTube video by pressing J (back 10s) or L (forward 10s) N times.
    Rounds to nearest 10 seconds since YouTube has no finer keyboard shortcut."""
    import time
    steps = max(1, round(seconds / 10))
    GetForegroundWindow = ctypes.windll.user32.GetForegroundWindow
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    prev_hwnd = GetForegroundWindow()

    if focus_youtube():
        time.sleep(0.2)
        vk = 0x4C if forward else 0x4A  # L = forward, J = back
        for _ in range(steps):
            send_key(vk)
            time.sleep(0.08)
        time.sleep(0.2)
        if prev_hwnd:
            SetForegroundWindow(prev_hwnd)
        direction = "forward" if forward else "back"
        return f"Seeking {steps * 10} seconds {direction}"
    return "Couldn't find YouTube window"


def media_stop():
    press_media_key(VK_MEDIA_STOP)
    return "Stopped"


def _get_volume_interface():
    """Get the pycaw IAudioEndpointVolume interface.
    Newer pycaw wraps the device in an AudioDevice class — unwrap via ._dev."""
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    from ctypes import cast, POINTER

    devices = AudioUtilities.GetSpeakers()
    target = devices if hasattr(devices, "Activate") else devices._dev
    interface = target.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


def set_volume(level: int):
    """Set system volume (0-100) using pycaw."""
    try:
        volume = _get_volume_interface()
        scalar = max(0.0, min(1.0, level / 100.0))
        volume.SetMasterVolumeLevelScalar(scalar, None)
        return f"Volume set to {level}%"
    except Exception as e:
        return f"Could not set volume: {e}"


def mute_volume():
    """Mute system audio."""
    try:
        _get_volume_interface().SetMute(1, None)
        return "Audio muted"
    except Exception as e:
        return f"Could not mute: {e}"


def unmute_volume():
    """Unmute system audio."""
    try:
        _get_volume_interface().SetMute(0, None)
        return "Audio unmuted"
    except Exception as e:
        return f"Could not unmute: {e}"


def search_youtube(query: str):
    """Open YouTube search results for a query."""
    url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    open_in_brave(url)
    return f"Searching YouTube for: {query}"


def navigate_youtube_tab(url: str):
    """Navigate the existing YouTube tab to a new URL instead of opening a new tab."""
    import time
    GetForegroundWindow = ctypes.windll.user32.GetForegroundWindow
    SetForegroundWindow = ctypes.windll.user32.SetForegroundWindow
    prev_hwnd = GetForegroundWindow()

    if focus_youtube():
        time.sleep(0.2)
        # Ctrl+L to focus address bar
        ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)  # Ctrl down
        ctypes.windll.user32.keybd_event(0x4C, 0, 0, 0)  # L
        ctypes.windll.user32.keybd_event(0x4C, 0, KEYEVENTF_KEYUP, 0)
        ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.2)
        # Type the URL using clipboard (fastest way)
        import subprocess as sp
        sp.run(["clip.exe"], input=url.encode(), check=True)
        time.sleep(0.1)
        # Ctrl+V to paste
        ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)  # Ctrl down
        ctypes.windll.user32.keybd_event(0x56, 0, 0, 0)  # V
        ctypes.windll.user32.keybd_event(0x56, 0, KEYEVENTF_KEYUP, 0)
        ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.1)
        # Enter to navigate
        ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)  # Enter
        ctypes.windll.user32.keybd_event(0x0D, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.5)
        # Return focus to where user was
        if prev_hwnd:
            SetForegroundWindow(prev_hwnd)
        return True
    return False


def play_youtube(query: str):
    """Find the first YouTube video and play it directly in the existing tab."""
    try:
        encoded = urllib.parse.quote(query)
        search_url = f"https://www.youtube.com/results?search_query={encoded}"
        req = urllib.request.Request(search_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        })
        response = urllib.request.urlopen(req, timeout=5)
        html = response.read().decode("utf-8")

        # Find the first video ID in the page
        match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        if match:
            video_id = match.group(1)
            url = f"https://www.youtube.com/watch?v={video_id}"
            # Try to use existing YouTube tab
            if navigate_youtube_tab(url):
                return f"Playing: {query}"
            # No YouTube tab open — open normally
            open_in_brave(url)
            return f"Playing: {query}"
    except Exception as e:
        print(f"  [debug] YouTube lookup failed: {e}")

    # Fallback: open search results
    url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    open_in_brave(url)
    return f"Searching YouTube for: {query}"


def google_search(query: str):
    """Open a Google search."""
    url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
    open_in_brave(url)
    return f"Searching Google for: {query}"


def open_website(url: str):
    """Open a URL in the default browser."""
    if not url.startswith("http"):
        url = "https://" + url
    open_in_brave(url)
    return f"Opening {url}"


def shutdown_pc():
    """Shutdown the PC (with 30-second delay so user can cancel)."""
    subprocess.Popen("shutdown /s /t 30", shell=True)
    return "Shutting down in 30 seconds. Say 'cancel shutdown' to abort."


def cancel_shutdown():
    """Cancel a pending shutdown."""
    subprocess.run("shutdown /a", shell=True, capture_output=True)
    return "Shutdown cancelled"


def restart_pc():
    """Restart the PC (with 30-second delay)."""
    subprocess.Popen("shutdown /r /t 30", shell=True)
    return "Restarting in 30 seconds. Say 'cancel shutdown' to abort."


def lock_pc():
    """Lock the workstation."""
    subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True)
    return "PC locked"


def sleep_pc():
    """Put PC to sleep."""
    subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
    return "Going to sleep"


# ── Extract a number from text ───────────────────────────────────────
def extract_number(text: str) -> int | None:
    """Pull the first number out of a string."""
    word_to_num = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "ten": 10, "fifteen": 15, "twenty": 20, "twenty five": 25,
        "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    }
    for word, num in word_to_num.items():
        if word in text.lower():
            return num
    match = re.search(r"\d+", text)
    if match:
        return int(match.group())
    return None


# ── Main command parser ──────────────────────────────────────────────
def parse_and_execute(text: str) -> str | None:
    """
    Parse a voice command string and execute the matching action.
    Returns a response string, or None if no command matched.
    """
    t = text.lower().strip()

    # ── Volume ───────────────────────────────────────────────────────
    if "mute" in t and "unmute" not in t:
        return mute_volume()
    if "unmute" in t:
        return unmute_volume()
    if "volume" in t:
        num = extract_number(t)
        if num is not None:
            # 0-10 scale: "volume 5" → 50%. Numbers >10 still work as 0-100.
            if num <= 10:
                num = num * 10
            return set_volume(num)
        return "Please say a number from 0 to 10, like 'volume 5'"

    # ── Media controls ──────────────────────────────────────────────
    # Seek (must come before skip/go-back so "skip 30 seconds" seeks instead of next-video)
    if "second" in t or "seconds" in t:
        num = extract_number(t)
        if num is not None:
            backward = any(w in t for w in ("back", "rewind", "behind", "previous"))
            return media_seek(num, forward=not backward)
    if any(w in t for w in ("rewind", "forward ", "jump ahead", "skip ahead", "fast forward")):
        num = extract_number(t) or 10
        backward = "rewind" in t or "back" in t
        return media_seek(num, forward=not backward)

    if "skip" in t or "next" in t:
        return media_next()
    if "previous" in t or "go back" in t or "last song" in t:
        return media_prev()
    if "pause" in t or "resume" in t:
        return media_pause()
    if "stop music" in t or "stop song" in t or "stop playing" in t:
        return media_stop()

    # ── Play (auto YouTube) ────────────────────────────────────────
    if "play" in t:
        query = t
        for remove in ["play", "on youtube", "youtube", "on"]:
            query = query.replace(remove, "")
        query = query.strip()
        if query:
            return play_youtube(query)
        return "What should I play?"

    if "search youtube" in t or "youtube search" in t:
        query = t.replace("search youtube", "").replace("youtube search", "").replace("for", "").strip()
        if query:
            return search_youtube(query)
        return "What should I search on YouTube?"

    # ── Google search ────────────────────────────────────────────────
    if "google" in t or "search for" in t or "search" in t:
        query = t
        for remove in ["google", "search for", "search"]:
            query = query.replace(remove, "")
        query = query.strip()
        if query:
            return google_search(query)
        return "What should I search for?"

    # ── Open website ─────────────────────────────────────────────────
    if "open website" in t or "go to" in t:
        url = t.replace("open website", "").replace("go to", "").strip()
        if url:
            return open_website(url)

    # ── System commands (require "narcoleptic" safety keyword) ─────
    # Cancel works WITHOUT the keyword — safety net must be easy to hit
    if "cancel shutdown" in t or "cancel shut down" in t or "cancel restart" in t:
        return cancel_shutdown()

    if "narcoleptic" in t:
        if "shutdown" in t or "shut down" in t:
            return shutdown_pc()
        if "restart" in t or "reboot" in t:
            return restart_pc()
        if "lock" in t:
            return lock_pc()
        if "sleep" in t:
            return sleep_pc()

    return None
