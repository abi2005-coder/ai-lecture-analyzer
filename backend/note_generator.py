"""
note_generator.py  (v3 - offline detailed notes engine)

No LLM and no API key. Everything runs locally with spaCy + TF-IDF scoring.

What changed compared to the old version
  * The WHOLE transcript is used (the old Groq path only saw the first 7000 chars,
    the old local path picked 4 sentences for the summary).
  * The lecture is split into topic sections (TextTiling-style: boundaries are
    placed where the vocabulary changes), then every section gets its own detailed
    notes with even coverage from start to end of that section.
  * Output is still the same dict shape as before, so main.py / database.py /
    graph_builder.py / frontend keep working. Two EXTRA keys are added per
    section ("overview", "key_terms"); anything that ignores them is unaffected.

Tuning knobs are the constants right below.
"""
import re
import time
from collections import Counter
from math import log, sqrt
from typing import Dict, Any, List

try:
    from . import concept_extractor as _ce
    from .concept_extractor import extract_concepts_spacy, get_nlp
except ImportError:  # running as `uvicorn main:app` inside the backend folder
    import concept_extractor as _ce
    from concept_extractor import extract_concepts_spacy, get_nlp

try:
    from spacy.lang.en.stop_words import STOP_WORDS as _SPACY_STOP
except Exception:  # pragma: no cover
    _SPACY_STOP = set()

# --------------------------------------------------------------------------- #
# Tuning knobs
# --------------------------------------------------------------------------- #
WORDS_PER_MINUTE = 150      # speaking speed used to estimate lecture length
MINUTES_PER_SECTION = 2.3   # target topic-section length
MIN_SECTIONS, MAX_SECTIONS = 3, 10
KEEP_RATIO = 0.35           # share of each section's sentences kept in the notes
MIN_POINTS, MAX_POINTS = 4, 12
MAX_SENTENCE_WORDS = 36     # longer caption "sentences" are split
MAX_TEXT_CHARS = 120_000

_EXTRA_STOP = {
    "going", "gonna", "just", "like", "okay", "ok", "right", "yeah", "know", "let",
    "lets", "say", "said", "thing", "things", "want", "need", "really", "actually",
    "basically", "video", "lecture", "today", "next", "now", "will", "can", "also",
    "one", "two", "get", "got", "see", "look", "make", "use", "used", "using",
}
STOP = set(_SPACY_STOP) | _EXTRA_STOP

_ACRONYMS = {
    "osi", "tcp", "udp", "ip", "http", "https", "ftp", "smtp", "dns", "dhcp", "lan",
    "wan", "mac", "vlan", "ssl", "tls", "ssh", "arp", "icmp", "nat", "usb",
    "cpu", "ram", "api", "url", "html", "pdu", "nic", "lte", "gsm", "vpn", "isp",
    "ieee", "iso", "crc", "sql", "ai", "ml", "os", "ipv4", "ipv6", "wifi", "pop3",
    "imap", "snmp", "bgp", "ospf", "bgp", "tcp/ip", "gui", "cli", "ui", "ux",
}

_DEF_CUE = re.compile(
    r"\b(is|are|means|refers? to|called|known as|stands? for|defined as|responsible for|"
    r"used to|used for|allows?|enables?|provides?|ensures?|helps?|responsible)\b", re.I)
_TEACH_CUE = re.compile(
    r"\b(for example|for instance|because|so that|which means|in other words|"
    r"important|remember|note that|first|second|third|finally|step|difference|"
    r"advantage|disadvantage|purpose|function|works?)\b", re.I)
_JUNK = re.compile(
    r"subscribe|like and share|my channel|this channel|hit the bell|comment below|"
    r"thank you for watching|thanks for watching|welcome (back )?to|hello (everyone|guys)|"
    r"hi guys|in this video|in today'?s video|see you (in|next)|next video|"
    r"previous video|watch the|playlist|link in the description", re.I)
_CHATTER = re.compile(
    r"\b(let me|let'?s (see|start|begin|get started|move)|we will see|i will show you|"
    r"i'?ll show you|you can see here|as you can see)\b", re.I)

_EMOJIS = ["📘", "🔌", "🧩", "🛰️", "🔐", "🌐", "⚙️", "📊", "🧠", "🚀"]


_NLP = None


def _load_nlp():
    """Load spaCy once. (concept_extractor.get_nlp() has a scoping bug that makes it
    run a pip download on every server start, so we load the model ourselves and
    hand it to concept_extractor.)"""
    global _NLP
    if _NLP is None:
        try:
            import spacy
            _NLP = spacy.load("en_core_web_sm")
        except Exception:
            _NLP = get_nlp()  # last resort: let concept_extractor download it
        if getattr(_ce, "_nlp", None) is None:
            _ce._nlp = _NLP
    return _NLP


_NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "first", "second", "third", "thing", "things", "way", "lot", "time"}

_GENERIC = _NUMBER_WORDS | {
    "media", "data", "network", "computer", "computers", "device", "devices", "information",
    "communication", "system", "example", "case", "form", "order", "number", "user", "users",
    "layer", "layers", "model", "part", "process",
}


def _fix_name(name: str) -> str:
    return " ".join(w.upper() if w.lower() in _ACRONYMS else w for w in name.split())


def _clean_concepts(concepts: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
    """Drop generic words ("One", "Media"), fix acronym casing (Tcp -> TCP) and the
    'Person' type that spaCy NER gives to things like 'Session Layer'; keep edges consistent."""
    rename: Dict[str, str] = {}
    out, seen = [], set()
    for c in concepts:
        nm = c["name"].strip()
        if len(nm) < 2 or nm.lower() in _GENERIC:
            continue
        new = _fix_name(nm)
        if new in seen:
            continue
        seen.add(new)
        rename[c["name"]] = new
        c = dict(c)
        c["name"] = new
        if c.get("type") == "Person":
            c["type"] = "Layer" if new.lower().endswith("layer") else "Concept"
        out.append(c)
    new_edges = []
    for e in edges:
        a, b = rename.get(e.get("source")), rename.get(e.get("target"))
        if a and b and a != b:
            e = dict(e)
            e["source"], e["target"] = a, b
            new_edges.append(e)
    return out, new_edges


# --------------------------------------------------------------------------- #
# Text preparation
# --------------------------------------------------------------------------- #
def _clean_transcript(text: str) -> str:
    # broken characters from badly encoded caption files: "user\ufffds" -> "user's"
    text = re.sub(r"(?<=[A-Za-z])\ufffd(?=[A-Za-z])", "'", text)
    text = text.replace("\ufffd", " ")
    text = re.sub(r"\[(?:music|applause|laughter|noise|silence)[^\]]*\]", " ", text, flags=re.I)
    text = re.sub(r"[♪♫]+", " ", text)
    text = re.sub(r">>+", " ", text)
    text = re.sub(r"\b(?:um+|uh+|uhm+|erm+|hmm+)\b[,.]?", " ", text, flags=re.I)
    text = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", text, flags=re.I)  # stutters: "the the"
    return re.sub(r"\s+", " ", text).strip()


def _split_long(sentence: str, max_words: int = MAX_SENTENCE_WORDS) -> List[str]:
    """Auto-captions often have no punctuation -> split very long runs."""
    words = sentence.split()
    if len(words) <= max_words:
        return [sentence]
    cues = {"and", "so", "but", "because", "which", "then", "now", "next", "also", "when", "if"}
    cut = None
    for i in range(12, min(max_words - 4, len(words) - 6)):
        if words[i].lower().strip(",") in cues:
            cut = i
            break
    if cut is None:
        cut = max(12, min(max_words - 6, len(words) // 2))
    head, tail = words[:cut], words[cut:]
    if len(tail) > 6 and tail[0].lower().strip(",") in {"and", "so", "but", "then"}:
        tail = tail[1:]
    return _split_long(" ".join(head), max_words) + _split_long(" ".join(tail), max_words)


def _tidy(sentence: str) -> str:
    s = re.sub(r"\s+", " ", sentence).strip(" ,;-")
    s = re.sub(r"^(?:and|so|but|okay|ok|now|alright|well|then|right)\b[, ]+", "", s, flags=re.I)
    s = re.sub(r"\bi\b", "I", s)
    s = re.sub(r"\bi'(m|ll|ve|d)\b", r"I'\1", s)

    def _up(m):
        w = m.group(0)
        return w.upper() if w.lower() in _ACRONYMS else w

    s = re.sub(r"\b[A-Za-z0-9/]+\b", _up, s)
    if s:
        s = s[0].upper() + s[1:]
    if s and s[-1] not in ".!?":
        s += "."
    return s


def _stem(w: str) -> str:
    for suf in ("ings", "ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def _tokens(sentence: str) -> List[str]:
    return [_stem(w) for w in re.findall(r"[a-z][a-z0-9']{2,}", sentence.lower()) if w not in STOP]


def _split_sentences(text: str, nlp) -> List[str]:
    doc = nlp(text[:MAX_TEXT_CHARS])
    out: List[str] = []
    for sent in doc.sents:
        s = sent.text.strip()
        if len(s.split()) < 5:
            continue
        out.extend(_split_long(s))
    tidy = [_tidy(s) for s in out]
    return [s for s in tidy if len(s.split()) >= 6]


# --------------------------------------------------------------------------- #
# Topic segmentation (TextTiling style)
# --------------------------------------------------------------------------- #
def _cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = sqrt(sum(v * v for v in a.values()))
    nb = sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _segment(sent_tokens: List[List[str]], n_sections: int) -> List[int]:
    """Return boundary indices [0, b1, b2, ..., n]."""
    n = len(sent_tokens)
    if n_sections <= 1 or n < 12:
        return [0, n]
    n_sections = min(n_sections, max(1, n // 6))
    k = max(3, min(8, n // (n_sections * 3)))
    min_len = max(5, n // (n_sections * 2))

    def bag(lo, hi):
        c: Counter = Counter()
        for t in sent_tokens[lo:hi]:
            c.update(t)
        return c

    sim = {g: _cosine(bag(g - k, g), bag(g, g + k)) for g in range(k, n - k + 1)}
    sm = {}
    for g in sim:
        vals = [sim[x] for x in (g - 1, g, g + 1) if x in sim]
        sm[g] = sum(vals) / len(vals)

    def depth(g):
        s = sm[g]
        lp, l = s, g
        while (l - 1) in sm and sm[l - 1] >= lp:
            l -= 1
            lp = sm[l]
        rp, r = s, g
        while (r + 1) in sm and sm[r + 1] >= rp:
            r += 1
            rp = sm[r]
        return (lp - s) + (rp - s)

    ranked = sorted(sm, key=depth, reverse=True)
    chosen: List[int] = []
    for g in ranked:
        if len(chosen) >= n_sections - 1:
            break
        if g < min_len or n - g < min_len:
            continue
        if all(abs(g - c) >= min_len for c in chosen):
            chosen.append(g)
    # flat text: top up with evenly spaced cuts
    if len(chosen) < n_sections - 1:
        for i in range(1, n_sections):
            g = round(i * n / n_sections)
            if all(abs(g - c) >= max(4, min_len // 2) for c in chosen) and 4 <= g <= n - 4:
                chosen.append(g)
            if len(chosen) >= n_sections - 1:
                break
    return [0] + sorted(chosen) + [n]


# --------------------------------------------------------------------------- #
# Scoring and selection
# --------------------------------------------------------------------------- #
def _word_in(text_lower: str, name_lower: str) -> bool:
    return re.search(r"\b" + re.escape(name_lower) + r"\b", text_lower) is not None


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _score_section(sents: List[str], toks: List[List[str]], idf: Dict[str, float],
                   concept_names: List[str]) -> List[float]:
    tf: Counter = Counter()
    for t in toks:
        tf.update(t)
    raw = []
    for s, t in zip(sents, toks):
        uniq = set(t)
        raw.append(sum(tf[w] * idf.get(w, 1.0) for w in uniq) / sqrt(len(t) + 4) if t else 0.0)
    top = max(raw) if raw and max(raw) > 0 else 1.0
    scores = []
    for s, r in zip(sents, raw):
        sc = r / top
        low = s.lower()
        words = len(s.split())
        if _DEF_CUE.search(s):
            sc += 0.35
        if _TEACH_CUE.search(s):
            sc += 0.15
        hits = sum(1 for c in concept_names if _word_in(low, c.lower()))
        sc += 0.12 * min(hits, 3)
        if words < 9:
            sc -= 0.25
        elif words > 45:
            sc -= 0.20
        elif 12 <= words <= 32:
            sc += 0.05
        if _JUNK.search(s):
            sc -= 2.0
        if _CHATTER.search(s):
            sc -= 0.3
        scores.append(sc)
    return scores


def _pick_points(sents: List[str], toks: List[List[str]], scores: List[float], n_pick: int) -> List[int]:
    """Pick n_pick sentence indices with even coverage (thirds) and no near-duplicates."""
    n = len(sents)
    n_pick = min(n_pick, n)
    thirds = [range(0, n // 3), range(n // 3, 2 * n // 3), range(2 * n // 3, n)]
    thirds = [t for t in thirds if len(t)]
    quota = [n_pick // len(thirds) + (1 if i < n_pick % len(thirds) else 0) for i in range(len(thirds))]
    chosen: List[int] = []
    for rng, q in zip(thirds, quota):
        for i in sorted(rng, key=lambda x: scores[x], reverse=True):
            if q <= 0:
                break
            if scores[i] < -0.5:
                continue
            tset = set(toks[i])
            if any(_jaccard(tset, set(toks[j])) > 0.55 for j in chosen):
                continue
            chosen.append(i)
            q -= 1
    return sorted(chosen)


def _best_definition(name: str, sents: List[str]) -> str:
    nl = name.lower()
    best, best_sc = "", -1.0
    for s in sents:
        if not _word_in(s.lower(), nl) or _JUNK.search(s):
            continue
        w = len(s.split())
        sc = (2.0 if _DEF_CUE.search(s) else 0.0) + (1.0 if 8 <= w <= 30 else 0.0) - abs(w - 20) / 40
        if sc > best_sc:
            best, best_sc = s, sc
    return best


def _make_flashcards(concepts: List[Dict[str, Any]], sents: List[str], limit: int = 10) -> List[Dict[str, str]]:
    cards = []
    for c in concepts[:limit]:
        ans = _best_definition(c["name"], sents)
        if not ans:
            continue
        if re.search(r"\b(used to|purpose|responsible|allows?|enables?|provides?)\b", ans, re.I):
            q = f"What is the purpose of {c['name']}?"
        elif re.search(r"\b(is|are|means|refers? to|called|known as)\b", ans, re.I):
            q = f"What is {c['name']}?"
        else:
            q = f"Explain {c['name']} as described in the lecture."
        cards.append({"question": q, "answer": ans})
    return cards


# --------------------------------------------------------------------------- #
# Main engine
# --------------------------------------------------------------------------- #
def generate_notes_local_nlp(transcript: str, video_title: str = "") -> Dict[str, Any]:
    t0 = time.time()
    nlp = _load_nlp()
    text = _clean_transcript(transcript)
    sents = _split_sentences(text, nlp)
    if not sents:
        return {"title": video_title or "Lecture", "summary": "The transcript was too short to analyse.",
                "takeaways": [], "sections": [], "concepts": [], "graph_edges": [], "flashcards": []}

    concepts, edges = extract_concepts_spacy(text, max_concepts=24)
    concepts, edges = _clean_concepts(concepts, edges)
    concept_names = [c["name"] for c in concepts]

    toks = [_tokens(s) for s in sents]
    n_sent = len(sents)
    df: Counter = Counter()
    for t in toks:
        df.update(set(t))
    idf = {w: log((n_sent + 1) / (c + 1)) + 1.0 for w, c in df.items()}

    total_words = sum(len(s.split()) for s in sents)
    est_minutes = total_words / WORDS_PER_MINUTE
    n_sections = max(MIN_SECTIONS, min(MAX_SECTIONS, round(est_minutes / MINUTES_PER_SECTION)))
    bounds = _segment(toks, n_sections)

    cum_words = [0]
    for s in sents:
        cum_words.append(cum_words[-1] + len(s.split()))

    sections: List[Dict[str, Any]] = []
    all_picks: List[tuple] = []          # (global_idx, score, section_idx)
    claimed: set = set()                 # concepts already used as key term / heading
    for si in range(len(bounds) - 1):
        lo, hi = bounds[si], bounds[si + 1]
        s_sents, s_toks = sents[lo:hi], toks[lo:hi]
        if not s_sents:
            continue
        scores = _score_section(s_sents, s_toks, idf, concept_names)
        n_pick = max(MIN_POINTS, min(MAX_POINTS, round(len(s_sents) * KEEP_RATIO)))
        picks = _pick_points(s_sents, s_toks, scores, n_pick)
        if not picks:
            picks = list(range(min(len(s_sents), MIN_POINTS)))
        for i in picks:
            all_picks.append((lo + i, scores[i], len(sections)))

        # heading from the most-mentioned concepts of this section
        sec_low = " ".join(s_sents).lower()
        counts = [(c, len(re.findall(r"\b" + re.escape(c["name"].lower()) + r"\b", sec_low))) for c in concepts]
        counts = [(c, n) for c, n in counts if n > 0]
        counts.sort(key=lambda x: (x[1], x[0].get("importance", 0)), reverse=True)
        names: List[str] = []
        for c, _ in counts:
            nm = c["name"]
            if any(nm.lower() in o.lower() or o.lower() in nm.lower() for o in names):
                continue
            names.append(nm)
            if len(names) == 2:
                break
        heading = " & ".join(names) if names else f"Part {len(sections) + 1}"

        # key terms first introduced in this section
        key_terms = []
        for c, _ in counts:
            if c["name"] in claimed or len(key_terms) >= 4:
                continue
            meaning = _best_definition(c["name"], s_sents)
            if meaning:
                key_terms.append({"term": c["name"], "meaning": meaning})
                claimed.add(c["name"])

        best_local = max(picks, key=lambda i: scores[i])
        sections.append({
            "heading": heading,
            "emoji": _EMOJIS[len(sections) % len(_EMOJIS)],
            "points": [s_sents[i] for i in picks],
            "overview": s_sents[best_local],
            "key_terms": key_terms,
            "section_index": len(sections),
            "chunk_start_ratio": round(cum_words[lo] / max(total_words, 1), 4),
            "chunk_end_ratio": round(cum_words[hi] / max(total_words, 1), 4),
        })

    # overall summary: best sentence(s) from every section, in lecture order
    target = max(6, min(12, round(len(sections) * 1.5)))
    first_of_section = {}
    for gi, sc, si in sorted(all_picks, key=lambda x: -x[1]):
        first_of_section.setdefault(si, (gi, sc, si))
    summary_idx = {v[0] for v in first_of_section.values()}
    for gi, sc, si in sorted(all_picks, key=lambda x: -x[1]):
        if len(summary_idx) >= target:
            break
        summary_idx.add(gi)
    summary = " ".join(sents[i] for i in sorted(summary_idx))

    # takeaways: strongest definition / explanation sentences with a concept in them
    cand = []
    for gi, sc, si in all_picks:
        s = sents[gi]
        if _DEF_CUE.search(s) and any(_word_in(s.lower(), n.lower()) for n in concept_names):
            cand.append((sc, gi))
    cand.sort(reverse=True)
    take_idx, take_sets = [], []
    for sc, gi in cand:
        ts = set(toks[gi])
        if any(_jaccard(ts, o) > 0.5 for o in take_sets):
            continue
        take_idx.append(gi)
        take_sets.append(ts)
        if len(take_idx) >= 8:
            break
    takeaways = [sents[i] for i in sorted(take_idx)]

    flashcards = _make_flashcards(concepts, sents)

    title = video_title if video_title and "Lecture (" not in video_title else "Comprehensive Lecture Analysis"
    print(f"[NoteGenerator] offline engine: {n_sent} sentences, {len(sections)} sections, "
          f"{sum(len(s['points']) for s in sections)} note points in {time.time() - t0:.1f}s")
    return {
        "title": title,
        "summary": summary,
        "takeaways": takeaways,
        "sections": sections,
        "concepts": concepts,
        "graph_edges": edges,
        "flashcards": flashcards,
    }



# --------------------------------------------------------------------------- #
# Groq path: chunked ("map-reduce") notes, with offline fallback at every step
# --------------------------------------------------------------------------- #
import os
from concurrent.futures import ThreadPoolExecutor
import threading

_MODEL_LOCK = threading.Lock()

GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
_MODEL = {"name": GROQ_MODEL}   # replaced automatically if Groq says the model is unavailable
_NOT_CHAT = re.compile(r"whisper|guard|tts|playai|orpheus|embed|vision|safeguard|compound|prompt", re.I)
CHUNK_WORDS = 450            # ~3 min of speech per chunk
GROQ_PARALLEL = int(os.environ.get("GROQ_PARALLEL", "3"))
GROQ_RETRIES = 3


_CHUNK_SYSTEM = (
    "You are an expert teacher turning part of a lecture transcript into study notes. "
    "The transcript comes from automatic captions: it may have no punctuation and may misspell "
    "technical terms - correct obvious mistakes using context. Write clear, accurate, "
    "self-contained notes so that a student who never watched the video learns everything "
    "taught in this part. Use ONLY information from the transcript (keep the speaker's examples, "
    "numbers and comparisons). Skip greetings, 'subscribe' requests and chit-chat."
)

_CHUNK_PROMPT = """This is part {i} of {n} of a lecture titled "{title}".

Reply in EXACTLY this format and nothing else:

HEADING: <short topic title, max 8 words>
SUMMARY: <one paragraph of 3-5 sentences explaining what this part teaches>
POINTS:
- <detailed point: 1-2 full sentences with the definition, how/why it works, an example, numbers or a comparison>
(write 7 to 10 points, in the order they were taught)
TERMS:
- <term>: <one-sentence definition>
(write 2 to 5 terms)

TRANSCRIPT PART:
{text}"""

_OVERVIEW_SYSTEM = (
    "You are an expert teacher. You will receive section-by-section notes of one lecture and must "
    "write the overall summary for students. Use only the given notes."
)

_OVERVIEW_PROMPT = """Lecture title: "{title}"

SECTION NOTES:
{notes}

Reply in EXACTLY this format and nothing else:

TITLE: <clear lecture title>
OVERVIEW: <two short paragraphs, 8-12 sentences in total, covering the whole lecture from start to end>
TAKEAWAYS:
- <key takeaway, one full sentence>
(6 to 8 takeaways)
FLASHCARDS:
Q: <question>
A: <answer in 1-2 sentences>
(8 flashcards)"""


def _groq_client():
    from groq import Groq
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set")
    return Groq(api_key=key)


def _auto_model(client, avoid: str):
    """Ask Groq which models this account can use and pick the largest chat model."""
    try:
        ids = [m.id for m in client.models.list().data]
    except Exception as e:
        print(f"[NoteGenerator] could not list Groq models: {type(e).__name__}: {str(e)[:100]}")
        return None
    print(f"[NoteGenerator] Groq models available to this account: {ids}")
    ids = [i for i in ids if i != avoid and not _NOT_CHAT.search(i)]

    def size(i: str) -> int:
        found = [int(x) for x in re.findall(r"(\d+)b", i.lower())]
        return max(found) if found else 0

    ids = [i for i in ids if 7 <= size(i) <= 130] or ids
    ids.sort(key=size, reverse=True)
    return ids[0] if ids else None


_NO_REASONING_PARAM = set()   # models that rejected reasoning_effort


def _retry_wait(msg: str, default: float) -> float:
    """Groq rate-limit errors say 'try again in 6.2s' / '250ms' / '1m5.2s'."""
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", msg)
    if not m:
        return default
    secs = float(m.group(2)) / (1000.0 if m.group(3) == "ms" else 1.0) + (int(m.group(1)) * 60 if m.group(1) else 0)
    return min(secs + 0.5, 25.0)


def _chat(client, system: str, user: str, max_tokens: int) -> str:
    last = None
    for attempt in range(1, GROQ_RETRIES + 1):
        used = _MODEL["name"]
        reasoning = "gpt-oss" in used.lower()
        kwargs: Dict[str, Any] = {}
        if reasoning:
            # reasoning tokens count against max_tokens, so leave room and keep thinking short
            max_tokens = max(max_tokens, 4000)
            if used not in _NO_REASONING_PARAM:
                kwargs["reasoning_effort"] = "low"
        try:
            r = client.chat.completions.create(
                model=used,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0.2,
                max_tokens=max_tokens,
                **kwargs,
            )
            text = r.choices[0].message.content or ""
            return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # some models add this
        except Exception as e:  # rate limit, timeout, network, unknown model ...
            last = e
            msg = str(e)
            print(f"[NoteGenerator] Groq call failed (attempt {attempt}/{GROQ_RETRIES}): "
                  f"{type(e).__name__}: {msg[:200]}")
            if kwargs and "reasoning" in msg.lower():
                _NO_REASONING_PARAM.add(used)       # retry without the parameter
                continue
            if "model_not_found" in msg or type(e).__name__ == "NotFoundError":
                with _MODEL_LOCK:
                    if _MODEL["name"] != used:      # another chunk already switched the model
                        continue
                    alt = _auto_model(client, used)
                    if alt:
                        print(f"[NoteGenerator] switching Groq model: {used} -> {alt}")
                        _MODEL["name"] = alt
                        continue
            if attempt < GROQ_RETRIES:
                time.sleep(_retry_wait(msg, 3.0 * attempt))
    raise last  # type: ignore[misc]


_TAGS = "HEADING|SUMMARY|POINTS|TERMS|TITLE|OVERVIEW|TAKEAWAYS|FLASHCARDS"


def _normalize(raw: str) -> str:
    """Models sometimes bold the labels (**POINTS:**) or add markdown headers."""
    raw = re.sub(rf"(?m)^[ \t]*[*_#]*[ \t]*({_TAGS})[ \t]*[*_]*[ \t]*:[ \t]*[*_]*[ \t]*", r"\1: ", raw)
    raw = re.sub(r"(?m)^[ \t]*[*_#-]*[ \t]*([QA])[ \t]*[*_]*[ \t]*:[ \t]*[*_]*[ \t]*", r"\1: ", raw)
    return raw


def _plain(text: str) -> str:
    """Remove markdown emphasis the model sometimes adds (**bold**, __x__, `code`)."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"__(.+?)__", r"\1", text)
    return text.replace("**", "").replace("`", "").strip()


def _bullets(block: str) -> List[str]:
    out = []
    for line in block.splitlines():
        line = line.strip()
        if re.match(r"^[-*\u2022]\s+", line):
            line = _plain(re.sub(r"^[-*\u2022]\s+", "", line))
            if line:
                out.append(line)
    return out


def _parse_chunk(raw: str) -> Dict[str, Any]:
    raw = _normalize(raw)
    m_head = re.search(r"HEADING:\s*(.+)", raw)
    m_sum = re.search(r"SUMMARY:\s*(.+?)(?=\n\s*POINTS:|\Z)", raw, re.S)
    m_pts = re.search(r"POINTS:\s*(.+?)(?=\n\s*TERMS:|\Z)", raw, re.S)
    m_terms = re.search(r"TERMS:\s*(.+)", raw, re.S)
    points = _bullets(m_pts.group(1)) if m_pts else []
    if len(points) < 3:
        raise ValueError("chunk reply had too few points")
    terms = []
    for t in (_bullets(m_terms.group(1)) if m_terms else []):
        if ":" in t:
            name, meaning = t.split(":", 1)
            name, meaning = _plain(name).strip("_ "), _plain(meaning)
            if name and meaning:
                terms.append({"term": name, "meaning": meaning})
    return {
        "heading": re.sub(r"[*#_]", "", m_head.group(1) if m_head else "").strip() or "Lecture Topic",
        "overview": _plain(re.sub(r"\s+", " ", m_sum.group(1))) if m_sum else "",
        "points": points,
        "key_terms": terms[:5],
    }


def _parse_overview(raw: str) -> Dict[str, Any]:
    raw = _normalize(raw)
    def grab(tag, nxt):
        pat = rf"{tag}:\s*(.+?)(?=\n\s*(?:{nxt}):|\Z)"
        m = re.search(pat, raw, re.S)
        return m.group(1).strip() if m else ""

    title = re.sub(r"[*#_]", "", grab("TITLE", "OVERVIEW").splitlines()[0]).strip() if grab("TITLE", "OVERVIEW") else ""
    overview = _plain(re.sub(r"[ \t]+", " ", grab("OVERVIEW", "TAKEAWAYS")))
    takeaways = _bullets(grab("TAKEAWAYS", "FLASHCARDS"))
    cards = []
    for q, a in re.findall(r"Q:\s*(.+?)\s*\n\s*A:\s*(.+?)(?=\n\s*Q:|\Z)", grab("FLASHCARDS", "ZZZ"), re.S):
        cards.append({"question": _plain(q), "answer": _plain(re.sub(r"\s+", " ", a))})
    if not overview:
        raise ValueError("overview reply was empty")
    return {"title": title, "summary": overview, "takeaways": takeaways, "flashcards": cards}


def _make_chunks(text: str) -> List[Dict[str, Any]]:
    words = text.split()
    total = len(words)
    n = max(3, round(total / CHUNK_WORDS))
    size = max(1, -(-total // n))
    chunks = []
    for i in range(n):
        lo, hi = i * size, min(total, (i + 1) * size)
        if lo >= hi:
            break
        chunks.append({"text": " ".join(words[lo:hi]),
                       "start_ratio": round(lo / total, 4), "end_ratio": round(hi / total, 4)})
    return chunks


def _offline_chunk(text: str, nlp, concept_names: List[str]) -> Dict[str, Any]:
    """Fallback for ONE chunk if its Groq call keeps failing."""
    sents = _split_sentences(text, nlp) or [text[:300]]
    toks = [_tokens(x) for x in sents]
    df: Counter = Counter()
    for t in toks:
        df.update(set(t))
    idf = {w: log((len(sents) + 1) / (c + 1)) + 1.0 for w, c in df.items()}
    sc = _score_section(sents, toks, idf, concept_names)
    pick = _pick_points(sents, toks, sc, max(MIN_POINTS, min(MAX_POINTS, round(len(sents) * 0.5))))
    pts = [sents[i] for i in pick] or sents[:MIN_POINTS]
    return {"heading": "Lecture Topic", "overview": pts[0], "points": pts, "key_terms": []}


def _generate_with_groq(transcript: str, video_title: str) -> Dict[str, Any]:
    t0 = time.time()
    client = _groq_client()
    nlp = _load_nlp()
    text = _clean_transcript(transcript)
    if len(text.split()) < 40:
        raise ValueError("transcript too short for the chunked path")
    title_hint = video_title if video_title and "Lecture (" not in video_title else "Untitled lecture"
    chunks = _make_chunks(text)
    n = len(chunks)

    concepts, edges = extract_concepts_spacy(text, max_concepts=24)
    concepts, edges = _clean_concepts(concepts, edges)
    concept_names = [c["name"] for c in concepts]

    errors: List[str] = []

    def work(i: int) -> Dict[str, Any]:
        ch = chunks[i]
        try:
            raw = _chat(client, _CHUNK_SYSTEM,
                        _CHUNK_PROMPT.format(i=i + 1, n=n, title=title_hint, text=ch["text"]), 1500)
            res = _parse_chunk(raw)
            res["_source"] = "groq"
            return res
        except Exception as e:
            errors.append(f"{type(e).__name__}: {str(e)[:70]}")
            print(f"[NoteGenerator] chunk {i + 1}/{n}: using offline fallback ({type(e).__name__}: {str(e)[:120]})")
            res = _offline_chunk(ch["text"], nlp, concept_names)
            res["_source"] = "offline"
            return res

    with ThreadPoolExecutor(max_workers=GROQ_PARALLEL) as ex:
        results = list(ex.map(work, range(n)))
    if all(r["_source"] == "offline" for r in results):
        raise RuntimeError(f"every chunk failed ({errors[0] if errors else 'unknown'})")
    print(f"[NoteGenerator] Groq chunks done in {time.time() - t0:.1f}s "
          f"({sum(r['_source'] == 'groq' for r in results)}/{n} from Groq)")

    sections = []
    for i, (res, ch) in enumerate(zip(results, chunks)):
        sections.append({
            "heading": res["heading"], "emoji": _EMOJIS[i % len(_EMOJIS)],
            "points": res["points"], "overview": res["overview"], "key_terms": res["key_terms"],
            "section_index": i,
            "chunk_start_ratio": ch["start_ratio"], "chunk_end_ratio": ch["end_ratio"],
        })

    # overall summary / takeaways / flashcards from the section notes
    notes_txt = "\n\n".join(f"[{i + 1}] {s['heading']}\n{s['overview']}" for i, s in enumerate(sections))
    try:
        ov = _parse_overview(_chat(client, _OVERVIEW_SYSTEM,
                                   _OVERVIEW_PROMPT.format(title=title_hint, notes=notes_txt), 1800))
    except Exception as e:
        print(f"[NoteGenerator] overview call failed, building it from the sections ({e})")
        ov = {"title": "", "summary": " ".join(s["overview"] for s in sections),
              "takeaways": [s["points"][0] for s in sections], "flashcards": []}
    if not ov["flashcards"]:
        ov["flashcards"] = _make_flashcards(concepts, _split_sentences(text, nlp))

    # give each concept a clean description written by the LLM (never a substring match)
    def _keys(term: str) -> set:
        t = term.lower().strip()
        keys = {t, re.sub(r"\s*\(.*?\)\s*", " ", t).strip()}
        for inner in re.findall(r"\((.*?)\)", t):
            keys.add(inner.strip())
        return {k for k in keys if k}

    defs: Dict[str, str] = {}
    for sec in sections:
        for k in sec["key_terms"]:
            for key in _keys(k["term"]):
                defs.setdefault(key, k["meaning"])
    all_points = [p for sec in sections for p in sec["points"]]
    for c in concepts:
        nm = c["name"].lower()
        if nm in defs:
            c["description"] = defs[nm]
            continue
        pat = re.compile(r"\b" + re.escape(nm) + r"\b", re.I)
        for pt in all_points:
            if pat.search(pt) and len(pt) <= 240:
                c["description"] = pt
                break

    title = video_title if video_title and "Lecture (" not in video_title else (ov["title"] or "Comprehensive Lecture Analysis")
    print(f"[NoteGenerator] total Groq notes time: {time.time() - t0:.1f}s")
    return {"title": title, "summary": ov["summary"], "takeaways": ov["takeaways"], "sections": sections,
            "concepts": concepts, "graph_edges": edges, "flashcards": ov["flashcards"]}


# --------------------------------------------------------------------------- #
# Markdown + public entry point (same names/signatures as before)
# --------------------------------------------------------------------------- #
def format_markdown_notes(data: Dict[str, Any]) -> str:
    md = [f"# {data.get('title', 'Lecture Notes')}", ""]
    md += ["## Summary", data.get("summary", ""), ""]
    if data.get("takeaways"):
        md.append("## Key Takeaways")
        md += [f"- {t}" for t in data["takeaways"]]
        md.append("")
    for sec in data.get("sections", []):
        md.append(f"## {sec.get('emoji', '')} {sec.get('heading', '')}".replace("  ", " "))
        md += [f"- {p}" for p in sec.get("points", [])]
        if sec.get("key_terms"):
            md.append("")
            md.append("**Key terms**")
            md += [f"- **{k['term']}**: {k['meaning']}" for k in sec["key_terms"]]
        md.append("")
    if data.get("concepts"):
        md.append("## Concepts")
        for c in data["concepts"]:
            md.append(f"- **{c['name']}** ({c.get('type', 'concept')}): {c.get('description', '')}")
        md.append("")
    if data.get("flashcards"):
        md.append("## Flashcards")
        for f in data["flashcards"]:
            md += [f"**Q:** {f['question']}", f"**A:** {f['answer']}", ""]
    return "\n".join(md)


def generate_structured_notes(transcript: str, video_title: str = "") -> Dict[str, Any]:
    """Groq (chunked, detailed) when GROQ_API_KEY is set; offline engine otherwise or on failure."""
    data, engine = None, "spacy_offline_v3"
    if os.environ.get("GROQ_API_KEY"):
        try:
            print(f"[NoteGenerator] Groq key found -> chunked notes with {_MODEL['name']}")
            data, engine = _generate_with_groq(transcript, video_title), "groq_chunked_v3"
        except Exception as e:
            reason = f"{type(e).__name__}: {str(e)[:80]}".replace("\n", " ")
            print(f"[NoteGenerator] Groq path failed ({reason}) -> offline engine")
            engine = f"spacy_offline_v3 (Groq failed - {reason})"
    else:
        print("[NoteGenerator] GROQ_API_KEY not set in this terminal -> offline engine")
        engine = "spacy_offline_v3 (GROQ_API_KEY not set)"
    if data is None:
        data = generate_notes_local_nlp(transcript, video_title)
    data["engine"] = engine
    data["notes_formatted"] = format_markdown_notes(data)
    return data