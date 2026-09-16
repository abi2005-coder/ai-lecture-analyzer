import { useState, useMemo } from "react";
import { Search, Brain, Filter, ArrowUpRight } from "lucide-react";
import { TYPE_COLORS, getTypeColor } from "./GraphView";

export default function ConceptsView({ conceptsDetail, graphData, onSelectConcept }) {
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedType, setSelectedType] = useState("ALL");

  const concepts = conceptsDetail || [];
  const edges = graphData?.edges || [];

  // Compute connections count for each concept
  const connectionsMap = useMemo(() => {
    const map = {};
    for (const edge of edges) {
      map[edge.source] = (map[edge.source] || 0) + 1;
      map[edge.target] = (map[edge.target] || 0) + 1;
    }
    return map;
  }, [edges]);

  const filteredConcepts = useMemo(() => {
    return concepts.filter(c => {
      const matchesSearch = c.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
                            (c.description && c.description.toLowerCase().includes(searchTerm.toLowerCase()));
      const matchesType = selectedType === "ALL" || c.type?.toUpperCase() === selectedType.toUpperCase();
      return matchesSearch && matchesType;
    });
  }, [concepts, searchTerm, selectedType]);

  const uniqueTypes = Array.from(new Set(concepts.map(c => c.type || "Topic")));

  if (concepts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-slate-500 gap-2">
        <Brain size={36} className="text-slate-600" />
        <p className="text-sm">No conceptual entities extracted for this lecture.</p>
      </div>
    );
  }

  return (
    <div className="space-y-5 max-w-5xl">
      {/* Controls Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pb-3 border-b border-slate-800">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 text-slate-500" size={16} />
          <input
            type="text"
            placeholder="Search concepts or definitions..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-1.5 bg-slate-900 border border-slate-800 rounded-lg text-sm text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
          />
        </div>

        {/* Category Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto py-1">
          <button
            onClick={() => setSelectedType("ALL")}
            className={`px-2.5 py-1 text-xs rounded-md font-medium transition ${
              selectedType === "ALL"
                ? "bg-indigo-600 text-white"
                : "bg-slate-800/80 text-slate-400 hover:text-slate-200"
            }`}
          >
            All ({concepts.length})
          </button>
          {uniqueTypes.map(t => {
            const color = getTypeColor(t.toUpperCase());
            const isActive = selectedType.toUpperCase() === t.toUpperCase();
            return (
              <button
                key={t}
                onClick={() => setSelectedType(t)}
                className={`px-2 py-1 text-xs rounded-md font-medium flex items-center gap-1.5 transition ${
                  isActive
                    ? "bg-slate-800 text-white ring-1 ring-inset"
                    : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
                style={{ borderColor: isActive ? color.border : "transparent" }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ background: color.bg }} />
                {t}
              </button>
            );
          })}
        </div>
      </div>

      {/* Concept Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredConcepts.map((concept, idx) => {
          const typeKey = (concept.type || "Topic").toUpperCase();
          const color = getTypeColor(typeKey);
          const connections = connectionsMap[concept.name] || 0;

          return (
            <div
              key={idx}
              className="bg-slate-900/90 border border-slate-800 hover:border-slate-700 rounded-xl p-4 flex flex-col justify-between transition group hover:shadow-lg"
              style={{ borderLeft: `3px solid ${color.bg}` }}
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span
                    className="text-[10px] uppercase font-mono tracking-wider px-2 py-0.5 rounded-full font-bold"
                    style={{
                      background: `${color.bg}22`,
                      color: color.border,
                      border: `1px solid ${color.border}40`,
                    }}
                  >
                    {concept.type || "Topic"}
                  </span>
                  <span className="text-[11px] text-slate-500 font-mono">
                    {connections} graph {connections === 1 ? "link" : "links"}
                  </span>
                </div>

                <h4 className="text-base font-bold text-white mb-2 group-hover:text-indigo-300 transition">
                  {concept.name}
                </h4>

                <p className="text-xs text-slate-400 leading-relaxed line-clamp-3 mb-4">
                  {concept.description}
                </p>
              </div>

              {/* Bottom Importance Meter */}
              <div className="pt-3 border-t border-slate-800/80">
                <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 mb-1.5">
                  <span>Relevance Weight</span>
                  <span className="font-semibold text-slate-300">{concept.importance || 5}/10</span>
                </div>
                <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{
                      width: `${((concept.importance || 5) / 10) * 100}%`,
                      backgroundColor: color.bg,
                    }}
                  />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
