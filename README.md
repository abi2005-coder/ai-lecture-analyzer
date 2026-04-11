<div align="center">

# 🎓 AI Lecture Analyzer

**Transform any YouTube lecture into structured notes, key concepts & a knowledge graph — instantly.**

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://reactjs.org)
[![Whisper](https://img.shields.io/badge/OpenAI-Whisper-412991?style=for-the-badge&logo=openai&logoColor=white)](https://github.com/openai/whisper)
[![spaCy](https://img.shields.io/badge/spaCy-NLP-09A3D5?style=for-the-badge)](https://spacy.io)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

*A PBL Project — B.Tech CSE, Manipal University Jaipur (Jan–May 2026)*

[Features](#-features) • [Demo](#-screenshots) • [Architecture](#-architecture) • [Setup](#-getting-started) • [How It Works](#-how-it-works) • [Roadmap](#-roadmap)

</div>

---

## 📌 Overview

Online lecture videos are a goldmine of knowledge — but rewatching hours of content for revision is inefficient. **AI Lecture Analyzer** solves this by automatically processing any YouTube educational video and converting it into structured, digestible learning material.

Paste a YouTube URL → get back organized bullet-point notes, extracted key concepts, and a knowledge graph of how those concepts relate — all in real time.

> Built with a **FastAPI** backend + **React** frontend, powered by **Whisper** (speech-to-text), **spaCy** (NLP), and **NetworkX** (graph construction).

---

## ✨ Features

| Feature | Description |
|---|---|
| 📝 **Smart Note Generation** | Converts raw lecture transcripts into clean, structured bullet-point notes |
| 🎙️ **Dual Transcription Mode** | Fast path via YouTube Transcript API; fallback to OpenAI Whisper for videos without captions |
| 🧠 **Concept Extraction** | NLP-powered identification of key entities and topics using spaCy |
| 🕸️ **Knowledge Graph** | Builds a node-edge graph of concept relationships using NetworkX |
| ⬇️ **Download Notes** | Export generated notes for offline study |
| ⚡ **Stateless & Real-time** | No database overhead — every request processed fresh, results returned instantly |
| 🖥️ **Clean UI** | React + Tailwind CSS dashboard with sidebar navigation |

---

## 📸 Screenshots

### Input — Paste any YouTube lecture URL

![Input Form](docs/ui_input.png)

### Output — Structured notes generated from the lecture

![Output Dashboard](docs/ui_output.png)

---

## 🏗️ Architecture

### System Flowchart

The system follows a smart dual-path approach — using captions when available for speed, falling back to Whisper transcription when not.

![System Flowchart](docs/flowchart.png)

### Data Flow — Level 0 (Context Diagram)

![DFD Level 0](docs/dfd_level0.png)

### Data Flow — Level 1 (Process Breakdown)

Six discrete processing stages from URL input to structured output:

![DFD Level 1](docs/dfd_level1.png)

| Stage | Process | Description |
|---|---|---|
| P1 | Video Input Processing | Validate & route the YouTube URL |
| P2 | Caption Extraction / Audio | YouTube Transcript API (fast) or yt-dlp download |
| P3 | Speech-to-Text | Whisper model transcription (fallback path) |
| P4 | Note Generation | Organise raw text into structured bullet points |
| P5 | Concept Extraction | spaCy NLP — identify entities & relationships |
| P6 | Knowledge Graph | NetworkX — build node-edge conceptual graph |

---

## 🛠️ Tech Stack

### Backend
- **Python 3.x** — core language
- **FastAPI** — REST API framework
- **OpenAI Whisper** — speech-to-text transcription
- **YouTube Transcript API** — fast caption extraction
- **yt-dlp** — audio download for videos without captions
- **spaCy** — NLP: named entity recognition & relationship extraction
- **NetworkX** — knowledge graph construction

### Frontend
- **React.js** — component-based UI
- **Tailwind CSS** — responsive styling

### Dev Tools
- **Git / GitHub** — version control
- **Visual Studio Code** — development environment
- **Postman / FastAPI Docs** — API testing

---

## 💻 Getting Started

### Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.8 or higher |
| Node.js | 16 or higher |
| RAM | Minimum 8 GB (Whisper model) |
| Storage | ~10 GB free |
| Internet | Required for YouTube API & video download |

### 1. Clone the Repository

```bash
git clone https://github.com/abi2005-coder/ai-lecture-analyzer.git
cd ai-lecture-analyzer
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy language model
python -m spacy download en_core_web_sm

# Start the FastAPI server
uvicorn main:app --reload
```

Backend will be live at `http://localhost:8000`
API docs available at `http://localhost:8000/docs`

### 3. Frontend Setup

```bash
cd ai-lecture-ui

# Install dependencies
npm install

# Start the React dev server
npm start
```

Frontend will open at `http://localhost:3000`

### 4. Usage

1. Open `http://localhost:3000` in your browser
2. Paste a YouTube lecture URL into the input field
3. Click **"Analyze Lecture"**
4. View your structured notes, extracted concepts, and graph data
5. Download the notes for offline use

---

## ⚙️ How It Works

```
User pastes YouTube URL
        │
        ▼
┌─────────────────────────────┐
│   YouTube Transcript API    │  ──── Captions available? ──── YES ──▶ Use directly (fast path)
└─────────────────────────────┘
        │ NO
        ▼
┌─────────────────────────────┐
│   yt-dlp  →  Whisper STT   │  ──── Download audio → transcribe
└─────────────────────────────┘
        │
        ▼
┌─────────────────────────────┐
│   Structured Note Gen       │  ──── Clean, bullet-point notes
└─────────────────────────────┘
        │
        ▼
┌─────────────────────────────┐
│   spaCy NLP Processing      │  ──── Key concepts + relationships
└─────────────────────────────┘
        │
        ▼
┌─────────────────────────────┐
│   NetworkX Knowledge Graph  │  ──── Concept nodes + edges
└─────────────────────────────┘
        │
        ▼
   React UI Dashboard
```

---

## 🗂️ Project Structure

```
ai-lecture-analyzer/
├── backend/
│   ├── main.py               # FastAPI app & API routes
│   ├── transcriber.py        # YouTube Transcript API + Whisper fallback
│   ├── note_generator.py     # Text → structured notes
│   ├── concept_extractor.py  # spaCy NLP processing
│   ├── graph_builder.py      # NetworkX knowledge graph
│   └── requirements.txt
│
├── ai-lecture-ui/
│   ├── src/
│   │   ├── components/       # React UI components
│   │   ├── pages/            # Dashboard, NewLecture, LearningGraph
│   │   └── App.jsx
│   └── package.json
│
└── docs/                     # Screenshots & diagrams for README
```

---

## 🚀 Roadmap

- [x] YouTube caption extraction (fast path)
- [x] Whisper speech-to-text fallback
- [x] Structured note generation
- [x] NLP-based concept extraction
- [x] Knowledge graph construction (backend)
- [x] React dashboard with download option
- [ ] **Knowledge graph visualization** in the UI (D3.js / Cytoscape)
- [ ] **Multimodal processing** — analyze slides & diagrams using vision-language models
- [ ] **Q&A system** — ask questions about the lecture content
- [ ] **Database integration** — MongoDB/Neo4j for lecture history & cross-lecture analysis
- [ ] **User authentication** — personal lecture libraries

---

## 📚 References

1. Radford, A., et al. (2023). *Robust Speech Recognition via Large-Scale Weak Supervision.* — OpenAI Whisper
2. Vaswani, A., et al. (2017). *Attention Is All You Need.* — NeurIPS
3. Devlin, J., et al. (2019). *BERT: Pre-training of Deep Bidirectional Transformers.* — NAACL
4. Bird, S., Klein, E., Loper, E. (2009). *Natural Language Processing with Python.* — O'Reilly
5. [NetworkX Documentation](https://networkx.org)
6. [YouTube Transcript API](https://pypi.org/project/youtube-transcript-api)

---

## 👤 Author

**Abishri V K**
B.Tech CSE — Manipal University Jaipur (2024–2028)

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat&logo=linkedin)](https://www.linkedin.com/in/abishri-v-k-199bb6333)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat&logo=github)](https://github.com/abi2005-coder)

*Guided by Dr. Jeyakrishnan V, Department of CSE, Manipal University Jaipur*

---

<div align="center">
⭐ If this project helped you, consider giving it a star!
</div>
