import re
from collections import Counter, defaultdict
from math import log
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
            import spacy.cli
            spacy.cli.download("en_core_web_sm")
            _nlp = spacy.load("en_core_web_sm")
    return _nlp


STOP_WORDS = {
    "thing", "things", "video", "youtube", "subscribe", "today", "lecture", "channel",
    "course", "professor", "class", "example", "examples", "way", "guys", "everyone",
    "part", "kind", "sort", "lot", "bit", "something", "anything", "nothing",
    "someone", "anyone", "problem", "question", "answer", "point", "case",
    "number", "time", "step", "steps", "idea", "slide", "slides", "right",
    "actually", "basically", "simply", "just", "really", "okay", "well",
    "let", "look", "see", "know", "think", "mean", "want", "need", "make",
    "take", "come", "go", "get", "give", "say", "tell", "show", "talk"
}

# Broad domain-aware keyword taxonomy — covers CS, networking, ML, OS, etc.
TYPE_KEYWORDS = {
    "Algorithm": [
        "algorithm", "sort", "search", "dijkstra", "quicksort", "mergesort", "k-means",
        "gradient descent", "backpropagation", "bfs", "dfs", "a*", "bellman-ford",
        "pagerank", "regression", "classification", "clustering", "reinforcement learning",
        "routing", "forwarding", "encapsulation", "decapsulation", "handshake",
        "three-way handshake", "flow control", "error control", "congestion control",
        "error detection", "error correction", "checksum", "crc", "parity"
    ],
    "Data Structure": [
        "tree", "graph", "array", "list", "stack", "queue", "heap", "hash", "table",
        "map", "trie", "node", "edge", "vector", "matrix", "tensor", "linked list",
        "frame", "packet", "segment", "datagram", "header", "trailer", "payload"
    ],
    "Protocol": [
        "protocol", "http", "https", "ftp", "smtp", "pop3", "imap", "telnet", "ssh",
        "dns", "dhcp", "arp", "icmp", "tcp", "udp", "ip", "ipv4", "ipv6",
        "ssl", "tls", "snmp", "rip", "ospf", "bgp", "ppp", "ethernet", "wifi",
        "ieee", "netbios", "rpc", "nfs", "smb", "ldap", "tftp", "ntp",
        "http/1", "http/2", "http/3", "websocket", "rest", "soap"
    ],
    "Layer": [
        "application layer", "presentation layer", "session layer", "transport layer",
        "network layer", "data link layer", "physical layer",
        "layer 1", "layer 2", "layer 3", "layer 4", "layer 5", "layer 6", "layer 7",
        "osi layer", "tcp/ip layer"
    ],
    "Complexity": [
        "complexity", "big o", "runtime", "space", "time", "asymptotic",
        "o(n)", "o(1)", "polynomial", "exponential", "bandwidth", "latency",
        "throughput", "jitter", "delay", "overhead"
    ],
    "Technique": [
        "dynamic programming", "recursion", "memoization", "divide and conquer",
        "greedy", "backtracking", "two pointers", "sliding window",
        "multiplexing", "demultiplexing", "modulation", "encoding", "decoding",
        "encryption", "decryption", "compression", "decompression",
        "fragmentation", "reassembly", "subnetting", "supernetting",
        "nat", "tunneling", "switching", "broadcasting", "multicasting", "unicasting"
    ],
    "Tool": [
        "python", "pytorch", "tensorflow", "git", "docker", "cuda", "sql", "pandas",
        "numpy", "scikit-learn", "linux", "compiler", "debugger", "fastapi", "react",
        "wireshark", "cisco", "packet tracer", "router", "switch", "hub", "bridge",
        "gateway", "firewall", "modem", "repeater", "access point", "nic"
    ],
    "Theory": [
        "theorem", "hypothesis", "transformer", "attention", "neural network",
        "linear algebra", "calculus", "probability", "entropy", "gradient",
        "osi model", "open systems interconnection", "tcp/ip model",
        "reference model", "layered architecture", "abstraction", "encapsulation principle",
        "socket", "port", "address", "mac address", "ip address",
        "full duplex", "half duplex", "simplex", "connection-oriented", "connectionless"
    ],
    "Concept": [
        "system", "network", "communication", "interface", "service", "process",
        "connection", "session", "authentication", "authorization", "synchronization",
        "flow", "error", "reliability", "scalability", "interoperability",
        "standardization", "abstraction", "modularity", "peer", "entity"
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
    "apply": "applies to",
    "enable": "enables",
    "provide": "provides",
    "define": "defines",
    "support": "supports",
    "transfer": "transfers",
    "encapsulate": "encapsulates",
    "route": "routes",
    "connect": "connects",
    "communicate": "communicates with",
    "send": "sends to",
    "receive": "receives from",
    "establish": "establishes",
    "manage": "manages",
    "control": "controls"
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

    return "Concept"


def _tfidf_score(term: str, doc_text: str, all_terms: list) -> float:
    """Simple TF-IDF score for ranking terms by importance in this transcript."""
    words = doc_text.lower().split()
    total = max(len(words), 1)
    term_lower = term.lower()
    tf = sum(1 for w in words if term_lower in w) / total
    # IDF approximation: how specific is this term vs common words
    df = sum(1 for t in all_terms if term_lower in t.lower())
    idf = log((len(all_terms) + 1) / (df + 1)) + 1
    return tf * idf


def extract_concepts_spacy(text: str, max_concepts: int = 15) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    NLP-based Concept & Relationship Extraction using spaCy.
    Returns: (concepts_list, edges_list)
    """
    nlp = get_nlp()
    # Process full transcript (up to 80k chars)
    doc = nlp(text[:80000])

    candidates = Counter()
    concept_types = {}
    concept_first_seen = {}

    # 1. Named Entities (ORG, PRODUCT, PERSON, LAW, etc.)
    for ent in doc.ents:
        name = ent.text.strip().title()
        if len(name) < 3 or len(name) > 50 or name.lower() in STOP_WORDS:
            continue
        if re.search(r"^\d+$", name) or not re.search(r"[a-zA-Z]", name):
            continue
        candidates[name] += 3  # entities get higher base weight
        if name not in concept_types:
            concept_types[name] = classify_concept(name, ent.label_)
        if name not in concept_first_seen:
            concept_first_seen[name] = ent.start_char

    # 2. Technical Noun Chunks
    for chunk in doc.noun_chunks:
        cleaned = " ".join([t.text for t in chunk if not t.is_stop and not t.is_punct]).strip().title()
        if len(cleaned) < 3 or len(cleaned) > 50 or cleaned.lower() in STOP_WORDS:
            continue
        if re.search(r"^\d+$", cleaned) or not re.search(r"[a-zA-Z]", cleaned):
            continue
        candidates[cleaned] += 1
        if cleaned not in concept_types:
            concept_types[cleaned] = classify_concept(cleaned)
        if cleaned not in concept_first_seen:
            concept_first_seen[cleaned] = chunk.start_char

    # 3. Direct keyword scan over the full text (most important for domain coverage)
    text_lower = text.lower()
    for c_type, keywords in TYPE_KEYWORDS.items():
        for kw in keywords:
            pattern = rf"\b{re.escape(kw)}\b"
            count = len(re.findall(pattern, text_lower))
            if count > 0:
                name = kw.title()
                candidates[name] += count
                if name not in concept_types:
                    concept_types[name] = c_type
                if name not in concept_first_seen:
                    m = re.search(pattern, text_lower)
                    concept_first_seen[name] = m.start() if m else 0

    # Filter and rank — require at least 2 occurrences for clean concepts
    ranked = [(c, cnt) for c, cnt in candidates.most_common(max_concepts * 3) if cnt >= 2]

    # Deduplicate: prefer longer, more specific terms over substrings
    final_names = []
    for c, _ in ranked:
        c_lower = c.lower()
        # Skip if this is a substring of an already-accepted concept
        if any(c_lower != other.lower() and c_lower in other.lower() for other in final_names):
            continue
        # Remove any previously accepted concept that is a substring of this one
        final_names = [f for f in final_names if f.lower() not in c_lower or f.lower() == c_lower]
        final_names.append(c)
        if len(final_names) >= max_concepts:
            break

    # Build sentence lookup for descriptions
    sentences_list = [s.text.strip().replace("\n", " ") for s in doc.sents if len(s.text.strip()) > 20]

    def best_description(name: str) -> str:
        name_lower = name.lower()
        best = None
        best_len = 0
        for sent in sentences_list:
            if name_lower in sent.lower():
                # Prefer sentences that explain (contain "is", "are", "means", "refers", "used", "provides")
                score = len(sent)
                if any(w in sent.lower() for w in ["is ", "are ", "means", "refers", "used to", "provides", "allows", "enables", "responsible"]):
                    score += 200
                if score > best_len and 30 < len(sent) < 250:
                    best = sent
                    best_len = score
        if best:
            return best[:200] + ("..." if len(best) > 200 else "")
        return f"Key {concept_types.get(name, 'concept')} discussed in this lecture."

    # Score by importance (frequency + position bonus for early mention)
    max_count = max([candidates[n] for n in final_names] + [1])
    concepts_detail = []
    for name in final_names:
        c_type = concept_types.get(name, "Concept")
        raw_score = candidates[name]
        # Position bonus: mentioned early = more foundational
        pos = concept_first_seen.get(name, len(text))
        position_bonus = max(0, 2 - int(pos / len(text) * 4))
        importance = min(10, max(4, int((raw_score / max_count) * 7) + 2 + position_bonus))

        concepts_detail.append({
            "name": name,
            "type": c_type,
            "importance": importance,
            "description": best_description(name)
        })

    # Sort by importance descending
    concepts_detail.sort(key=lambda x: -x["importance"])

    # 4. Extract Relationships (Edges)
    edges = []
    edge_keys = set()
    final_names_set = set(final_names)

    for sent in doc.sents:
        sent_text_lower = sent.text.lower()
        present = [c for c in final_names if c.lower() in sent_text_lower]
        if len(present) >= 2:
            rel = "relates to"
            for token in sent:
                if token.pos_ == "VERB" and token.lemma_ in RELATION_VERBS:
                    rel = RELATION_VERBS[token.lemma_]
                    break
            for i in range(len(present)):
                for j in range(i + 1, min(i + 3, len(present))):
                    src, tgt = present[i], present[j]
                    if (src, tgt) not in edge_keys and (tgt, src) not in edge_keys:
                        edges.append({"source": src, "target": tgt, "relationship": rel})
                        edge_keys.add((src, tgt))

    # Ensure connectivity
    if len(edges) < len(concepts_detail) - 1 and len(concepts_detail) > 1:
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
