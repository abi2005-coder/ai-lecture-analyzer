import re
from collections import Counter, defaultdict
from typing import List, Dict, Any, Tuple
import spacy

_nlp = None

def get_nlp():
    """Lazy load spaCy model."""
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load("en_core_web_sm")
        except Exception:
            # Fallback if package name differs or not installed
            import spacy.cli
            spacy.cli.download("en_core_web_sm")
            _nlp = spacy.load("en_core_web_sm")
    return _nlp

STOP_WORDS = {
    "thing", "things", "video", "youtube", "subscribe", "today", "lecture", "channel",
    "course", "professor", "class", "example", "examples", "way", "guys", "everyone",
    "part", "kind", "sort", "lot", "bit", "something", "anything", "nothing",
    "someone", "anyone", "system", "problem", "question", "answer", "point", "case",
    "number", "time", "step", "steps", "idea", "concept", "slide", "slides"
}

TYPE_KEYWORDS = {
    "Algorithm": [
        "algorithm", "sort", "search", "dijkstra", "quicksort", "mergesort", "k-means",
        "gradient descent", "backpropagation", "bfs", "dfs", "a*", "bellman-ford", "pagerank",
        "regression", "classification", "clustering", "reinforcement learning"
    ],
    "Data Structure": [
        "tree", "graph", "array", "list", "stack", "queue", "heap", "hash", "table",
        "map", "trie", "node", "edge", "vector", "matrix", "tensor", "linked list"
    ],
    "Complexity": [
        "complexity", "big o", "runtime", "space", "time", "asymptotic", "worst-case",
        "best-case", "average-case", "o(n)", "o(1)", "polynomial", "exponential", "np-hard"
    ],
    "Technique": [
        "dynamic programming", "recursion", "memoization", "divide and conquer",
        "greedy", "backtracking", "two pointers", "sliding window", "pruning",
        "heuristic", "normalization", "regularization", "dropout", "tokenization"
    ],
    "Tool": [
        "python", "pytorch", "tensorflow", "git", "docker", "cuda", "sql", "pandas",
        "numpy", "scikit-learn", "linux", "compiler", "debugger", "fastapi", "react"
    ],
    "Theory": [
        "theorem", "hypothesis", "transformer", "attention", "neural network", "bayes",
        "linear algebra", "calculus", "probability", "entropy", "gradient", "loss function",
        "encoder", "decoder", "feedforward", "optimization"
    ]
}

RELATION_VERBS = {
    "use": "uses",
    "require": "requires",
    "build": "builds on",
    "implement": "implements",
    "solve": "solves",
    "optimize": "optimizes",
    "extend": "extends",
    "compare": "compares to",
    "contain": "contains",
    "compute": "computes",
    "train": "trains",
    "minimize": "minimizes",
    "maximize": "maximizes",
    "evaluate": "evaluates",
    "apply": "applies to"
}


def classify_concept(concept_name: str, ent_type: str = "") -> str:
    """Classify concept into academic ontology types."""
    name_lower = concept_name.lower()
    
    if ent_type == "PERSON":
        return "Person"
        
    for c_type, keywords in TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw in name_lower:
                return c_type
                
    if ent_type in ("ORG", "PRODUCT"):
        return "Tool"
    if ent_type in ("LAW", "EVENT"):
        return "Theory"
        
    return "Topic"


