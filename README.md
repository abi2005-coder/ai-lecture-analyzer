# AI Lecture Analyzer

Turns a YouTube lecture into **detailed study notes with the lecture's own diagrams attached**.
Paste a lecture URL and get a summary, key takeaways, section-wise notes, key terms, flashcards,
a concept knowledge graph, and the important slides / whiteboard diagrams placed next to the
notes they belong to.

## How it works

```
YouTube URL
   |
   +--> Transcript         best English caption track (falls back to speech-to-text if captions are too short)
   |        |
   |        +--> Notes     transcript split into ~3-minute chunks -> LLM (Groq) writes detailed notes per chunk
   |        |              + overall summary, takeaways, flashcards   (offline spaCy engine is the fallback)
   |        +--> Concepts  spaCy concept extraction -> NetworkX knowledge graph
   |
   +--> Snapshots          video downloaded -> OpenCV finds the COMPLETED slide/diagram of each content episode
            |
            +--> each snapshot is attached to the note section whose time window contains it
                                  |
                                  v
                    SQLite archive  +  React web app
```

Key ideas
* **Chunked notes.** The whole lecture is covered, not just the start; each chunk is summarised separately and in parallel.
* **Time alignment.** Caption timestamps give every note section a time window, so snapshots appear beside the part of the lecture they illustrate.
* **Snapshot detection.** About 1 frame per second is analysed; a frame counts when the picture has stopped moving, and the last stable frame of every content episode (the finished diagram, not the half-drawn one) is kept.
* **Safe fallbacks.** No usable captions -> speech-to-text. LLM unavailable or failing -> offline spaCy notes. Snapshot step failing -> notes are still returned.

## Project structure

```
backend/                FastAPI server
  main.py               API routes and the analysis pipeline
  transcriber.py        captions (best track) / speech-to-text, keeps timestamps
  note_generator.py     chunked Groq notes + offline spaCy fallback
  concept_extractor.py  concepts and relations (spaCy)
  graph_builder.py      NetworkX knowledge graph
  snapshot_extractor.py video download, snapshot detection, alignment with notes
  database.py           SQLite archive (lectures.db, created on first run)
ai-lecture-ui/          React + Vite + Tailwind web app
  src/components/NotesView.jsx   notes with snapshots beside each section
```

## Setup

Requirements: Python 3.13, Node.js, ffmpeg (on PATH), a Groq API key.

Backend (PowerShell):
```powershell
cd backend
python -m venv .venv          # or reuse an existing environment
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
$env:GROQ_API_KEY="your_key_here"      # must be set in the same window that starts the server
uvicorn main:app --reload
```

Frontend:
```powershell
cd ai-lecture-ui
npm install
npm run dev
```
Open the address Vite prints (usually http://localhost:5173). The frontend expects the backend at
`http://127.0.0.1:8000`; change `API_BASE` in `NotesView.jsx` or set `VITE_API_URL` if yours differs.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/system/status` | which components are installed / configured |
| POST | `/analyze` | `{ "url": "<youtube url>" }` -> notes, concepts, graph, flashcards, snapshots |
| POST | `/transcribe` | transcript only |
| GET | `/lectures` | list saved lectures |
| GET | `/lectures/{id}` | one saved lecture |
| DELETE | `/lectures/{id}` | delete a saved lecture |
| GET | `/snapshots/{video_id}/fig_NN.jpg` | snapshot images |

Interactive docs: http://127.0.0.1:8000/docs

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | none | enables the LLM notes; without it the offline engine is used |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | model id; if unavailable on the account the code picks the largest chat model it can see |
| `GROQ_PARALLEL` | `3` | chunk requests sent at the same time (lower it if you hit rate limits) |
| `WHISPER_MODEL` | `base` | speech-to-text model for the fallback path |
| `SNAP_MAX_HEIGHT` | `720` | maximum video height downloaded for snapshots |
| `SNAP_KEEP_VIDEO` | `0` | set to `1` to keep the downloaded video after extraction |

## Known limitations

* Relations in the knowledge graph come from simple heuristics and can be inaccurate; concept descriptions for a few concepts may still be transcript fragments.
* Snapshot detection is tuned for whiteboard / slide lectures; talking-head videos give few or no snapshots.
* The first analysis of a video downloads it, so it is slower; repeating the same video reuses the saved snapshots.
* The notes depend on caption quality; auto-generated captions without punctuation work but are noisier.
* Running Groq on a free tier is subject to its rate limits; failed chunks fall back to the offline engine.
