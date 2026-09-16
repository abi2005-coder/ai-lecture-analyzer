from typing import List, Dict, Any
import networkx as nx

TYPE_MAPPING = {
    "Algorithm": "ALGORITHM",
    "Data Structure": "DATA_STRUCTURE",
    "Complexity": "COMPLEXITY",
    "Technique": "TECHNIQUE",
    "Tool": "TOOL",
    "Theory": "THEORY",
    "Person": "PERSON",
    "Topic": "TOPIC",
}

def build_knowledge_graph(concepts: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Constructs a mathematical graph using NetworkX, computes graph centrality metrics,
    and returns an interactive visualization-ready JSON payload for Cytoscape.js.
    """
    G = nx.DiGraph()

    concept_lookup = {c["name"]: c for c in concepts}

    # 1. Add Nodes to NetworkX
    for c in concepts:
        c_name = c["name"]
        c_type = TYPE_MAPPING.get(c.get("type", "Topic"), "TOPIC")
        importance = c.get("importance", 5)
        description = c.get("description", "")
        G.add_node(
            c_name,
            label=c_name,
            type=c_type,
            importance=importance,
            description=description,
        )

    # 2. Add Edges to NetworkX
    valid_concept_names = set(concept_lookup.keys())
    for e in edges:
        src = e.get("source")
        tgt = e.get("target")
        rel = e.get("relationship", "relates to")
        if src in valid_concept_names and tgt in valid_concept_names and src != tgt:
            G.add_edge(src, tgt, relationship=rel, weight=2)

    # 3. Compute NetworkX Graph Metrics
    metrics = {
        "node_count": G.number_of_nodes(),
        "edge_count": G.number_of_edges(),
        "density": round(nx.density(G), 3) if G.number_of_nodes() > 1 else 0.0,
        "is_connected": nx.is_weakly_connected(G) if G.number_of_nodes() > 0 else False,
        "top_concept": None,
    }

    if G.number_of_nodes() > 0:
        centrality = nx.degree_centrality(G)
        sorted_centrality = sorted(centrality.items(), key=lambda item: item[1], reverse=True)
        if sorted_centrality:
            metrics["top_concept"] = sorted_centrality[0][0]

    # 4. Format Payload for Cytoscape.js / Frontend
    nodes_payload = []
    for node_id, data in G.nodes(data=True):
        nodes_payload.append({
            "id": node_id,
            "label": data.get("label", node_id),
            "type": data.get("type", "TOPIC"),
            "description": data.get("description", ""),
            "importance": data.get("importance", 5),
            "count": data.get("importance", 5),
        })

    edges_payload = []
    for i, (src, tgt, data) in enumerate(G.edges(data=True)):
        edges_payload.append({
            "id": f"e_{i}_{src}_{tgt}".replace(" ", "_"),
            "source": src,
            "target": tgt,
            "relationship": data.get("relationship", "relates to"),
            "weight": data.get("weight", 1),
        })

    return {
        "nodes": nodes_payload,
        "edges": edges_payload,
        "metrics": metrics
    }
