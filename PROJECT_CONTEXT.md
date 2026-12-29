# Rahasya AI Studio 2.0

Rahasya Lokam is a Telugu YouTube channel project covering Indian mysteries, abandoned places, temples, history and folklore. The long-term goal is a topic-to-video studio with realistic motion. The immediate deliverable is a reliable standalone video from an existing storyboard.

## Constraints and architecture

The budget is ₹0, including hosting, inference and hardware. Target Windows, Intel i3-7020U (2 cores), 12 GB RAM, HD 620 and Radeon 520 with 2 GB VRAM. Use sequential CPU rendering. The checked development environment has Python 3.13.1 and Node 20.17.0. Oxlint declares a newer Node requirement.

React and Vite on localhost port 5173 call FastAPI on localhost port 8000. SQLite holds projects, ordered scenes and generation jobs. Files live under backend/data/media by project ID. The script engine uses templates and Telugu keywords. Pillow supplies local images and Python synthesizes ambience. Existing OpenAI, Gemini, Pollinations and ElevenLabs integrations are external and quota dependent. ENABLE_EXTERNAL_AI defaults to false even with saved keys. Leave it false for zero-budget use. On Windows x64, espeakng-loader 0.2.4 and FFmpeg provide synthetic Telugu and English speech through a local worker. Generation keeps linked MP3s and fills missing speech. If the worker fails, the app warns about missing clips. The offline illustration engine recognizes a limited set of Telugu and English keywords and falls back to silhouettes. It cannot generate arbitrary realistic images.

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

## Phase 2 cinematic export

Expand Cinematic effects in Offline export. Midnight mist adds gentle motion, a cool grade, fog, darkened edges and dissolves. Desert dusk uses stronger motion, amber color, dust, light and fades through black. Reset effects restores the Phase 1 defaults. These are per-export controls for the current workspace session. The storyboard player previews the original scene motions. Render at 360p to preview effects before a 720p export.

The camera follows each saved scene direction. Gentle and Dramatic ease in and out. Locked disables camera movement. Fog, dust and rays move independently at different speeds over the image. This simulates depth without estimating the depth of objects. Effects add CPU work. Transition sound is a short noise sweep mixed independently of the background volume. Turn it off for a clean narration track.

Dissolves hold the previous camera endpoint while revealing the incoming shot. Fades divide their time across the cut. Durations are quantized to 24 fps and capped at half the scene length. Captions are composited last. No scene audio is overlapped or shortened.

## Recover an older storyboard without narration

Duplicate the project to preserve the original. Open the copy and choose Regenerate to draw illustrations and fill missing narration, then verify the voice count before exporting. Export alone never creates speech. Each local engine uses a fixed speaker. The older voice menu does not select alternate local speakers. eSpeak NG is GPLv3+ (https://github.com/espeak-ng/espeak-ng). Review package licenses before redistributing binaries.

## Telugu speech clarity

The local installation uses the Telugu Tiny-Voca female voice for Telugu-script scenes. Refresh Telugu voice replaces narration and retimes the saved storyboard without drawing new images. Try 0% background first. Preview and export default to 5% background under narration. Mixed Latin-script text or an unavailable model can trigger basic eSpeak in normal generation. Explicit neural refresh requires every scene to succeed.

The optional model lives outside Git in backend/data/tiny_voca. This machine already had PyTorch 2.6 CPU in base Python on Windows. The worker uses two threads and loads weights with weights_only=True. To reproduce with a compatible CPU PyTorch installation, place best.pt from https://huggingface.co/JaiJaya/telugu-tiny-voca and model.py, phonemizer.py, synthesizer.py from https://github.com/Jaya325/telugu-tiny-voca/tree/d4585afd2c2accecc4e2ef0de110b36854a204f3/src there. The worker verifies pinned SHA-256 values. No downloads occur during generation. Review upstream terms before redistributing weights or code.
