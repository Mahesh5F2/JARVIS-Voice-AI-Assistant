"""Local system actions triggered by voice or text commands."""

from __future__ import annotations

import os
import re
import subprocess
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable

# Notes directory next to backend package
_NOTES_DIR = Path(__file__).resolve().parent / "notes"


def _ensure_notes_dir() -> Path:
    _NOTES_DIR.mkdir(parents=True, exist_ok=True)
    return _NOTES_DIR


def open_chrome() -> tuple[str, Callable | None]:
    """Open Google Chrome on Windows (or default browser fallback)."""
    def _run() -> None:
        chrome_paths = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ]
        for path in chrome_paths:
            if os.path.isfile(path):
                try:
                    subprocess.Popen([path], shell=False)
                    return
                except OSError:
                    continue
        try:
            webbrowser.open("https://www.google.com")
        except Exception:
            pass

    return "Opening Google Chrome.", _run


def search_for(query: str) -> tuple[str, Callable | None]:
    """Open default browser with a Google search for the given query."""
    q = query.strip()
    if not q:
        return "What should I search for?", None

    def _run() -> None:
        url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    return f"Searching for: {q}", _run


def what_time() -> tuple[str, Callable | None]:
    now = datetime.now().strftime("%I:%M %p")
    return f"The current time is {now}.", None


def create_note(content: str) -> tuple[str, Callable | None]:
    text = content.strip()
    if not text:
        return "Note is empty. Say what to write in the note.", None

    def _run() -> None:
        folder = _ensure_notes_dir()
        name = datetime.now().strftime("note_%Y%m%d_%H%M%S.txt")
        path = folder / name
        try:
            path.write_text(text, encoding="utf-8")
        except OSError:
            pass

    return "Saving note now.", _run


def set_volume(level: str) -> tuple[str, Callable | None]:
    def _run() -> None:
        cmd = None
        if level == "up":
            cmd = ['powershell', '-Command', '$ws = new-object -com wscript.shell; for($i=0;$i -lt 5;$i++){$ws.SendKeys([char]175)}']
        elif level == "down":
            cmd = ['powershell', '-Command', '$ws = new-object -com wscript.shell; for($i=0;$i -lt 5;$i++){$ws.SendKeys([char]174)}']
        elif level == "mute":
            cmd = ['powershell', '-Command', '(new-object -com wscript.shell).SendKeys([char]173)']
        
        if cmd:
            subprocess.Popen(cmd, creationflags=0x08000000)

    if level == "mute":
        return "Muting system volume.", _run
    return f"Adjusting volume {level} by 10 percent.", _run


def open_linkedin() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://www.linkedin.com")
    return "Opening LinkedIn. Let's build that network, sir.", _run

def find_jobs() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://www.linkedin.com/jobs")
    return "Fetching the latest job listings for you.", _run

def open_github() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://github.com")
    return "Opening GitHub workspace.", _run

def open_calendar() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://calendar.google.com")
    return "Opening your calendar.", _run

def check_weather() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://www.google.com/search?q=local+weather")
    return "Pulling up the local weather forecast.", _run

def read_news() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://news.google.com")
    return "Gathering today's top news stories.", _run

def check_email() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://mail.google.com")
    return "Accessing your secure inbox.", _run

def play_music() -> tuple[str, Callable | None]:
    def _run() -> None: webbrowser.open("https://music.youtube.com")
    return "Initializing audio playback. Enjoy the music.", _run


def read_screen() -> tuple[str, Callable | None]:
    def _run() -> None:
        try:
            from PIL import ImageGrab
            import base64
            from io import BytesIO
            import requests
            import os
            from backend.voice import speak

            # Take screenshot
            img = ImageGrab.grab()
            
            # Resize image to save bandwidth/speed if necessary, but Nemotron handles it. 
            # We'll just convert to base64
            buf = BytesIO()
            img.save(buf, format='PNG')
            b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

            key = os.getenv('OPENROUTER_API_KEY', '').strip()
            if not key:
                speak("I am missing the Open Router API key, sir.")
                return

            payload = {
                "model": "nvidia/nemotron-nano-12b-v2-vl:free",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Describe what is on this screen briefly. Keep your response concise so it can be spoken out loud."},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                        ]
                    }
                ]
            }

            headers = {
                "Authorization": f"Bearer {key}",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "JARVIS AI Assistant"
            }

            res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                data = res.json()
                text = data['choices'][0]['message']['content']
                speak(text)
            else:
                speak("I encountered an error while analyzing the screen.")

        except Exception as e:
            from backend.voice import speak
            speak("I apologize, but I am unable to read the screen right now.")

    return "Scanning your screen, sir.", _run


