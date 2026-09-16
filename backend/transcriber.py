import os
import re
import tempfile
from typing import Tuple, Optional

def extract_video_id(url: str) -> str:
    """Extract YouTube 11-character video ID from various YouTube URL formats."""
    url = url.strip()
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})(?:\?|&|$)",
        r"youtu\.be\/([0-9A-Za-z_-]{11})",
        r"youtube\.com\/embed\/([0-9A-Za-z_-]{11})",
        r"youtube\.com\/shorts\/([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    # If the user directly pasted the 11-char ID
    if len(url) == 11 and re.match(r"^[0-9A-Za-z_-]{11}$", url):
        return url
    return url


def get_video_title(video_id: str) -> str:
    """Attempt to fetch video title via yt-dlp or fallback to formatted string."""
    try:
        import yt_dlp
        ydl_opts = {
            "skip_download": True,
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if info and "title" in info:
                return info["title"]
    except Exception:
        pass
    return f"Lecture ({video_id})"


def transcribe_with_captions(video_id: str) -> Tuple[str, str]:
    """
    Fast Path: Attempt to fetch captions via youtube-transcript-api.
    Returns (transcript_text, method_used).
    """
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        ytt = YouTubeTranscriptApi()
        # First try direct fetch
        try:
            data = ytt.fetch(video_id)
            full_text = " ".join([item.text.strip() for item in data if item.text])
            if full_text.strip():
                return full_text, "captions_direct"
        except Exception:
            pass

        # Try list of transcripts (find English or first available)
        transcript_list = ytt.list(video_id)
        # Try manually created english transcripts first
        try:
            transcript = transcript_list.find_transcript(["en", "en-US", "en-GB"])
            data = transcript.fetch()
            return " ".join([item.text.strip() for item in data if item.text]), "captions_en"
        except Exception:
            pass

        # Try auto-generated transcripts
        try:
            transcript = transcript_list.find_generated_transcript(["en", "en-US", "en-GB"])
            data = transcript.fetch()
            return " ".join([item.text.strip() for item in data if item.text]), "captions_auto"
        except Exception:
            pass

        # Fallback to any available language
        for t in transcript_list:
            data = t.fetch()
            return " ".join([item.text.strip() for item in data if item.text]), f"captions_{t.language_code}"
            
    except Exception as e:
        raise RuntimeError(f"Captions extraction failed: {str(e)}")

    raise RuntimeError("No caption transcripts found for this video.")


def transcribe_with_whisper(video_id: str) -> Tuple[str, str]:
    """
    Fallback Path: Download audio using yt-dlp and transcribe using OpenAI Whisper.
    Returns (transcript_text, method_used).
    """
    import yt_dlp
    import whisper

    temp_dir = tempfile.gettempdir()
    audio_path = os.path.join(temp_dir, f"ai_lecture_{video_id}.mp3")

    # 1. Download audio via yt-dlp
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(temp_dir, f"ai_lecture_{video_id}.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "128",
        }],
        "quiet": True,
        "no_warnings": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
    except Exception as e:
        # If ffmpeg conversion fails, try downloading directly without conversion
        direct_opts = {
            "format": "m4a/bestaudio/best",
            "outtmpl": os.path.join(temp_dir, f"ai_lecture_{video_id}.m4a"),
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(direct_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
        audio_path = os.path.join(temp_dir, f"ai_lecture_{video_id}.m4a")

    if not os.path.exists(audio_path):
        # Look for any matching file in temp_dir
        for f in os.listdir(temp_dir):
            if f.startswith(f"ai_lecture_{video_id}"):
                audio_path = os.path.join(temp_dir, f)
                break

    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Could not locate downloaded audio for {video_id}")

    try:
        # Load whisper model (use base for balance between speed & accuracy)
        model = whisper.load_model("base")
        result = model.transcribe(audio_path, fp16=False)
        return result.get("text", "").strip(), "whisper_stt"
    finally:
        # Clean up temporary audio file
        try:
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except Exception:
            pass


def get_lecture_transcript(url_or_id: str) -> dict:
    """
    Orchestrates the dual-mode transcription:
    1. Try YouTube captions first (fast path, seconds)
    2. Fallback to yt-dlp + Whisper STT (fallback path)
    """
    video_id = extract_video_id(url_or_id)
    title = get_video_title(video_id)

    # 1. Fast Path
    try:
        transcript, source = transcribe_with_captions(video_id)
        if len(transcript.strip()) > 30:
            return {
                "video_id": video_id,
                "title": title,
                "transcript": transcript,
                "source": source,
                "success": True
            }
    except Exception as caption_err:
        print(f"[Transcriber] Caption retrieval failed: {caption_err}. Attempting Whisper fallback...")

    # 2. Fallback Path
    try:
        transcript, source = transcribe_with_whisper(video_id)
        if len(transcript.strip()) > 30:
            return {
                "video_id": video_id,
                "title": title,
                "transcript": transcript,
                "source": source,
                "success": True
            }
    except Exception as whisper_err:
        print(f"[Transcriber] Whisper transcription failed: {whisper_err}")
        raise RuntimeError(
            f"Could not transcribe video {video_id}. Captions were unavailable and Whisper audio extraction failed ({whisper_err})."
        )

    raise RuntimeError("Extracted transcript was empty.")
