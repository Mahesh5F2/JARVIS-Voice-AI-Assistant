# 🤖 JARVIS Voice AI Assistant

Voice-enabled assistant on **Windows**: captures speech (server microphone), sends text to **Google Gemini** (`gemini-2.5-flash`), speaks replies with **pyttsx3**, and runs simple local actions. The **FastAPI** backend exposes a **WebSocket** API and serves a dark-themed web UI.

## Features

- Speech-to-text and TTS on the machine running the server (`SpeechRecognition` + `pyttsx3`)
- Gemini chat with last **5** messages kept in memory
- Built-in actions: **open Chrome**, **search for …**, **what time**, **create note …**
- Web UI: chat, mic button, status (**Listening** / **Thinking** / **Speaking**)

## Prerequisites

- **Python 3.10+** (recommended)
- **Windows** with a working microphone (for server-side listen)
- **Google AI Studio** API key: [Get an API key](https://aistudio.google.com/apikey)

### Microphone dependency (PyAudio)

`SpeechRecognition` needs **PyAudio** for the default microphone backend on Windows:

```powershell
pip install PyAudio
```

If `pip install PyAudio` fails, try a prebuilt wheel for your Python version from [Christoph Gohlke’s archives](https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio) or install via **conda**.

## Setup

1. **Open a terminal** in the project folder `jarvis-ai`:

   ```powershell
   cd path\to\jarvis-ai
   ```

2. **Create a virtual environment** (recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**:

   ```powershell
   pip install -r requirements.txt
   pip install PyAudio
   ```

4. **Add your API key** — edit the `.env` file in `jarvis-ai` (next to `requirements.txt`):

   ```env
   GEMINI_API_KEY=your_actual_key_here
   ```

   The backend loads this file explicitly from the project root using `Path(__file__).resolve().parent.parent / ".env"` with `override=True`.

## How to run

From `jarvis-ai` with the virtual environment activated:

```powershell
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open a browser: **http://127.0.0.1:8000**

- Type in the box and click **Send**, or click **🎤** to dictate (uses the **server** microphone — the PC running Python must have a mic).
- **Clear** resets the in-memory conversation (last 5 turns).

## Run from VS Code

1. **File → Open Folder** and select the `jarvis-ai` folder.
2. **Terminal → New Terminal** (PowerShell).
3. Activate venv and start the server:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. Use **Run and Debug** (optional): create `.vscode/launch.json` with a **Python** configuration that runs module `uvicorn` with args `backend.main:app --reload --host 127.0.0.1 --port 8000`.

## Project layout

```text
jarvis-ai/
├── backend/
│   ├── main.py        # FastAPI + WebSocket + static frontend
│   ├── ai_engine.py   # Gemini (gemini-2.5-flash)
│   ├── voice.py       # listen / speak
│   ├── actions.py     # Chrome, search, time, notes
│   └── memory.py      # last 5 messages
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
├── .env
├── requirements.txt
└── README.md
```

Notes are saved under `backend/notes/` as timestamped `.txt` files.

## Troubleshooting

-## 🔧 Troubleshooting

### GEMINI_API_KEY not found

Create a `.env` file in the project root and add:

```env
GEMINI_API_KEY=your_api_key_here
```

Restart the server after updating the API key.

### Microphone not working

- Install PyAudio
- Allow Windows microphone permissions
- Ensure the correct microphone is selected

### API Errors

- Verify your API key
- Check your internet connection
- Ensure your Gemini API quota is available

### Port Already in Use

If port **8000** is occupied, stop the running process or start the server on another port.
## License

## 📄 License

This project is licensed under the MIT License.
