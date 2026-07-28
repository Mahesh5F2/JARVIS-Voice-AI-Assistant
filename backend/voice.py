"""Speech input (SpeechRecognition) and output (pyttsx3) for Windows."""

import queue
import threading
from typing import Callable, Optional

import pyttsx3
import speech_recognition as sr

_is_speaking = False
_continuous_stop_func = None

def listen(timeout: float = 5.0, phrase_time_limit: float = 12.0) -> tuple[bool, str]:
    """
    Listen once from the default microphone.
    Returns (success, text_or_error_message).
    """
    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 300
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8
    try:
        with sr.Microphone() as source:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    except sr.WaitTimeoutError:
        return False, "No speech detected in time. Try again."
    except OSError as exc:
        return False, f"Microphone error: {exc}. Check permissions and your mic."
    except Exception as exc:  # noqa: BLE001
        return False, f"Could not access microphone: {exc}"

    try:
        text = recognizer.recognize_google(audio)
        return True, text.strip()
    except sr.UnknownValueError:
        return False, "Could not understand the audio. Please speak clearly."
    except sr.RequestError as exc:
        return False, f"Speech recognition service error: {exc}"


def start_continuous_listen(callback: Callable[[str], None]) -> None:
    """Continuously listen in the background for wake words or commands."""
    global _continuous_stop_func
    if _continuous_stop_func is not None:
        return

    recognizer = sr.Recognizer()
    try:
        mic = sr.Microphone()
        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
    except Exception as e:
        print(f"Warning: Could not start continuous mic: {e}")
        return

    def _cb(rec: sr.Recognizer, audio: sr.AudioData) -> None:
        if _is_speaking:
            return
        try:
            text = rec.recognize_google(audio).strip()
            if text:
                callback(text)
        except Exception:
            pass

    _continuous_stop_func = recognizer.listen_in_background(mic, _cb)


import subprocess
import sys

_speech_process: Optional[subprocess.Popen] = None
_process_lock = threading.Lock()


def speak(text: str, emotion: str = "nominal") -> tuple[bool, str]:
    """
    Speak text using the system TTS engine (non-blocking).
    Uses a deeply isolated subprocess to completely fix Windows SAPI5 'loop already started' crashes.
    Returns (success, message).
    """
    global _speech_process, _is_speaking

    if not text.strip():
        return True, ""

    try:
        with _process_lock:
            # Stop previous speech safely by quickly terminating the isolated process
            if _speech_process and _speech_process.poll() is None:
                try:
                    _speech_process.kill()
                except Exception:
                    pass

            _is_speaking = True

            def _run() -> None:
                global _speech_process, _is_speaking
                try:
                    # Dynamically set rate shift for Edge TTS (like "+10%", "-8%")
                    rate_shift = "0%"
                    if emotion == "excited":
                        rate_shift = "+10%"
                    elif emotion == "calm":
                        rate_shift = "-8%"

                    # Run edge-tts with local SAPI5 fallback inside the isolated process
                    script = (
                        "import sys\n"
                        "import os\n"
                        "import asyncio\n"
                        "import ctypes\n"
                        "import uuid\n"
                        "from pathlib import Path\n"
                        f"text = {repr(text)}\n"
                        f"speed_arg = {repr(rate_shift)}\n"
                        f"emotion = {repr(emotion)}\n"
                        "temp_mp3 = Path(r'c:\\Users\\Mahesh\\OneDrive\\Desktop\\jarvis\\backend') / f'temp_{uuid.uuid4().hex}.mp3'\n"
                        "async def run_edge_tts():\n"
                        "    import edge_tts\n"
                        "    voice = 'en-IN-NeerjaExpressiveNeural'\n"
                        "    communicate = edge_tts.Communicate(text, voice, rate=speed_arg)\n"
                        "    await communicate.save(str(temp_mp3))\n"
                        "alias_name = f'mp3_{uuid.uuid4().hex}'\n"
                        "def play_mp3():\n"
                        "    ctypes.windll.winmm.mciSendStringW(f'close {alias_name}', None, 0, 0)\n"
                        "    open_cmd = f'open \"{temp_mp3}\" type mpegvideo alias {alias_name}'\n"
                        "    ctypes.windll.winmm.mciSendStringW(open_cmd, None, 0, 0)\n"
                        "    ctypes.windll.winmm.mciSendStringW(f'play {alias_name} wait', None, 0, 0)\n"
                        "    ctypes.windll.winmm.mciSendStringW(f'close {alias_name}', None, 0, 0)\n"
                        "def speak_local_fallback():\n"
                        "    try:\n"
                        "        import pyttsx3\n"
                        "        engine = pyttsx3.init()\n"
                        "        voices = engine.getProperty('voices')\n"
                        "        selected_voice = None\n"
                        "        for v in voices:\n"
                        "            name = v.name.lower()\n"
                        "            if 'female' in name or 'zira' in name or 'hazel' in name:\n"
                        "                selected_voice = v.id\n"
                        "                break\n"
                        "        if selected_voice:\n"
                        "            engine.setProperty('voice', selected_voice)\n"
                        "        sapi_rate = 180\n"
                        "        if emotion == 'excited':\n"
                        "            sapi_rate = 195\n"
                        "        elif emotion == 'calm':\n"
                        "            sapi_rate = 168\n"
                        "        engine.setProperty('rate', sapi_rate)\n"
                        "        engine.say(text)\n"
                        "        engine.runAndWait()\n"
                        "    except Exception as e:\n"
                        "        print(f'Fallback failed: {e}')\n"
                        "try:\n"
                        "    asyncio.run(run_edge_tts())\n"
                        "    play_mp3()\n"
                        "    try:\n"
                        "        if temp_mp3.exists():\n"
                        "            os.remove(temp_mp3)\n"
                        "    except Exception:\n"
                        "        pass\n"
                        "except Exception as exc:\n"
                        "    import traceback\n"
                        "    try:\n"
                        "        with open(r'c:\\Users\\Mahesh\\OneDrive\\Desktop\\jarvis\\backend\\tts_debug.log', 'a', encoding='utf-8') as debug_f:\n"
                        "            debug_f.write('=== TTS Run Error ===\\n')\n"
                        "            traceback.print_exc(file=debug_f)\n"
                        "    except Exception:\n"
                        "        pass\n"
                        "    speak_local_fallback()\n"
                    )
                    # Resolve python interpreter executable: prioritize .venv python to guarantee edge-tts works
                    from pathlib import Path
                    venv_python = Path(r"c:\Users\Mahesh\OneDrive\Desktop\jarvis\.venv\Scripts\python.exe")
                    if venv_python.exists():
                        python_exe = str(venv_python)
                    else:
                        python_exe = sys.executable
                        exe_path = Path(python_exe)
                        if exe_path.name.lower() not in ("python.exe", "pythonw.exe", "python", "pythonw"):
                            for name in ("python.exe", "pythonw.exe", "python", "pythonw"):
                                candidate = exe_path.parent / name
                                if candidate.is_file():
                                    python_exe = str(candidate)
                                    break
                    # 0x08000000 is CREATE_NO_WINDOW on Windows
                    _speech_process = subprocess.Popen(
                        [python_exe, "-c", script],
                        creationflags=0x08000000
                    )
                    _speech_process.wait()
                except Exception as e:
                    print(f"TTS Process Error: {e}")
                finally:
                    _is_speaking = False

            # Start execution asynchronously
            threading.Thread(target=_run, daemon=True).start()

        return True, ""
    except Exception as exc:  # noqa: BLE001
        _is_speaking = False
        return False, f"Could not speak: {exc}"