def generate_call_audio() -> tuple[str, Callable | None]:
    def _run() -> None:
        try:
            import asyncio
            import edge_tts
            from pathlib import Path
            
            text = "Hello, I am Jarvis, personal assistant of Mahesh. Mahi is busy right now. Please wait for some time and he will call you back later."
            voice = "en-IN-NeerjaExpressiveNeural"
            
            static_dir = Path(__file__).resolve().parent.parent / "frontend" / "static"
            static_dir.mkdir(parents=True, exist_ok=True)
            out_path = static_dir / "jarvis_busy.mp3"
            
            async def save_audio():
                communicate = edge_tts.Communicate(text, voice)
                await communicate.save(str(out_path))
                
            asyncio.run(save_audio())
        except Exception as e:
            print(f"Error generating call audio: {e}")
            
    return (
        "Generating call assistant audio. Once complete, you can download jarvis_busy.mp3 "
        "directly from your phone's browser at http://localhost:8000/static/jarvis_busy.mp3",
        _run
    )


def _handle_single(user_text: str) -> tuple[str, Callable | None] | None:
    t = user_text.strip().lower()
    # 1. Unified YouTube Search queries (prevent splitting by "and" if it's a search request)
    if "youtube" in t and ("search" in t or "play" in t):
        for pattern in (
            r"open youtube and search for\s+(.+)",
            r"search youtube for\s+(.+)",
            r"youtube search for\s+(.+)",
            r"search for\s+(.+)\s+on youtube",
            r"play\s+(.+)\s+on youtube",
        ):
            match = re.search(pattern, t)
            if match:
                query = match.group(1).strip()
                def _run_yt_search() -> None:
                    webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query))
                return f"Searching YouTube for {query}.", _run_yt_search

    if "switch to teacher" in t or "act like a teacher" in t:
        def _run_teacher() -> None:
            from backend.ai_engine import set_persona
            set_persona("teacher")
        return "Switching to Teacher protocol. I am ready to evaluate your career and life goals.", _run_teacher

    if "who created you" in t or "who is your creator" in t or "who made you" in t:
        return "Mahi created me.", None

    if "switch to friend" in t or "act like a friend" in t:
        def _run_friend() -> None:
            from backend.ai_engine import set_persona
            set_persona("friend")
        return "Switching to Friend mode. I will casually assist you.", _run_friend

    if t in ("open chrome", "launch chrome", "start chrome", "open browser"):
        return open_chrome()

    if t in ("open code", "open vscode", "open visual studio code"):
        def _run_code() -> None: subprocess.Popen(["code"], shell=True)
        return "Opening Visual Studio Code workspace.", _run_code

    if t in ("delete old files", "clear old notes"):
        def _run_delete() -> None:
            import time
            folder = _ensure_notes_dir()
            now = time.time()
            for f in folder.glob("*.txt"):
                if f.stat().st_mtime < now - 7 * 86400:
                    try: f.unlink()
                    except: pass
        return "Purging workspace notes older than 7 days.", _run_delete

    if t.startswith("find my ") and t.endswith(" notes"):
         topic = t[8:-6].strip()
         return f"Scanning file system for {topic} notes.", None

    if t.startswith("play ") and t not in ("play music",):
        song = user_text[5:].strip()
        if song.lower().endswith(" on youtube"):
            song = song[:-11].strip()
        def _run_yt_search() -> None:
            webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(song))
        return f"Playing {song} on YouTube.", _run_yt_search

    if "what time" in t or "tell me the time" in t:
        return what_time()

    prefixes = ("search for ", "google ", "look up ")
    for p in prefixes:
        if t.startswith(p):
            q = user_text.strip()[len(p) :].strip()
            return search_for(q)

    if "open youtube" in t:
        def _run_yt() -> None:
            webbrowser.open("https://www.youtube.com")
        return "Opening YouTube.", _run_yt

    if t in ("open linkedin", "check linkedin"): return open_linkedin()
    if t in ("find jobs", "job search", "search for jobs", "open jobs"): return find_jobs()
    if t in ("open github", "show my code", "check github"): return open_github()
    if t in ("open calendar", "check schedule", "my calendar"): return open_calendar()
    if t in ("check weather", "what is the weather", "weather forecast"): return check_weather()
    if t in ("read news", "what is the news", "check news", "open news"): return read_news()
    if t in ("check email", "open mail", "open email", "open gmail"): return check_email()
    if t in ("play music", "open music", "start music"): return play_music()
    if "read screen" in t or "what is on my screen" in t or "read my screen" in t: return read_screen()

    if t.startswith("create note") or t.startswith("make a note"):
        rest = user_text.strip()
        for prefix in ("create note", "make a note"):
            if rest.lower().startswith(prefix):
                body = rest[len(prefix) :].strip()
                if body.lower().startswith(":"):
                    body = body[1:].strip()
                return create_note(body)
        return create_note("")

    if "volume up" in t or "increase volume" in t:
        return set_volume("up")
    if "volume down" in t or "decrease volume" in t:
        return set_volume("down")
    if "mute" in t:
        return set_volume("mute")

    # System Remote Control Commands
    if t in ("lock laptop", "lock computer", "lock screen"):
        def _run_lock() -> None:
            import ctypes
            ctypes.windll.user32.LockWorkStation()
        return "Locking system workstation, Sir.", _run_lock

    if t in ("sleep mode", "suspend laptop", "sleep computer"):
        def _run_sleep() -> None:
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], shell=True)
        return "Suspending system power grid, entering sleep mode.", _run_sleep

    if t in ("shutdown laptop", "shutdown computer"):
        def _run_shutdown() -> None:
            subprocess.Popen(["shutdown", "/s", "/t", "60"], shell=True)
        return "Initiating system shutdown sequence, Boss. You have 60 seconds to abort.", _run_shutdown

    if t in ("abort shutdown", "cancel shutdown", "stop shutdown"):
        def _run_abort() -> None:
            subprocess.Popen(["shutdown", "/a"], shell=True)
        return "Shutdown sequence aborted, Sir. System is secure.", _run_abort

    # Media Commands
    if t in ("play music", "pause music", "play video", "pause video", "toggle music", "toggle video", "play pause"):
        def _run_play_pause() -> None:
            import ctypes
            ctypes.windll.user32.keybd_event(0xB3, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xB3, 0, 2, 0)
        if t in ("play music", "start music"):
            return play_music()
        return "Toggling media playback.", _run_play_pause

    if t in ("next song", "next track", "skip song"):
        def _run_next() -> None:
            import ctypes
            ctypes.windll.user32.keybd_event(0xB5, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xB5, 0, 2, 0)
        return "Skipping to next track.", _run_next

    if t in ("previous song", "previous track", "back track"):
        def _run_prev() -> None:
            import ctypes
            ctypes.windll.user32.keybd_event(0xB6, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xB6, 0, 2, 0)
        return "Skipping back to previous track.", _run_prev

    # Call Assistant Audio Generation
    if t in ("generate call assistant audio", "create call assistant voice", "generate call voice", "make call assistant audio"):
        return generate_call_audio()

    return None

def try_handle(user_text: str) -> tuple[str, Callable | None] | None:
    # First check if the entire query matches a unified complex command
    res = _handle_single(user_text)
    if res is not None:
        return res

    parts = re.split(r'\b(?:and|then)\b', user_text.lower())
    replies = []
    cbs = []
    for p in parts:
        res = _handle_single(p)
        if res:
             replies.append(res[0])
             if res[1]:
                 cbs.append(res[1])
             
    if not replies:
         return None
         
    def _run_all():
        import time
        for i, cb in enumerate(cbs):
            if i > 0:
                time.sleep(1.5)  # Delay to ensure sequential execution of multiple actions
            cb()
            
    return " ".join(replies), _run_all
