import { useState } from "react";
import { Copy, Check, Download, BookOpen, ChevronDown, ChevronUp, Sparkles } from "lucide-react";

export default function NotesView({ result }) {
  const [copied, setCopied] = useState(false);
  const [collapsedSections, setCollapsedSections] = useState({});

  if (!result) return null;

  const toggleSection = (index) => {
    setCollapsedSections(prev => ({
      ...prev,
      [index]: !prev[index]
    }));
  };

  const handleCopy = () => {
    const textToCopy = result.notes || result.summary || "";
    navigator.clipboard.writeText(textToCopy);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = (format = "txt") => {
    const content = result.notes || result.summary || "Lecture Notes";
    const filename = `${(result.title || "lecture").toLowerCase().replace(/[^a-z0-9]/g, "_")}_notes.${format}`;
    const blob = new Blob([content], { type: format === "md" ? "text/markdown" : "text/plain" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
  };

  const sections = result.sections || [];
  const takeaways = result.takeaways || [];

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Action Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <BookOpen className="text-indigo-400" size={20} />
          <h3 className="text-base font-semibold text-white">Structured Study Notes</h3>
          <span className="text-xs bg-indigo-950/80 text-indigo-300 border border-indigo-800/60 px-2 py-0.5 rounded-full font-mono">
            {sections.length} Sections
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleCopy}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium rounded-lg border border-slate-700 transition"
          >
            {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
            {copied ? "Copied!" : "Copy Notes"}
          </button>
          <button
            onClick={() => handleDownload("md")}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium rounded-lg border border-slate-700 transition"
          >
            <Download size={14} />
            Download .md
          </button>
          <button
            onClick={() => handleDownload("txt")}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium rounded-lg shadow-sm transition"
          >
            <Download size={14} />
            Download .txt
          </button>
        </div>
      </div>

      {/* Executive Summary Card */}
      {result.summary && (
        <div className="relative overflow-hidden bg-gradient-to-br from-indigo-950/40 via-slate-900 to-slate-900 border border-indigo-500/20 rounded-xl p-5 shadow-lg">
          <div className="flex items-center gap-2 text-indigo-400 text-xs font-mono tracking-wider uppercase font-semibold mb-2">
            <Sparkles size={14} />
            <span>Executive Overview</span>
          </div>
          <p className="text-slate-200 text-sm md:text-base leading-relaxed">
            {result.summary}
          </p>
        </div>
      )}

      {/* High-Yield Key Takeaways */}
      {takeaways.length > 0 && (
        <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-5">
          <h4 className="text-xs uppercase font-mono tracking-wider text-slate-400 font-semibold mb-3 flex items-center gap-2">
            <span>🎯</span>
            <span>Core Takeaways</span>
          </h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {takeaways.map((item, idx) => (
              <div 
                key={idx} 
                className="flex items-start gap-2.5 bg-slate-950/60 border border-slate-800/80 rounded-lg p-3 text-xs md:text-sm text-slate-300 leading-normal"
              >
                <span className="w-5 h-5 rounded bg-emerald-950/80 border border-emerald-700/50 text-emerald-400 font-mono text-[11px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                  ✓
                </span>
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Lecture Sections */}
      {sections.length > 0 ? (
        <div className="space-y-4">
          {sections.map((section, sIdx) => {
            const isCollapsed = collapsedSections[sIdx];
            return (
              <div 
                key={sIdx}
                className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden transition-all duration-200 shadow-sm"
              >
                <div 
                  onClick={() => toggleSection(sIdx)}
                  className="flex items-center justify-between p-4 bg-slate-800/40 hover:bg-slate-800/60 cursor-pointer select-none transition border-b border-slate-800/60"
                >
                  <div className="flex items-center gap-3">
                    <span className="text-xl">{section.emoji || "📌"}</span>
                    <h4 className="text-sm md:text-base font-semibold text-white tracking-wide">
                      {section.heading}
                    </h4>
                    <span className="text-xs text-slate-400 font-mono bg-slate-800 px-2 py-0.5 rounded">
                      {section.points?.length || 0} points
                    </span>
                  </div>
                  <button className="text-slate-400 hover:text-white p-1">
                    {isCollapsed ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
                  </button>
                </div>

                {!isCollapsed && (
                  <div className="p-5 space-y-3 bg-slate-950/40">
                    {(section.points || []).map((point, pIdx) => (
                      <div key={pIdx} className="flex items-start gap-3">
                        <div className="w-6 h-6 rounded-md bg-indigo-950/80 border border-indigo-800/60 text-indigo-400 font-mono text-xs font-semibold flex items-center justify-center shrink-0 mt-0.5">
                          {pIdx + 1}
                        </div>
                        <p className="text-sm text-slate-300 leading-relaxed">
                          {point}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6">
          <pre className="whitespace-pre-wrap font-sans text-sm text-slate-300 leading-relaxed">
            {result.notes}
          </pre>
        </div>
      )}
    </div>
  );
}
