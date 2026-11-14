"""
transcriber.py  (v2)

Same public functions as before (extract_video_id, get_video_title,
transcribe_with_captions, transcribe_with_whisper, get_lecture_transcript) but:

  * Captions: ALL English caption tracks are fetched and the one with the most real
    text is used. (Before, the first track won - for vv4y_uOneC0 that was a 1-line
    "PLEASE CORRECT" note, while the real captions are in the en-GB track.)
  * A usability guard: captions with too few words for the video's length are
    rejected and speech-to-text is used instead. (Before, anything over 30
    characters was accepted.)
  * Timestamps are kept: the result now has "segments" = [{start, end, text}, ...].
    main.py already reads result["segments"]; it was always empty until now.
  * Speech-to-text fallback prefers faster-whisper (if installed), then openai-whisper.
"""
import os
import re
import tempfile
from typing import Tuple, Optional, List, Dict, Any

MIN_WORDS = 50              # fewer real words than this -> captions unusable
MIN_WORDS_PER_MINUTE = 20   # a real lecture is ~120-160; this only catches near-empty tracks
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
MAX_TRACKS_TO_FETCH = 4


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
    if len(url) == 11 and re.match(r"^[0-9A-Za-z_-]{11}$", url):
        return url
    return url


def get_video_info(video_id: str) -> Dict[str, Any]:
    """Title and duration (seconds) via yt-dlp; safe fallbacks if it fails."""
    info: Dict[str, Any] = {"title": f"Lecture ({video_id})", "duration": None}
    try:
        import yt_dlp
        opts = {"skip_download": True, "quiet": True, "no_warnings": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            data = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
        if data:
            if data.get("title"):
                info["title"] = data["title"]
            if data.get("duration"):
                info["duration"] = float(data["duration"])
    except Exception:
        pass
    return info


def get_video_title(video_id: str) -> str:
    """Attempt to fetch video title via yt-dlp or fallback to formatted string."""
    return get_video_info(video_id)["title"]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _real_words(text: str) -> int:
    """Word count ignoring sound tags like [Music] / [Applause]."""
    return len(re.sub(r"\[[^\]]{0,30}\]", " ", text).split())


def _usable(text: str, duration: Optional[float]) -> bool:
    words = _real_words(text)
    if words < MIN_WORDS:
        return False
    if duration and duration > 0:
        return words / (duration / 60.0) >= MIN_WORDS_PER_MINUTE
    return True


def _segments_from_snippets(snippets) -> List[Dict[str, Any]]:
    segs = []
    for s in snippets:
        txt = (getattr(s, "text", "") or "").replace("\n", " ").strip()
        if not txt:
            continue
        start = float(getattr(s, "start", 0.0) or 0.0)
        dur = float(getattr(s, "duration", 0.0) or 0.0)
        segs.append({"start": round(start, 2), "end": round(start + dur, 2), "text": txt})
    return segs


def _join(segs: List[Dict[str, Any]]) -> str:
    return " ".join(s["text"] for s in segs).strip()


# --------------------------------------------------------------------------- #
# Fast path: YouTube captions (best track wins)
# --------------------------------------------------------------------------- #
def transcribe_with_captions(video_id: str, duration: Optional[float] = None
                             ) -> Tuple[str, str, List[Dict[str, Any]]]:
    """
    Fetch every English caption track (or, if there is no English one, the first few
    tracks) and return (text, method, segments) for the track with the most real text.
    Raises RuntimeError if no track is usable for this video's length.
    """
    from youtube_transcript_api import YouTubeTranscriptApi

    try:
        ytt = YouTubeTranscriptApi()
        tracks = list(ytt.list(video_id))
    except Exception as e:
        raise RuntimeError(f"Captions extraction failed: {e}")
    if not tracks:
        raise RuntimeError("No caption transcripts found for this video.")

    english = [t for t in tracks if str(getattr(t, "language_code", "")).lower().startswith("en")]
    candidates = (english or tracks)[:MAX_TRACKS_TO_FETCH]

    best = None  # (words, label, segs)
    report = []
    for t in candidates:
        lang = getattr(t, "language_code", "?")
        kind = "auto" if getattr(t, "is_generated", False) else "manual"
        try:
            segs = _segments_from_snippets(t.fetch())
        except Exception as e:
            report.append(f"{lang}({kind}): fetch failed [{str(e)[:60]}]")
            continue
        words = _real_words(_join(segs))
        report.append(f"{lang}({kind}): {len(segs)} snippets, {words} words")
        if best is None or words > best[0]:
            best = (words, f"captions_{lang}" + ("_auto" if kind == "auto" else ""), segs)
    print("[Transcriber] caption tracks -> " + "; ".join(report))

    if best is None:
        raise RuntimeError("No caption track could be downloaded.")
    text = _join(best[2])
    if not _usable(text, duration):
        mins = f"{duration / 60:.1f} min" if duration else "unknown length"
        raise RuntimeError(f"Captions too short to use: best track has {best[0]} words for a video of {mins}.")
    return text, best[1], best[2]


# --------------------------------------------------------------------------- #
# Fallback path: download audio + speech-to-text
# --------------------------------------------------------------------------- #
def _download_audio(video_id: str) -> str:
    import yt_dlp
    temp_dir = tempfile.gettempdir()
    audio_path = os.path.join(temp_dir, f"ai_lecture_{video_id}.mp3")
    try:
        opts = {
            "format": "bestaudio/best",
            "outtmpl": os.path.join(temp_dir, f"ai_lecture_{video_id}.%(ext)s"),
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                "preferredquality": "128"}],
            "quiet": True, "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
        if not os.path.exists(audio_path):
            for f in os.listdir(temp_dir):
                if f.startswith(f"ai_lecture_{video_id}"):
                    audio_path = os.path.join(temp_dir, f)
                    break
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Could not locate downloaded audio for {video_id}")
    except Exception:
        # no ffmpeg? take the raw m4a stream instead
        audio_path = os.path.join(temp_dir, f"ai_lecture_{video_id}.m4a")
        opts = {"format": "m4a/bestaudio/best", "outtmpl": audio_path, "quiet": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
    return audio_path


def transcribe_with_whisper(video_id: str) -> Tuple[str, str, List[Dict[str, Any]]]:
    """Download audio with yt-dlp and transcribe it. Returns (text, method, segments)."""
    audio_path = _download_audio(video_id)
    try:
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
            seg_iter, _info = model.transcribe(audio_path, vad_filter=True)
            segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                    for s in seg_iter if s.text.strip()]
            return _join(segs), "faster_whisper_stt", segs
        except ImportError:
            import whisper
            model = whisper.load_model(WHISPER_MODEL)
            result = model.transcribe(audio_path, fp16=False)
            segs = [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
                    for s in result.get("segments", []) if s["text"].strip()]
            text = result.get("text", "").strip() or _join(segs)
            return text, "whisper_stt", segs
    finally:
        if os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except OSError:
                pass


