import { useState, useEffect } from "react";
import {
  Copy, Check, Download, BookOpen, ChevronDown, ChevronUp, Sparkles,
  Clock, Image as ImageIcon, ZoomIn, X,
} from "lucide-react";

// Snapshot links from the backend look like "/snapshots/<video_id>/fig_01.jpg" and are
// served by the FastAPI server, so they need the backend address in front of them.
// Change it here, or set VITE_API_URL in a .env file of the frontend.
const API_BASE = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const snapUrl = (u) => (/^https?:\/\//.test(u || "") ? u : `${API_BASE}${u || ""}`);

export default function NotesView({ result }) {
  const [copied, setCopied] = useState(false);
  const [collapsedSections, setCollapsedSections] = useState({});
  const [lightbox, setLightbox] = useState(null);

  // close the enlarged figure with the Escape key
  useEffect(() => {
    if (!lightbox) return undefined;
    const onKey = (e) => e.key === "Escape" && setLightbox(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lightbox]);

  if (!result) return null;

  const sections = result.sections || [];
  const takeaways = result.takeaways || [];
  const figureCount = sections.reduce((n, s) => n + (s.snapshots?.length || 0), 0);

  const toggleSection = (index) => {
    setCollapsedSections((prev) => ({ ...prev, [index]: !prev[index] }));
  };

  // Put each section's figures into the exported notes (after the section's bullet list).
  const notesWithFigures = (format) => {
    const base = result.notes || result.summary || "Lecture Notes";
    if (!result.notes || figureCount === 0) return base;
    const figureLines = (section) =>
      (section.snapshots || []).flatMap((f) =>
        format === "md"
          ? ["", `![Figure ${f.figure_number}](${snapUrl(f.url)})`,
             `*Figure ${f.figure_number} (${f.time_label})${f.caption ? `: ${f.caption}` : ""}*`]
          : ["", `[Figure ${f.figure_number} at ${f.time_label}] ${f.caption || ""}`.trim()]
      );
    const out = [];
    let pending = [];
    for (const line of base.split("\n")) {
      if (line.startsWith("## ")) {
        if (pending.length) out.push(...pending, "");
        const match = sections.find((s) => s.heading && line.includes(s.heading));
        pending = match ? figureLines(match) : [];
      }
      out.push(line);
    }
    if (pending.length) out.push(...pending, "");
    return out.join("\n");
  };

  const handleCopy = () => {
    navigator.clipboard.writeText(notesWithFigures("txt"));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = (format = "txt") => {
    const content = notesWithFigures(format);
    const filename = `${(result.title || "lecture").toLowerCase().replace(/[^a-z0-9]/g, "_")}_notes.${format}`;
    const blob = new Blob([content], { type: format === "md" ? "text/markdown" : "text/plain" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
  };

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Action Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800">
        <div className="flex items-center gap-2 flex-wrap">
          <BookOpen className="text-indigo-400" size={20} />
          <h3 className="text-base font-semibold text-white">Structured Study Notes</h3>
          <span className="text-xs bg-indigo-950/80 text-indigo-300 border border-indigo-800/60 px-2 py-0.5 rounded-full font-mono">
            {sections.length} Sections
          </span>
          {figureCount > 0 && (
            <span className="text-xs bg-emerald-950/80 text-emerald-300 border border-emerald-800/60 px-2 py-0.5 rounded-full font-mono flex items-center gap-1">
              <ImageIcon size={11} />
              {figureCount} Figures
            </span>
          )}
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
          <p className="text-slate-200 text-sm md:text-base leading-relaxed whitespace-pre-line">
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

      {/* Lecture Sections: notes on the left, the snapshots of that part of the video on the right */}
      {sections.length > 0 ? (
        <div className="space-y-4">
          {sections.map((section, sIdx) => {
            const isCollapsed = collapsedSections[sIdx];
            const snaps = section.snapshots || [];
            return (
              <div
                key={sIdx}
                className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden transition-all duration-200 shadow-sm"
              >
                <div
                  onClick={() => toggleSection(sIdx)}
                  className="flex items-center justify-between p-4 bg-slate-800/40 hover:bg-slate-800/60 cursor-pointer select-none transition border-b border-slate-800/60"
                >
                  <div className="flex items-center gap-3 flex-wrap">
                    <span className="text-xl">{section.emoji || "📌"}</span>
                    <h4 className="text-sm md:text-base font-semibold text-white tracking-wide">
                      {section.heading}
                    </h4>
                    <span className="text-xs text-slate-400 font-mono bg-slate-800 px-2 py-0.5 rounded">
                      {section.points?.length || 0} points
                    </span>
                    {section.time_label && (
                      <span className="text-xs text-indigo-300 font-mono bg-indigo-950/70 border border-indigo-800/50 px-2 py-0.5 rounded flex items-center gap-1">
                        <Clock size={11} />
                        {section.time_label}
                      </span>
                    )}
                    {snaps.length > 0 && (
                      <span className="text-xs text-emerald-300 font-mono bg-emerald-950/70 border border-emerald-800/50 px-2 py-0.5 rounded flex items-center gap-1">
                        <ImageIcon size={11} />
                        {snaps.length} {snaps.length === 1 ? "figure" : "figures"}
                      </span>
                    )}
                  </div>
                  <button className="text-slate-400 hover:text-white p-1">
                    {isCollapsed ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
                  </button>
                </div>

                {!isCollapsed && (
                  <div
                    className={`p-5 bg-slate-950/40 ${
                      snaps.length > 0 ? "grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_300px] gap-6" : ""
                    }`}
                  >
                    <div className="space-y-3 min-w-0">
                      {(section.points || []).map((point, pIdx) => (
                        <div key={pIdx} className="flex items-start gap-3">
                          <div className="w-6 h-6 rounded-md bg-indigo-950/80 border border-indigo-800/60 text-indigo-400 font-mono text-xs font-semibold flex items-center justify-center shrink-0 mt-0.5">
                            {pIdx + 1}
                          </div>
                          <p className="text-sm text-slate-300 leading-relaxed">{point}</p>
                        </div>
                      ))}
                    </div>

                    {snaps.length > 0 && (
                      <div className="space-y-3 min-w-0">
                        {snaps.map((snap) => (
                          <button
                            key={snap.figure_number}
                            type="button"
                            onClick={() => setLightbox(snap)}
                            className="group block w-full text-left rounded-lg overflow-hidden border border-slate-800 bg-slate-900 hover:border-indigo-500/60 transition"
                            title="Click to enlarge"
                          >
                            <div className="relative bg-white">
                              <img
                                src={snapUrl(snap.url)}
                                alt={`Figure ${snap.figure_number} at ${snap.time_label}`}
                                loading="lazy"
                                className="w-full aspect-video object-contain"
                              />
                              <span className="absolute top-1.5 left-1.5 text-[10px] font-mono bg-slate-950/85 text-indigo-300 px-1.5 py-0.5 rounded">
                                Fig {snap.figure_number} · {snap.time_label}
                              </span>
                              <span className="absolute top-1.5 right-1.5 bg-slate-950/85 text-slate-200 p-1 rounded opacity-0 group-hover:opacity-100 transition">
                                <ZoomIn size={12} />
                              </span>
                            </div>
                            {snap.caption && (
                              <p className="p-2 text-[11px] leading-snug text-slate-400">{snap.caption}</p>
                            )}
                          </button>
                        ))}
                      </div>
                    )}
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

      {/* Enlarged figure */}
      {lightbox && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4"
          onClick={() => setLightbox(null)}
        >
          <div className="relative w-full max-w-5xl" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              onClick={() => setLightbox(null)}
              className="absolute -top-10 right-0 flex items-center gap-1 text-slate-300 hover:text-white text-xs"
            >
              <X size={16} /> Close (Esc)
            </button>
            <img
              src={snapUrl(lightbox.url)}
              alt={`Figure ${lightbox.figure_number}`}
              className="w-full max-h-[80vh] object-contain rounded-lg bg-white"
            />
            <p className="mt-3 text-sm text-slate-200">
              <span className="font-mono text-indigo-300">
                Figure {lightbox.figure_number} · {lightbox.time_label}
              </span>
              {lightbox.caption ? ` — ${lightbox.caption}` : ""}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
