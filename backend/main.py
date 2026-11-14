import asyncio
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from .database import delete_lecture, get_lecture, init_db, list_lectures, save_lecture
    from .transcriber import extract_video_id, get_lecture_transcript
    from .note_generator import generate_structured_notes
    from .graph_builder import build_knowledge_graph
    from .snapshot_extractor import extract_snapshots_for_sections
except ImportError:
    from database import delete_lecture, get_lecture, init_db, list_lectures, save_lecture
    from transcriber import extract_video_id, get_lecture_transcript
    from note_generator import generate_structured_notes
    from graph_builder import build_knowledge_graph
    from snapshot_extractor import extract_snapshots_for_sections

app = FastAPI(
    title="AI Lecture Analyzer API",
    description="Transforms educational YouTube lectures into structured notes, concepts, and a NetworkX knowledge graph.",
    version="2.0.0",
)

# Initialize SQLite database
init_db()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Serve saved snapshot images as static files at /snapshots/<video_id>/fig_NN.jpg
# ---------------------------------------------------------------------------
_BACKEND_DIR = Path(__file__).parent
_SNAP_CACHE  = _BACKEND_DIR / "snapshot_cache"
_SNAP_CACHE.mkdir(parents=True, exist_ok=True)

app.mount("/snapshots", StaticFiles(directory=str(_SNAP_CACHE)), name="snapshots")

executor = ThreadPoolExecutor(max_workers=3)


class VideoRequest(BaseModel):
    url: str


@app.get("/")
def root():
    return {
        "status": "online",
        "service": "AI Lecture Analyzer Backend",
        "version": "2.0.0",
        "features": [
            "Dual Transcription (YouTube Captions + Whisper STT)",
            "spaCy NLP Concept Extraction & Named Entity Recognition",
            "NetworkX Dynamic Knowledge Graph",
            "SQLite Historical Lecture Database",
            "Meaningful Snapshot Extraction (edge-retention detector)",
        ]
    }


@app.get("/system/status")
def system_status():
    """System diagnostics endpoint to verify all analytical engines."""
    diagnostics = {
        "youtube_transcript_api": True,
        "whisper_installed": False,
        "spacy_installed": False,
        "networkx_installed": False,
        "opencv_installed": False,
        "groq_api_configured": bool(os.environ.get("GROQ_API_KEY", "").strip()),
        "database_connected": True,
    }

    try:
        import whisper
        diagnostics["whisper_installed"] = True
    except Exception:
        pass

    try:
        import spacy
        diagnostics["spacy_installed"] = True
    except Exception:
        pass

    try:
        import networkx
        diagnostics["networkx_installed"] = True
    except Exception:
        pass

    try:
        import cv2
        diagnostics["opencv_installed"] = True
    except Exception:
        pass

    return diagnostics


@app.get("/lectures")
def get_lectures(q: Optional[str] = Query(default=None, description="Search query")):
    """Fetch stored lecture records with optional search filter."""
    return {"lectures": list_lectures(query=q)}


@app.get("/lectures/{lecture_id}")
def get_single_lecture(lecture_id: int):
    """Retrieve full notes and knowledge graph for a previously analyzed lecture."""
    lecture = get_lecture(lecture_id)
    if not lecture:
        raise HTTPException(status_code=404, detail="Lecture not found")
    return lecture


@app.delete("/lectures/{lecture_id}")
def remove_lecture(lecture_id: int):
    """Delete a saved lecture from the SQLite database."""
    success = delete_lecture(lecture_id)
    if not success:
        raise HTTPException(status_code=404, detail="Lecture not found")
    return {"deleted": True, "id": lecture_id}


def run_pipeline(url: str) -> dict:
    """Synchronous worker executed in ThreadPool."""
    # Step 1: Transcription (Dual mode: Captions or Whisper)
    transcription_result = get_lecture_transcript(url)
    transcript_text  = transcription_result["transcript"]
    transcript_segs  = transcription_result.get("segments", [])   # list of {start,end,text}
    video_title      = transcription_result.get("title", "Lecture")
    source_method    = transcription_result.get("source", "captions")

    video_id = extract_video_id(url)

    # Step 2: Structured Note Generation (LLM or local spaCy)
    note_data = generate_structured_notes(transcript_text, video_title)

    # Step 3: Knowledge Graph Construction with NetworkX
    concepts    = note_data.get("concepts", [])
    graph_edges = note_data.get("graph_edges", [])
    graph_payload = build_knowledge_graph(concepts, graph_edges)
    concepts_list = [c["name"] for c in concepts]

    sections = note_data.get("sections", [])

    # Step 4: Extract meaningful snapshots and inject into sections
    try:
        sections = extract_snapshots_for_sections(
            video_id=video_id,
            video_url=url,
            sections=sections,
            transcript=transcript_segs,
            base_cache_dir=str(_BACKEND_DIR),
            max_figs=15,
        )
    except Exception as snap_err:
        # Never let snapshot errors kill the whole pipeline
        print(f"[Snapshots] WARNING: snapshot extraction failed: {snap_err}")

    payload = {
        "url": url,
        "title": note_data.get("title", video_title),
        "summary": note_data.get("summary", ""),
        "takeaways": note_data.get("takeaways", []),
        "sections": sections,
        "notes": note_data.get("notes_formatted", ""),
        "concepts": concepts_list,
        "concepts_detail": concepts,
        "graph": graph_payload,
        "flashcards": note_data.get("flashcards", []),
        "source": f"{source_method}+{note_data.get('engine', 'nlp')}",
        "transcript_length": len(transcript_text),
    }

    # Step 5: Persist into SQLite
    saved_record = save_lecture(url, payload)
    payload["id"] = saved_record["id"]
    payload["created_at"] = saved_record["created_at"]
    return payload


@app.post("/analyze")
async def analyze_video(data: VideoRequest):
    """Analyze a YouTube URL and return structured notes, concepts, knowledge graph and snapshots."""
    clean_url = data.url.strip()
    if not clean_url:
        raise HTTPException(status_code=400, detail="YouTube URL is required.")

    video_id = extract_video_id(clean_url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL format.")

    print(f"\n[API] Received request for: {clean_url} (ID: {video_id})")
    loop = asyncio.get_running_loop()

    try:
        # 300s timeout — snapshots add ~4 min to a 15-min video
        result = await asyncio.wait_for(
            loop.run_in_executor(executor, run_pipeline, clean_url),
            timeout=300.0,
        )
        print(f"[API] Successfully processed video {video_id}. Saved with ID {result.get('id')}")
        return result
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Analysis timed out. The lecture may be very long.")
    except Exception as e:
        print(f"[API] Error processing video {clean_url}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/transcribe")
async def transcribe_only(data: VideoRequest):
    """Transcribe a YouTube video without building full notes and knowledge graph."""
    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(executor, get_lecture_transcript, data.url)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
