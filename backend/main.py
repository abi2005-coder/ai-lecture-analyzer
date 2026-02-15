from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel
import yt_dlp
import whisper
import os
from youtube_transcript_api import YouTubeTranscriptApi


# ================== APP SETUP ==================

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # allow React app
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🔥 Fast Whisper model (fallback only)
whisper_model = whisper.load_model("tiny")


# ================== REQUEST MODEL ==================

class VideoRequest(BaseModel):
    url: str


# ================== HELPER FUNCTIONS ==================

def extract_video_id(url: str):
    """Extract video ID from YouTube URL"""
    if "v=" in url:
        return url.split("v=")[-1].split("&")[0]
    elif "youtu.be/" in url:
        return url.split("youtu.be/")[-1]
    return url


# ================== ROUTES ==================

@app.get("/")
def home():
    return {"message": "Backend working properly"}


@app.post("/transcribe")
async def transcribe_video(data: VideoRequest):

    video_id = extract_video_id(data.url)

    # =====================================================
    # ⚡ STEP 1 — TRY CAPTIONS FIRST (VERY FAST)
    # =====================================================

    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id)
        text = " ".join([t["text"] for t in transcript])

        source = "captions"

    except:
        # =================================================
        # 🐢 STEP 2 — FALLBACK TO WHISPER (SLOWER)
        # =================================================

        audio_file = "audio.mp3"

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": "audio.%(ext)s",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
            }],
            "quiet": True
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([data.url])

        result = whisper_model.transcribe(audio_file)
        text = result["text"]

        source = "whisper"

        if os.path.exists(audio_file):
            os.remove(audio_file)

    # =====================================================
    # 🧠 STEP 3 — GENERATE CLEAN NOTES
    # =====================================================

    sentences = text.split(".")
    bullet_points = "\n".join(
        [f"• {s.strip()}" for s in sentences[:25] if len(s.strip()) > 10]
    )

    notes = f"""
📌 GENERATED NOTES

{bullet_points}
"""

    return {
        "notes": notes,
        "source": source
    }
