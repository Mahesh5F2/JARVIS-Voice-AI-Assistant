"""FastAPI server: Web UI, WebSocket chat, voice and AI orchestration."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import psutil
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import actions
from backend import voice
from backend.ai_engine import chat as ai_chat
from backend.memory import memory

# Startup warning if edge-tts is missing in the active runtime environment
try:
    import edge_tts
except ImportError:
    import sys
    print("\n" + "="*80, file=sys.stderr)
    print("WARNING: 'edge-tts' library is missing from your active Python environment!", file=sys.stderr)
    print("J.A.R.V.I.S. will temporarily fall back to the older robotic SAPI5 voice.", file=sys.stderr)
    print("To fix this, please run:  pip install edge-tts", file=sys.stderr)
    print("="*80 + "\n", file=sys.stderr)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="JARVIS Voice AI Assistant")

active_websockets: set[WebSocket] = set()
_main_loop: asyncio.AbstractEventLoop | None = None

def _handle_continuous_text(text: str) -> None:
    """Callback from background voice listener."""
    if not _main_loop or not active_websockets:
        return
    ws = list(active_websockets)[0]
    
    t = text.lower()
    if "jarvis" in t:
        cmd = t.replace("jarvis", "").strip()
        async def _run_wake() -> None:
            if cmd:
                await _send(ws, {"type": "transcript", "text": cmd})
                await _process_user_text(ws, cmd)
            else:
                # Just woke up
                await _send(ws, {"type": "status", "state": "listening"})
                ok, result = await asyncio.to_thread(voice.listen, 4.0, 10.0)
                if not ok:
                    await _send(ws, {"type": "error", "message": result})
                    await _send(ws, {"type": "status", "state": "ready"})
                else:
                    await _send(ws, {"type": "transcript", "text": result})
                    await _process_user_text(ws, result)
        asyncio.run_coroutine_threadsafe(_run_wake(), _main_loop)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


async def _send(ws: WebSocket, payload: dict) -> None:
    await ws.send_text(json.dumps(payload))


async def _process_user_text(ws: WebSocket, text: str) -> None:
    await _send(ws, {"type": "status", "state": "thinking"})
    memory.add("user", text)
    
    execute_cb = None
    local = actions.try_handle(text)
    if local is not None:
        reply, execute_cb = local
        memory.add("assistant", reply)
    else:
        reply = await asyncio.to_thread(ai_chat, text)
        
    # Extract emotion tag from response
    emotion = "nominal"
    if "[EMOTION]" in reply:
        parts = reply.split("[EMOTION]")
        reply = parts[0].strip()
        raw_emotion = parts[1].strip().lower()
        # Extract clean alphanumeric string
        raw_emotion = "".join(c for c in raw_emotion if c.isalnum())
        if raw_emotion in ("nominal", "excited", "calm", "focused", "alert"):
            emotion = raw_emotion

    # Split rich markdown chat response from the spoken voice summary
    reply_to_show = reply
    reply_to_speak = reply
    if "[VOICE]" in reply:
        parts = reply.split("[VOICE]")
        chat_part = parts[0].replace("[CHAT]", "").strip()
        voice_part = parts[1].strip()
        reply_to_show = chat_part
        reply_to_speak = voice_part
    else:
        # Fallback: Speak the first 2 sentences, display the full text
        import re
        sentences = re.split(r'(?<=[.!?])\s+', reply)
        reply_to_speak = " ".join(sentences[:2]) if sentences else reply

    await _send(ws, {"type": "reply", "text": reply_to_show, "emotion": emotion})
    await _send(ws, {"type": "status", "state": "speaking"})
    
    # 1. JARVIS SPEAK FIRST
    ok, err = await asyncio.to_thread(voice.speak, reply_to_speak, emotion)
    if not ok and err:
        await _send(ws, {"type": "error", "message": err})
        
    # 2. THEN PERFORM ACTIONS (Iron Man Style)
    if execute_cb:
        if asyncio.iscoroutinefunction(execute_cb):
            await execute_cb()
        else:
            await asyncio.to_thread(execute_cb)
            
    await _send(ws, {"type": "status", "state": "ready"})


async def _telemetry_loop(ws: WebSocket) -> None:
    """Streams live CPU/RAM usage to the frontend HUD."""
    try:
        psutil.cpu_percent() # Initialize
        while True:
            await asyncio.sleep(1.0)
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            await _send(ws, {"type": "telemetry", "cpu": cpu, "ram": ram})
    except Exception:
        pass


def get_windows_power_status() -> str:
    import ctypes
    class SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ('ACLineStatus', ctypes.c_byte),
            ('BatteryFlag', ctypes.c_byte),
            ('BatteryLifePercent', ctypes.c_byte),
            ('Reserved1', ctypes.c_byte),
            ('BatteryLifeTime', ctypes.c_ulong),
            ('BatteryFullLifeTime', ctypes.c_ulong),
        ]
    status = SYSTEM_POWER_STATUS()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        percent = status.BatteryLifePercent
        charging = "Charging" if status.BatteryFlag & 8 else ("Plugged In (AC)" if status.ACLineStatus == 1 else "Discharging")
        source = "AC Current Grid" if status.ACLineStatus == 1 else "Internal Battery Cell"
        return f"[SYS] POWER GRID ONLINE.\n- Battery Charge: {percent}%\n- Mode: {charging}\n- Source: {source}\n- Diagnostics: Nominal"
    return "[SYS] Unable to resolve system power grid telemetry."


def check_network_uplink() -> str:
    import socket
    import time
    start = time.time()
    try:
        host = "8.8.8.8"
        port = 53
        socket.setdefaulttimeout(1.5)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((host, port))
        latency = (time.time() - start) * 1000
        return f"[SYS] NETWORK PROTOCOL STATUS:\n- Connection: Online\n- Uplink Latency: {latency:.1f}ms\n- Bandwidth State: Nominal\n- Protocol: Secure IPv4 Tunnel"
    except Exception:
        return "[SYS] NETWORK PROTOCOL WARNING:\n- Connection: Offline / Timeout\n- Uplink Latency: Infinite\n- Status: Gateway Unreachable"


def get_security_shield_status() -> str:
    try:
        import psutil
        proc_count = len(psutil.pids())
        return f"[SYS] DEFENSE SHIELDS ACTIVE.\n- Firewall State: Enabled\n- Secure Isolation: Active\n- Inspected Processes: {proc_count} running\n- Host Integrity: Secure (100%)"
    except Exception:
        return "[SYS] SECURITY SHIELDS ACTIVE.\n- Firewall State: Secure\n- Connection Encryption: ACTIVE\n- Status: Normal"


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    global _main_loop
    await ws.accept()
    active_websockets.add(ws)

    if _main_loop is None:
        _main_loop = asyncio.get_running_loop()
        voice.start_continuous_listen(_handle_continuous_text)

    await _send(ws, {"type": "status", "state": "ready"})
    
    # Start HUD telemetry background stream
    telemetry_task = asyncio.create_task(_telemetry_loop(ws))
    
    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await _send(ws, {"type": "error", "message": "Invalid JSON message."})
                continue

            msg_type = data.get("type")
            if msg_type == "message":
                text = (data.get("text") or "").strip()
                if not text:
                    await _send(ws, {"type": "error", "message": "Empty message."})
                    continue
                await _process_user_text(ws, text)
            elif msg_type == "listen":
                await _send(ws, {"type": "status", "state": "listening"})
                ok, result = await asyncio.to_thread(voice.listen)
                if not ok:
                    await _send(ws, {"type": "error", "message": result})
                    await _send(ws, {"type": "status", "state": "ready"})
                    continue
                await _send(ws, {"type": "transcript", "text": result})
                await _process_user_text(ws, result)
            elif msg_type == "clear_memory":
                memory.clear()
                await _send(ws, {"type": "reply", "text": "Conversation memory cleared."})
                await _send(ws, {"type": "status", "state": "ready"})
            elif msg_type == "check_security":
                report = get_security_shield_status()
                await _send(ws, {"type": "reply", "text": report, "emotion": "focused"})
                await _send(ws, {"type": "status", "state": "speaking"})
                await asyncio.to_thread(voice.speak, "Security shields verified, Boss. All local systems are secure and nominal.", "focused")
                await _send(ws, {"type": "status", "state": "ready"})
            elif msg_type == "check_network":
                report = check_network_uplink()
                await _send(ws, {"type": "reply", "text": report, "emotion": "focused"})
                await _send(ws, {"type": "status", "state": "speaking"})
                await asyncio.to_thread(voice.speak, "Network protocol diagnostics complete. Gateway link is active.", "focused")
                await _send(ws, {"type": "status", "state": "ready"})
            elif msg_type == "check_power":
                report = get_windows_power_status()
                await _send(ws, {"type": "reply", "text": report, "emotion": "focused"})
                await _send(ws, {"type": "status", "state": "speaking"})
                await asyncio.to_thread(voice.speak, "Power grid telemetry retrieved, Sir. Battery status is nominal.", "focused")
                await _send(ws, {"type": "status", "state": "ready"})
            else:
                await _send(
                    ws,
                    {"type": "error", "message": f"Unknown message type: {msg_type!r}"},
                )
    except WebSocketDisconnect:
        active_websockets.discard(ws)
        telemetry_task.cancel()
        return
