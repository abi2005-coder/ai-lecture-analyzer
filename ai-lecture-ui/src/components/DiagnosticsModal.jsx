import { useState, useEffect } from "react";
import { CheckCircle, XCircle, Activity, X, Server, RefreshCw } from "lucide-react";

export default function DiagnosticsModal({ isOpen, onClose }) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchDiagnostics = async () => {
    setLoading(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/system/status");
      if (res.ok) {
        const data = await res.json();
        setStatus(data);
      } else {
        setStatus(null);
      }
    } catch {
      setStatus(null);
    }
    setLoading(false);
  };

  useEffect(() => {
    if (isOpen) {
      fetchDiagnostics();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const items = [
    {
      name: "YouTube Transcript API",
      desc: "Fast-path extraction of official & auto-generated captions",
      ready: status?.youtube_transcript_api ?? false,
    },
    {
      name: "OpenAI Whisper Speech-to-Text",
      desc: "Local neural audio transcription for videos without captions",
      ready: status?.whisper_installed ?? false,
    },
    {
      name: "spaCy NLP Engine (en_core_web_sm)",
      desc: "Entity recognition, technical concept extraction & linguistic relationships",
      ready: status?.spacy_installed ?? false,
    },
    {
      name: "NetworkX Knowledge Graph Construction",
      desc: "Mathematical graph synthesis, degree centrality & topology mapping",
      ready: status?.networkx_installed ?? false,
    },
    {
      name: "SQLite Historical Database",
      desc: "Permanent local storage for summaries, structured notes & graphs",
      ready: status?.database_connected ?? false,
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-in fade-in">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-5">
        {/* Modal Header */}
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <div className="flex items-center gap-2 text-indigo-400">
            <Server size={18} />
            <h3 className="text-base font-bold text-white">System Architecture Diagnostics</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 rounded-md hover:bg-slate-800 transition"
          >
            <X size={18} />
          </button>
        </div>

        {/* Diagnostic Items */}
        <div className="space-y-3">
          {items.map((item, i) => (
            <div
              key={i}
              className="flex items-start justify-between gap-3 p-3 bg-slate-950/60 border border-slate-800/80 rounded-xl"
            >
              <div className="space-y-0.5">
                <div className="text-xs font-semibold text-white">{item.name}</div>
                <div className="text-[11px] text-slate-400">{item.desc}</div>
              </div>
              <div className="shrink-0 flex items-center gap-1.5 pt-0.5">
                {item.ready ? (
                  <span className="flex items-center gap-1 text-[11px] font-mono text-emerald-400 font-medium">
                    <CheckCircle size={14} className="text-emerald-400" />
                    Operational
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-[11px] font-mono text-slate-500 font-medium">
                    <XCircle size={14} className="text-slate-500" />
                    Offline
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Backend Note */}
        <div className="text-xs text-slate-400 bg-slate-950/80 p-3 rounded-xl border border-slate-800/80 leading-relaxed font-mono text-[11px]">
          Backend endpoint: <span className="text-indigo-400">http://127.0.0.1:8000</span>
          <br />
          Groq Cloud LLM:{" "}
          <span className={status?.groq_api_configured ? "text-emerald-400" : "text-amber-400"}>
            {status?.groq_api_configured ? "Configured (Llama 3.3)" : "Using Local spaCy NLP Engine"}
          </span>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-between pt-2">
          <button
            onClick={fetchDiagnostics}
            disabled={loading}
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 transition"
          >
            <RefreshCw size={12} className={loading ? "animate-spin" : ""} />
            Recheck Services
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium rounded-lg transition"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