def extract_concepts_spacy(text: str, max_concepts: int = 12) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    NLP-based Concept & Relationship Extraction using spaCy.
    Returns: (concepts_list, edges_list)
    """
    nlp = get_nlp()
    # Process up to 50,000 chars for efficiency & memory safety
    doc = nlp(text[:50000])

    candidates = Counter()
    concept_types = {}
    concept_first_seen = {}
    concept_sentences = defaultdict(list)

    # 1. Named Entities
    for ent in doc.ents:
        name = ent.text.strip().title()
        if len(name) < 3 or len(name) > 35 or name.lower() in STOP_WORDS:
            continue
        if re.search(r"^\d+$", name) or not re.search(r"[a-zA-Z]", name):
            continue
        candidates[name] += 2
        if name not in concept_types:
            concept_types[name] = classify_concept(name, ent.label_)
        if name not in concept_first_seen:
            concept_first_seen[name] = ent.start_char

    # 2. Technical Noun Chunks
    for chunk in doc.noun_chunks:
        # Strip determiners and clean text
        cleaned = " ".join([t.text for t in chunk if not t.is_stop and not t.is_punct]).strip().title()
        if len(cleaned) < 3 or len(cleaned) > 35 or cleaned.lower() in STOP_WORDS:
            continue
        if re.search(r"^\d+$", cleaned) or not re.search(r"[a-zA-Z]", cleaned):
            continue
        candidates[cleaned] += 1
        if cleaned not in concept_types:
            concept_types[cleaned] = classify_concept(cleaned)
        if cleaned not in concept_first_seen:
            concept_first_seen[cleaned] = chunk.start_char

    # Filter and rank top concepts
    ranked = [c for c, cnt in candidates.most_common(max_concepts * 2) if cnt >= 1]
    # Deduplicate substrings (e.g., prefer "Dynamic Programming" over "Programming")
    final_names = []
    for c in ranked:
        if any(c != other and c in other for other in final_names):
            continue
        final_names.append(c)
        if len(final_names) >= max_concepts:
            break

    # If too few concepts detected, fallback to high-value tech terms found in text
    if len(final_names) < 5:
        for cat, kws in TYPE_KEYWORDS.items():
            for kw in kws:
                if re.search(rf"\b{re.escape(kw)}\b", text, re.IGNORECASE):
                    name = kw.title()
                    if name not in final_names:
                        final_names.append(name)
                        concept_types[name] = cat
                        if len(final_names) >= max_concepts:
                            break

    # Assign importance (1-10)
    max_count = max([candidates[n] for n in final_names] + [1])
    concepts_detail = []
    for name in final_names:
        c_type = concept_types.get(name, classify_concept(name))
        raw_score = candidates[name]
        importance = min(10, max(4, int((raw_score / max_count) * 8) + 2))
        
        # Generate informative contextual description
        description = f"Core {c_type.lower()} fundamental to this lecture's core concepts."
        # Find sentence containing this concept
        for sent in doc.sents:
            if name.lower() in sent.text.lower() and len(sent.text.strip()) > 30:
                clean_sent = sent.text.strip().replace("\n", " ")
                if len(clean_sent) < 140:
                    description = clean_sent
                else:
                    description = clean_sent[:137] + "..."
                break

        concepts_detail.append({
            "name": name,
            "type": c_type,
            "importance": importance,
            "description": description
        })

    # 3. Extract Relationships (Edges) across sentences
    edges = []
    concept_names_set = set(final_names)
    edge_keys = set()

    for sent in doc.sents:
        sent_text = sent.text.lower()
        # Find all concepts mentioned in this sentence
        present = [c for c in final_names if c.lower() in sent_text]
        if len(present) >= 2:
            # Check for verbs in between
            rel = "relates to"
            for token in sent:
                if token.pos_ == "VERB" and token.lemma_ in RELATION_VERBS:
                    rel = RELATION_VERBS[token.lemma_]
                    break
            for i in range(len(present)):
                for j in range(i + 1, min(i + 3, len(present))):
                    src, tgt = present[i], present[j]
                    if (src, tgt) not in edge_keys and (tgt, src) not in edge_keys:
                        edges.append({
                            "source": src,
                            "target": tgt,
                            "relationship": rel
                        })
                        edge_keys.add((src, tgt))

    # Ensure graph connectivity if sparse
    if len(edges) < len(concepts_detail) - 1 and len(concepts_detail) > 1:
        # Link sequential concepts with default relationships
        for i in range(len(concepts_detail) - 1):
            src = concepts_detail[i]["name"]
            tgt = concepts_detail[i + 1]["name"]
            if (src, tgt) not in edge_keys and (tgt, src) not in edge_keys:
                edges.append({
                    "source": src,
                    "target": tgt,
                    "relationship": "builds on" if i % 2 == 0 else "connects with"
                })
                edge_keys.add((src, tgt))

    return concepts_detail, edges
