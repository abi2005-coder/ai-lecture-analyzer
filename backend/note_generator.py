import os
import re
import json
from typing import Dict, Any, List
from concept_extractor import extract_concepts_spacy, get_nlp

def generate_notes_with_llm(transcript: str, video_title: str) -> Dict[str, Any]:
    """Uses Groq Llama 3.3 for high-fidelity structured educational notes."""
    from groq import Groq
    
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set.")

    client = Groq(api_key=api_key)
    trimmed = transcript[:7000]

    prompt = f"""You are an elite academic tutor. Transform this raw lecture transcript into well-organized educational study material.

Video Reference: {video_title}
TRANSCRIPT:
{trimmed}

Return ONLY valid JSON matching this exact structure:
{{
  "title": "Clear concise lecture title",
  "summary": "2-3 sentences explaining the overarching objective and core concepts taught.",
  "takeaways": [
    "Key Takeaway 1",
    "Key Takeaway 2",
    "Key Takeaway 3"
  ],
  "sections": [
    {{
      "heading": "Section Title",
      "emoji": "📌",
      "points": [
        "In-depth educational point explaining how the concept works.",
        "Crucial insight, formula, or algorithmic principle."
      ]
    }}
  ],
  "concepts": [
    {{
      "name": "Exact Technical Term",
      "type": "Algorithm",
      "description": "Clear one-sentence definition explaining its role.",
      "importance": 9
    }}
  ],
  "graph_edges": [
    {{
      "source": "Exact Concept A",
      "target": "Exact Concept B",
      "relationship": "uses"
    }}
  ],
  "flashcards": [
    {{
      "question": "Clear conceptual question about the lecture?",
      "answer": "Concise, definitive answer."
    }}
  ]
}}

STRICT GUIDELINES:
- Provide 4 distinct logical sections with 3-4 clear bullet points each.
- Provide 8-12 technical concepts. Types must be one of: Algorithm, Data Structure, Complexity, Technique, Tool, Theory, Person, Topic.
- In graph_edges, source and target must EXACTLY match names in the concepts list. Relationship must be a short active verb ('uses', 'requires', 'implements', 'solves', 'extends', 'compares to', 'optimizes').
- Provide 3-4 high-value flashcard question/answers for revision.
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": "You are an expert educational lecturer and system ontologist. Output valid JSON only, without markdown code fences or conversational text."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.25,
        max_tokens=3500,
    )

    raw = response.choices[0].message.content.strip()
    if "```" in raw:
        raw = re.sub(r"```[a-z]*\n?", "", raw)
        raw = raw.replace("```", "").strip()

    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start != -1 and end > start:
        raw = raw[start:end]

    return json.loads(raw)


def generate_notes_local_nlp(transcript: str, video_title: str) -> Dict[str, Any]:
    """
    Local NLP Fallback Engine: Uses spaCy sentence parsing, entity scoring,
    and keyphrase extraction to build rich structured notes without external APIs.
    """
    nlp = get_nlp()
    doc = nlp(transcript[:40000])

    sentences = [s.text.strip().replace("\n", " ") for s in doc.sents if len(s.text.strip()) > 35]
    if not sentences:
        sentences = [transcript[:300]]

    # 1. Title & Summary
    title = video_title if video_title and "Lecture (" not in video_title else "Comprehensive Lecture Analysis"
    summary_sentences = sentences[:3] if len(sentences) >= 3 else sentences
    summary = " ".join(summary_sentences)

    # 2. Extract concepts & edges using spaCy
    concepts, edges = extract_concepts_spacy(transcript, max_concepts=10)

    # 3. Create Takeaways from high-importance concept sentences
    takeaways = []
    for c in concepts[:4]:
        takeaways.append(f"{c['name']} ({c['type']}): {c['description']}")

    # 4. Group content into structured educational sections
    chunk_size = max(1, len(sentences) // 4)
    section_emojis = ["💡", "⚙️", "🔍", "🚀", "📊"]
    section_titles = [
        "Foundational Principles & Context",
        "Core Mechanics & Methodology",
        "Key Algorithms & Structural Dynamics",
        "Practical Applications & Performance"
    ]
    
    sections = []
    for i in range(min(4, len(section_titles))):
        s_chunk = sentences[i * chunk_size : (i + 1) * chunk_size]
        if not s_chunk:
            s_chunk = sentences[-2:] if len(sentences) >= 2 else sentences
        
        # Pick 3-4 most informative sentences in chunk
        points = []
        for sent in s_chunk:
            if any(c["name"].lower() in sent.lower() for c in concepts):
                clean_point = sent.strip()
                if len(clean_point) > 160:
                    clean_point = clean_point[:157] + "..."
                if clean_point not in points:
                    points.append(clean_point)
            if len(points) >= 3:
                break
        
        if not points:
            points = [s[:140] for s in s_chunk[:3]]

        sections.append({
            "heading": section_titles[i],
            "emoji": section_emojis[i % len(section_emojis)],
            "points": points
        })

    # 5. Generate revision flashcards from top concepts
    flashcards = []
    for c in concepts[:4]:
        flashcards.append({
            "question": f"What is the significance of {c['name']} in this topic?",
            "answer": c["description"]
        })

    return {
        "title": title,
        "summary": summary,
        "takeaways": takeaways,
        "sections": sections,
        "concepts": concepts,
        "graph_edges": edges,
        "flashcards": flashcards,
    }


def format_markdown_notes(data: Dict[str, Any]) -> str:
    """Formats structured note data into clean, downloadable Markdown/Text."""
    lines = []
    lines.append(f"# {data.get('title', 'Lecture Notes')}\n")
    
    if data.get("summary"):
        lines.append("## 📌 Executive Overview")
        lines.append(f"{data['summary']}\n")

    if data.get("takeaways"):
        lines.append("## 🎯 Key Takeaways")
        for item in data["takeaways"]:
            lines.append(f"- {item}")
        lines.append("")

    for sec in data.get("sections", []):
        emoji = sec.get("emoji", "•")
        heading = sec.get("heading", "Topic")
        lines.append(f"## {emoji} {heading}")
        for pt in sec.get("points", []):
            lines.append(f"  * {pt}")
        lines.append("")

    if data.get("concepts"):
        lines.append("## 🧠 Core Conceptual Ontology")
        for c in data["concepts"]:
            lines.append(f"- **{c['name']}** (`{c.get('type', 'Topic')}`): {c.get('description', '')}")
        lines.append("")

    if data.get("flashcards"):
        lines.append("## 📝 Revision Flashcards")
        for i, card in enumerate(data["flashcards"], 1):
            lines.append(f"{i}. **Q:** {card['question']}")
            lines.append(f"   **A:** {card['answer']}")
        lines.append("")

    return "\n".join(lines)


def generate_structured_notes(transcript: str, video_title: str) -> Dict[str, Any]:
    """
    Orchestrates note generation:
    Attempts LLM first (if GROQ_API_KEY is present); seamlessly falls back to local spaCy engine.
    """
    has_groq = bool(os.environ.get("GROQ_API_KEY", "").strip())
    
    if has_groq:
        try:
            print("[NoteGenerator] Generating with Llama 3.3 via Groq...")
            result = generate_notes_with_llm(transcript, video_title)
            result["engine"] = "llama3.3_groq"
            result["notes_formatted"] = format_markdown_notes(result)
            return result
        except Exception as e:
            print(f"[NoteGenerator] LLM generation failed ({e}). Falling back to local spaCy engine...")

    # Local NLP Fallback
    print("[NoteGenerator] Generating with local spaCy NLP engine...")
    result = generate_notes_local_nlp(transcript, video_title)
    result["engine"] = "spacy_local_nlp"
    result["notes_formatted"] = format_markdown_notes(result)
    return result
