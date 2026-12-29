# Rahasya AI Studio 2.0

Rahasya Lokam is a Telugu YouTube channel project covering Indian mysteries, abandoned places, temples, history and folklore. The long-term goal is a topic-to-video studio with realistic motion. The immediate deliverable is a reliable standalone video from an existing storyboard.

## Constraints and architecture

The budget is ₹0, including hosting, inference and hardware. Target Windows, Intel i3-7020U (2 cores), 12 GB RAM, HD 620 and Radeon 520 with 2 GB VRAM. Use sequential CPU rendering. The checked development environment has Python 3.13.1 and Node 20.17.0. Oxlint declares a newer Node requirement.

React and Vite on localhost port 5173 call FastAPI on localhost port 8000. SQLite holds projects, ordered scenes and generation jobs. Files live under backend/data/media by project ID. The script engine uses templates and Telugu keywords. Pillow supplies local images and Python synthesizes ambience. Existing OpenAI, Gemini, Pollinations and ElevenLabs integrations are external and quota dependent. ENABLE_EXTERNAL_AI defaults to false even with saved keys. Leave it false for zero-budget use. Offline generation has no new spoken voice in Phase 1.

Generation prepares a storyboard. Export MP4 separately calls POST /api/projects/{id}/render. The worker reads current media URLs in scene order, builds a mono 48 kHz voice track, encodes H.264 segments sequentially, mixes the optional WAV, and publishes a unique MP4 after success. GET /status under the project reports job stages. GET /video downloads the latest successful file. GET /captions and /export provide SRT and ZIP. Captions use timed word groups, not forced alignment. Camera effects animate stills.

## Windows startup

From the repository root, install missing dependencies once if necessary. Downloads need internet. Windows requirements include imageio-ffmpeg. An explicit FFMPEG_PATH takes precedence over PATH and the bundled binary. For Telugu burn-in use Windows Nirmala UI and FFmpeg with libass.

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location frontend
npm.cmd install
```

Start in two separate PowerShell windows from the root.

```powershell
.\backend\venv\Scripts\python.exe -B -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
npm.cmd run dev
```

Open http://localhost:5173 and choose an existing project. Confirm saved scenes and voice count. Select 360p for a quick check or 720p for normal export. Choose captions and background volume and select Export MP4. Download and play the file offline. Verify speech after scene changes and compare the SRT. With missing voices, explicitly allow silence only if intended. Set volume to zero for a missing soundtrack. Adjust duration if speech exceeds a scene. Script edits alone do not change the saved storyboard. Regenerate can replace storyboard references. Keep an exported ZIP before rebuilding.
