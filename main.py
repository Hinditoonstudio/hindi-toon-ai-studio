import os, re, json, uuid, shutil, subprocess, asyncio
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
PROJECTS = DATA / "projects"
OUTPUTS = DATA / "outputs"
UPLOADS = DATA / "uploads"
for p in (PROJECTS, OUTPUTS, UPLOADS):
    p.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Hindi Toon AI Studio")
app.mount("/static", StaticFiles(directory=str(BASE / "app" / "static")), name="static")

class StoryRequest(BaseModel):
    topic: str
    duration_minutes: int = 5
    category: str = "Moral Story"
    style: str = "3D Cartoon"
    language: str = "Hindi"

def clean(s: str) -> str:
    return re.sub(r"[<>]", "", (s or "")).strip()

def make_storyboard(req: StoryRequest):
    topic = clean(req.topic) or "एक जादुई दोस्ती"
    n = max(4, min(60, req.duration_minutes * 6))
    total = req.duration_minutes * 60
    base, rem = divmod(total, n)
    beats = [
        ("शुरुआत", "जगह और मुख्य किरदार का परिचय"),
        ("समस्या", "किरदार के सामने एक चुनौती आती है"),
        ("योजना", "किरदार समस्या का हल खोजने निकलता है"),
        ("मोड़", "एक अप्रत्याशित घटना कहानी बदल देती है"),
        ("कोशिश", "किरदार हिम्मत और समझदारी दिखाता है"),
        ("चरम", "सबसे रोमांचक पल आता है"),
        ("समाधान", "समस्या का हल निकलता है"),
        ("सीख", "कहानी से एक प्यारी सीख मिलती है"),
    ]
    scenes = []
    for i in range(n):
        title, beat = beats[i % len(beats)]
        dur = base + (1 if i < rem else 0)
        scenes.append({
            "id": i + 1,
            "title": f"सीन {i+1}: {title}",
            "duration": dur,
            "visual_prompt": f"{req.style}, {beat}, कहानी: {topic}, colorful cinematic composition, consistent characters, family friendly",
            "dialogue": (
                f"नैरेटर: {topic} की कहानी में आगे क्या होगा? चलिए देखते हैं।"
                if i == 0 else
                f"नैरेटर: {beat}। {topic} की कहानी आगे बढ़ती है।"
            ),
            "image": None
        })
    return {"title": topic[:70], "duration": total, "scenes": scenes}

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "app" / "static" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    return {"ok": True, "ffmpeg": shutil.which("ffmpeg") is not None,
            "tts_enabled": os.getenv("ENABLE_TTS", "false").lower() == "true"}

@app.post("/api/storyboard")
async def storyboard(req: StoryRequest):
    # Built-in generator is always available. Gemini can be added server-side without exposing keys.
    return make_storyboard(req)

@app.post("/api/upload/{scene_id}")
async def upload_image(scene_id: int, file: UploadFile = File(...)):
    if scene_id < 1 or scene_id > 60:
        raise HTTPException(400, "Invalid scene")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "Upload PNG, JPG or WEBP images only")
    name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOADS / name
    data = await file.read()
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(413, "Image must be under 12 MB")
    dest.write_bytes(data)
    return {"url": f"/api/image/{name}"}

@app.get("/api/image/{name}")
def get_image(name: str):
    path = UPLOADS / Path(name).name
    if not path.exists():
        raise HTTPException(404, "Image not found")
    return FileResponse(path)

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2500:])
    return p

def escape_ass(s):
    return (s or "").replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")

@app.post("/api/render")
async def render(payload: dict):
    if not shutil.which("ffmpeg"):
        raise HTTPException(500, "FFmpeg is not installed. Install FFmpeg and restart the app.")
    scenes = payload.get("scenes") or []
    if not scenes:
        raise HTTPException(400, "Please create a storyboard first.")
    scenes = scenes[:60]
    job = uuid.uuid4().hex[:10]
    work = DATA / f"work_{job}"
    work.mkdir(parents=True, exist_ok=True)
    clips = []
    try:
        for idx, sc in enumerate(scenes):
            dur = max(2, min(60, int(sc.get("duration", 10))))
            image_url = sc.get("image")
            src = None
            if image_url and image_url.startswith("/api/image/"):
                src = UPLOADS / Path(image_url.split("/")[-1]).name
            # Create a clean graphic background if no image was uploaded.
            if not src or not src.exists():
                from PIL import Image, ImageDraw, ImageFont
                im = Image.new("RGB", (1920, 1080), (20 + (idx*13)%45, 24 + (idx*7)%40, 55 + (idx*11)%70))
                d = ImageDraw.Draw(im)
                try:
                    font = ImageFont.truetype("DejaVuSans.ttf", 64)
                    small = ImageFont.truetype("DejaVuSans.ttf", 36)
                except:
                    font = small = ImageFont.load_default()
                title = str(sc.get("title", f"Scene {idx+1}"))[:80]
                d.rounded_rectangle((100, 250, 1820, 800), radius=50, fill=(35, 40, 80), outline=(150, 120, 255), width=5)
                d.text((150, 360), title, font=font, fill="white")
                d.text((150, 510), "Add your own cartoon image for this scene", font=small, fill=(210, 215, 255))
                src = work / f"card_{idx}.png"
                im.save(src)
            out = work / f"clip_{idx:03d}.mp4"
            # Scale/crop + subtle zoom effect. Still-image animation works in free mode.
            vf = f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,zoompan=z='min(zoom+0.0007,1.08)':d={dur*25}:s=1920x1080:fps=25,setsar=1"
            run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-t", str(dur), "-vf", vf,
                 "-r", "25", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "24", str(out)])
            clips.append(out)

        concat = work / "concat.txt"
        concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips), encoding="utf-8")
        silent = work / "silent.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
             "-c", "copy", str(silent)])

        # Generate subtitle track as an SRT file. The MP4 gets subtitles burned in when possible.
        srt = work / "captions.srt"
        cursor = 0
        lines = []
        for i, sc in enumerate(scenes, 1):
            dur = max(2, min(60, int(sc.get("duration", 10))))
            start, end = cursor, cursor + dur
            def stamp(t):
                h, rem = divmod(t, 3600); m, sec = divmod(rem, 60)
                return f"{h:02}:{m:02}:{sec:02},000"
            text = clean(str(sc.get("dialogue", "")))[:500]
            if text:
                lines += [str(i), f"{stamp(start)} --> {stamp(end)}", text, ""]
            cursor = end
        srt.write_text("\n".join(lines), encoding="utf-8")
        final = OUTPUTS / f"hindi_toon_{job}.mp4"
        # Burn subtitles when FFmpeg subtitle filter is available; otherwise export clean video.
        try:
            run(["ffmpeg", "-y", "-i", str(silent), "-vf", f"subtitles={srt.as_posix()}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-c:a", "aac",
                 "-b:a", "128k", str(final)])
        except Exception:
            shutil.copy2(silent, final)
        return {"ok": True, "download_url": f"/api/download/{final.name}",
                "message": "Video render complete. Add scene images for a richer cartoon look."}
    except Exception as e:
        raise HTTPException(500, f"Render failed: {str(e)}")
    finally:
        shutil.rmtree(work, ignore_errors=True)

@app.get("/api/download/{name}")
def download(name: str):
    path = OUTPUTS / Path(name).name
    if not path.exists():
        raise HTTPException(404, "Video not found")
    return FileResponse(path, media_type="video/mp4", filename=path.name)
