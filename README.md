# Hindi Toon AI Studio

A starter web app for creating Hindi cartoon-style YouTube videos.

## What works in this starter
- Responsive dashboard with Free and Pro modes.
- Story prompt -> editable 30-scene storyboard (default 5 minutes).
- Hindi dialogue fields, scene duration and visual prompt editing.
- Upload an image per scene (optional).
- Render a 1920x1080 MP4 using FFmpeg with slow pan/zoom effects, scene transitions, title cards, subtitles, and optional background music.
- Download the rendered MP4.

## Requirements
- Python 3.10+
- FFmpeg installed and available on PATH.
- For voice generation: `edge-tts` (optional; internet required). Without it, video renders with subtitles and music only.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Optional Hindi voice
Install edge-tts:
```bash
pip install edge-tts
```
Set `ENABLE_TTS=true` in `.env` (copy `.env.example` to `.env`). The app will create Hindi narration audio from scene dialogue using a Hindi voice. Voice generation requires internet access.

## Optional AI story generation
Set `GEMINI_API_KEY` in `.env` to enable Gemini story/script generation. The app still works without it using its built-in storyboard generator.
Never put API keys in frontend code.

## Important limitations
This is a working starter/editor, not a hosted cloud service and not a one-click full generative video model. Free mode renders animated still images and text using FFmpeg. Pro mode has a provider adapter placeholder: connect a video-generation provider on the backend and implement its API according to that provider's current documentation. AI video APIs and cloud hosting may cost money. Do not promise unlimited free generation.

## Project layout
- `app/main.py` - FastAPI routes and video rendering
- `app/static/index.html` - UI
- `requirements.txt` - Python dependencies
- `.env.example` - optional server-side settings


## Deploy online (Render)
This project now includes a Dockerfile and `render.yaml` for deployment.
1. Upload the project folder to a GitHub repository.
2. Sign in to Render and choose **New > Blueprint**.
3. Connect the GitHub repository containing `render.yaml`.
4. Review the service and deploy. Add `GEMINI_API_KEY` only if you have one.
5. When deployment finishes, open the `onrender.com` URL shown by Render.

Note: You must sign in to Render/GitHub and approve deployment yourself; this chat cannot access your accounts or publish under your identity. Video rendering uses server CPU and storage. For reliable saved project/video files, configure persistent storage and monitor hosting costs. The `starter` plan in the blueprint may be billable; change it only after checking Render's current plan options.
