import { useState, useRef, useCallback, useEffect } from "react";
import CytoscapeComponent from "react-cytoscapejs";
import { ZoomIn, ZoomOut, Maximize2, RotateCcw, Filter, Info } from "lucide-react";

export const TYPE_COLORS = {
  ALGORITHM:      { bg: "#6366f1", border: "#818cf8", label: "Algorithm" },
  DATA_STRUCTURE: { bg: "#8b5cf6", border: "#a78bfa", label: "Data Structure" },
  COMPLEXITY:     { bg: "#f59e0b", border: "#fbbf24", label: "Complexity" },
  TECHNIQUE:      { bg: "#10b981", border: "#34d399", label: "Technique" },
  TOOL:           { bg: "#06b6d4", border: "#22d3ee", label: "Tool" },
  THEORY:         { bg: "#ec4899", border: "#f472b6", label: "Theory" },
  PERSON:         { bg: "#14b8a6", border: "#2dd4bf", label: "Person" },
  TOPIC:          { bg: "#64748b", border: "#94a3b8", label: "Topic" },
};

export const getTypeColor = (type) => TYPE_COLORS[type] || TYPE_COLORS.TOPIC;

export default function GraphView({ graphData }) {
  const [selectedNode, setSelectedNode] = useState(null);
  const [activeFilter, setActiveFilter] = useState("ALL");
  const cyRef = useRef(null);

  const { nodes = [], edges = [], metrics = {} } = graphData || {};

  // Filter nodes based on selected type
  const filteredNodes = activeFilter === "ALL" 
    ? nodes 
    : nodes.filter(n => n.type === activeFilter);
  const filteredNodeIds = new Set(filteredNodes.map(n => n.id));

  const filteredEdges = edges.filter(
    e => filteredNodeIds.has(e.source) && filteredNodeIds.has(e.target)
  );

  const elements = [
    ...filteredNodes.map(n => ({
      data: {
        id: n.id,
        label: n.label || n.id,
        type: n.type || "TOPIC",
        description: n.description || "",
        importance: n.importance || 5,
      }
    })),
    ...filteredEdges.map((e, i) => ({
      data: {
        id: e.id || `e_${i}`,
        source: e.source,
        target: e.target,
        relationship: e.relationship || "relates to",
        weight: e.weight || 1,
      }
    })),
  ];

  const stylesheet = [
    {
      selector: "node",
      style: {
        "label": "data(label)",
        "color": "#f8fafc",
        "font-size": "11px",
        "font-family": "system-ui, -apple-system, sans-serif",
        "font-weight": "600",
        "text-valign": "bottom",
        "text-halign": "center",
        "text-margin-y": 6,
        "text-wrap": "wrap",
        "text-max-width": "110px",
        "width": "mapData(importance, 1, 10, 32, 68)",
        "height": "mapData(importance, 1, 10, 32, 68)",
        "text-background-color": "#090d16",
        "text-background-opacity": 0.85,
        "text-background-padding": "4px",
        "text-background-shape": "roundrectangle",
        "border-width": 2.5,
        "transition-property": "border-width, border-color, opacity",
        "transition-duration": "0.2s",
      }
    },
    ...Object.entries(TYPE_COLORS).map(([type, c]) => ({
      selector: `node[type = "${type}"]`,
      style: {
        "background-color": c.bg,
        "border-color": c.border,
      }
    })),
    {
      selector: "node:selected",
      style: {
        "border-width": 4,
        "border-color": "#ffffff",
        "shadow-blur": 15,
        "shadow-color": "#6366f1",
        "shadow-opacity": 0.8
      }
    },
    { selector: ".dimmed", style: { "opacity": 0.15 } },
    { selector: ".highlighted", style: { "border-width": 4, "border-color": "#38bdf8", "opacity": 1 } },
    {
      selector: "edge",
      style: {
        "width": 1.8,
        "line-color": "#334155",
        "curve-style": "bezier",
        "opacity": 0.65,
        "target-arrow-shape": "triangle",
        "target-arrow-color": "#475569",
        "arrow-scale": 0.9,
        "label": "data(relationship)",
        "font-size": "9px",
        "color": "#94a3b8",
        "text-background-color": "#0b0f19",
        "text-background-opacity": 0.8,
        "text-background-padding": "2px",
        "text-rotation": "autorotate",
        "transition-property": "line-color, opacity, width",
        "transition-duration": "0.2s",
      }
    },
    {
      selector: "edge.highlighted",
      style: {
        "line-color": "#818cf8",
        "target-arrow-color": "#818cf8",
        "opacity": 1,
        "width": 3,
        "color": "#e0e7ff"
      }
    },
    { selector: "edge.dimmed", style: { "opacity": 0.05 } },
  ];

  const handleCyInit = useCallback((cy) => {
    cyRef.current = cy;

    cy.on("tap", "node", (evt) => {
      const node = evt.target;
      setSelectedNode(node.data());
      cy.elements().addClass("dimmed").removeClass("highlighted");
      node.closedNeighborhood().removeClass("dimmed").addClass("highlighted");
    });

    cy.on("tap", (evt) => {
      if (evt.target === cy) {
        setSelectedNode(null);
        cy.elements().removeClass("dimmed highlighted");
      }
    });
  }, []);

  const handleZoomIn = () => cyRef.current && cyRef.current.zoom(cyRef.current.zoom() * 1.25);
  const handleZoomOut = () => cyRef.current && cyRef.current.zoom(cyRef.current.zoom() * 0.8);
  const handleFit = () => cyRef.current && cyRef.current.fit(undefined, 30);
  const handleReset = () => {
    if (cyRef.current) {
      setSelectedNode(null);
      cyRef.current.elements().removeClass("dimmed highlighted");
      cyRef.current.layout({ name: "cose", animate: true, animationDuration: 600 }).run();
    }
  };

  if (!nodes || nodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full min-h-[420px] text-slate-500 gap-3">
        <div className="text-4xl">🕸️</div>
        <p className="text-sm">No graph concepts generated for this lecture.</p>
      </div>
    );
  }

  const availableTypes = Array.from(new Set(nodes.map(n => n.type)));

  return (
    <div className="relative w-full h-full min-h-[600px] bg-[#090d16] rounded-xl border border-slate-800 overflow-hidden flex flex-col">
      {/* Top Controls Bar */}
      <div className="flex flex-wrap items-center justify-between p-3.5 px-5 bg-slate-900/80 border-b border-slate-800/80 backdrop-blur z-10 gap-3">
        <div className="flex items-center gap-3">
          <span className="text-xs font-mono uppercase tracking-wider text-indigo-400 font-semibold flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse" />
            Knowledge Graph
          </span>
          <span className="text-xs text-slate-400 font-mono">
            {filteredNodes.length} nodes · {filteredEdges.length} edges
          </span>
          {metrics?.density !== undefined && (
            <span className="hidden sm:inline-block text-[11px] text-slate-500 font-mono">
              (Density: {metrics.density})
            </span>
          )}
        </div>

        {/* Category Filters */}
        <div className="flex items-center gap-1.5 overflow-x-auto py-0.5 max-w-full">
          <button
            onClick={() => setActiveFilter("ALL")}
            className={`px-2.5 py-1 text-xs rounded-md font-medium transition-all ${
              activeFilter === "ALL" 
                ? "bg-indigo-600 text-white shadow-sm" 
                : "bg-slate-800 text-slate-400 hover:text-slate-200"
            }`}
          >
            All Types
          </button>
          {availableTypes.map(type => {
            const color = getTypeColor(type);
            const isActive = activeFilter === type;
            return (
              <button
                key={type}
                onClick={() => setActiveFilter(type)}
                className={`px-2 py-1 text-[11px] rounded-md font-medium flex items-center gap-1.5 transition-all ${
                  isActive ? "bg-slate-800 text-white ring-1 ring-inset" : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
                style={{ borderColor: isActive ? color.border : "transparent" }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ background: color.bg }} />
                {color.label}
              </button>
            );
          })}
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-1">
          <button onClick={handleZoomIn} title="Zoom In" className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition">
            <ZoomIn size={14} />
          </button>
          <button onClick={handleZoomOut} title="Zoom Out" className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition">
            <ZoomOut size={14} />
          </button>
          <button onClick={handleFit} title="Fit to Screen" className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition">
            <Maximize2 size={14} />
          </button>
          <button onClick={handleReset} title="Reset Layout" className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition">
            <RotateCcw size={14} />
          </button>
        </div>
      </div>

      {/* Main Cytoscape Canvas */}
      <div className="relative flex-1 w-full h-full min-h-[520px]">
        <CytoscapeComponent
          elements={elements}
          stylesheet={stylesheet}
          layout={{
            name: "cose",
            animate: true,
            animationDuration: 800,
            nodeRepulsion: 8500,
            idealEdgeLength: 100,
            gravity: 40,
            numIter: 1000,
            fit: true,
            padding: 45,
          }}
          style={{ width: "100%", height: "100%", background: "transparent" }}
          cy={handleCyInit}
        />

        {/* Selected Node Details Card */}
        {selectedNode && (
          <div className="absolute top-4 right-4 z-20 max-w-sm w-72 bg-slate-900/95 border border-slate-700/80 rounded-xl p-4 shadow-2xl backdrop-blur-md animate-in fade-in slide-in-from-right-3">
            <div className="flex items-center justify-between gap-2 mb-2 pb-2 border-b border-slate-800">
              <span 
                className="text-[10px] uppercase font-mono tracking-wider px-2 py-0.5 rounded-full font-bold"
                style={{
                  background: `${getTypeColor(selectedNode.type).bg}25`,
                  color: getTypeColor(selectedNode.type).border,
                  border: `1px solid ${getTypeColor(selectedNode.type).border}40`
                }}
              >
                {getTypeColor(selectedNode.type).label}
              </span>
              <span className="text-[11px] text-slate-400 font-mono">
                Importance: <strong className="text-white">{selectedNode.importance}/10</strong>
              </span>
            </div>
            <h4 className="text-base font-bold text-white mb-2">{selectedNode.label}</h4>
            <p className="text-xs text-slate-300 leading-relaxed mb-3">
              {selectedNode.description || "Core conceptual node extracted from lecture transcript."}
            </p>
            <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-800">
              <span>Click canvas to deselect</span>
              <button 
                onClick={() => setSelectedNode(null)} 
                className="text-indigo-400 hover:text-indigo-300 font-medium"
              >
                Close
              </button>
            </div>
          </div>
        )}

        {/* Bottom Legend */}
        <div className="absolute bottom-3 left-3 z-10 flex flex-wrap items-center gap-2 bg-slate-950/85 border border-slate-800/80 rounded-lg py-1.5 px-3 backdrop-blur pointer-events-none">
          <span className="text-[10px] font-mono text-slate-400 uppercase tracking-wider mr-1">Types:</span>
          {Object.entries(TYPE_COLORS).map(([type, color]) => (
            <div key={type} className="flex items-center gap-1 text-[10px] text-slate-400 font-mono">
              <span className="w-2 h-2 rounded-full" style={{ background: color.bg }} />
              <span>{color.label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}