# --------------------------------------------------------------------------- #
# Orchestrator
# --------------------------------------------------------------------------- #
def get_lecture_transcript(url_or_id: str) -> dict:
    """
    1. Try YouTube captions (best English track, must be long enough for the video).
    2. Otherwise download the audio and run speech-to-text.
    """
    video_id = extract_video_id(url_or_id)
    info = get_video_info(video_id)
    title, duration = info["title"], info["duration"]

    caption_err = None
    try:
        transcript, source, segments = transcribe_with_captions(video_id, duration)
        if len(transcript.strip()) > 30:
            return {"video_id": video_id, "title": title, "transcript": transcript,
                    "source": source, "segments": segments, "success": True}
    except Exception as e:
        caption_err = e
        print(f"[Transcriber] Caption retrieval failed: {e} -> trying speech-to-text fallback")

    try:
        transcript, source, segments = transcribe_with_whisper(video_id)
        if len(transcript.strip()) > 30:
            return {"video_id": video_id, "title": title, "transcript": transcript,
                    "source": source, "segments": segments, "success": True}
        raise RuntimeError("Extracted transcript was empty.")
    except Exception as whisper_err:
        print(f"[Transcriber] Speech-to-text failed: {whisper_err}")
        raise RuntimeError(
            f"Could not transcribe video {video_id}. Captions: {caption_err}. "
            f"Speech-to-text failed ({whisper_err})."
        )