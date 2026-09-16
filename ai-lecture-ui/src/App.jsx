import { useState, useEffect } from "react";
import {
  Sparkles,
  Play,
  Layers,
  Clock,
  ExternalLink,
  BookOpen,
  Share2,
  Brain,
  HelpCircle,
  Video,
  Activity,
  AlertCircle,
  CheckCircle2,
  RotateCw,
  FolderArchive,
  Download,
} from "lucide-react";

import GraphView from "./components/GraphView";
import NotesView from "./components/NotesView";
import ConceptsView from "./components/ConceptsView";
import FlashcardsView from "./components/FlashcardsView";
import HistoryView from "./components/HistoryView";
import DiagnosticsModal from "./components/DiagnosticsModal";

// Curated Educational Samples for Fast Evaluator Testing
const QUICK_SAMPLES = [
  {
    title: "CS50 - Computational Thinking & Binary Search",
    url: "https://www.youtube.com/watch?v=rfscVS0vtbw",
    badge: "Computer Science",
  },
  {
    title: "MIT 6.006 - Dynamic Programming & Memoization",
    url: "https://www.youtube.com/watch?v=OQ5jsbhAv_M",
    badge: "Algorithms",
  },
  {
    title: "3Blue1Brown - Neural Networks & Backpropagation",
    url: "https://www.youtube.com/watch?v=aircAruvnKk",
    badge: "Machine Learning",
  },
];

export default function App() {
  const [activeView, setActiveView] = useState("new"); // 'new' | 'results' | 'history'
  const [activeTab, setActiveTab] = useState("notes"); // 'notes' | 'graph' | 'concepts' | 'flashcards' | 'video'
  const [url, setUrl] = useState("");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [error, setError] = useState("");
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);

  const pipelineSteps = [
    { label: "Validating URL & Captions", desc: "Extracting stream via YouTube Transcript API" },
    { label: "Dual-Path Transcription", desc: "Whisper neural fallback enabled" },
    { label: "spaCy NLP Semantic Parsing", desc: "Extracting entity taxonomy & technical terms" },
    { label: "NetworkX Knowledge Synthesis", desc: "Constructing directed graph & centrality metrics" },
    { label: "SQLite Permanent Persistence", desc: "Storing lecture notes, concepts & graph data" },
  ];

  // Fetch history and check backend health on mount
  const refreshHistory = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8000/lectures");
      if (res.ok) {
        const data = await res.json();
        setHistory(data.lectures || []);
        setBackendOnline(true);
      } else {
        setBackendOnline(false);
      }
    } catch {
      setBackendOnline(false);
    }
  };

  useEffect(() => {
    refreshHistory();
  }, []);

  // Stepper animation during loading
  useEffect(() => {
    if (!loading) {
      setStepIndex(0);
      return;
    }
    const interval = setInterval(() => {
      setStepIndex((s) => (s < pipelineSteps.length - 1 ? s + 1 : s));
    }, 2800);
    return () => clearInterval(interval);
  }, [loading]);

  const handleAnalyze = async (targetUrl = url) => {
    const finalUrl = (targetUrl || "").trim();
    if (!finalUrl) {
      setError("Please enter a valid YouTube lecture URL.");
      return;
    }

    setError("");
    setLoading(true);
    setStepIndex(0);

    try {
      const res = await fetch("http://127.0.0.1:8000/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: finalUrl }),
      });

      const data = await res.json();
      if (!res.ok || data.error) {
        throw new Error(data.detail || data.error || "Analysis failed. Ensure the URL is accessible.");
      }

      setResult(data);
      setHistory((prev) => [data, ...prev.filter((item) => item.id !== data.id)]);
      setActiveView("results");
      setActiveTab("notes");
    } catch (err) {
      setError(err.message || "Failed to reach backend service at http://127.0.0.1:8000.");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadLecture = (lecture) => {
    setResult(lecture);
    setUrl(lecture.url || "");
    setActiveView("results");
    setActiveTab("notes");
  };

  const handleDeleteLecture = async (lectureId) => {
    try {
      const res = await fetch(`http://127.0.0.1:8000/lectures/${lectureId}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setHistory((prev) => prev.filter((item) => item.id !== lectureId));
        if (result?.id === lectureId) {
          setResult(null);
          setActiveView("new");
        }
      }
    } catch (err) {
      console.error("Failed to delete lecture:", err);
    }
  };

  // Helper for YouTube embed
  const getEmbedUrl = (rawUrl) => {
    if (!rawUrl) return "";
    try {
      const parsed = new URL(rawUrl);
      let vid = parsed.searchParams.get("v");
      if (!vid && parsed.hostname.includes("youtu.be")) {
        vid = parsed.pathname.slice(1).split("/")[0];
      }
      return vid ? `https://www.youtube.com/embed/${vid}` : "";
    } catch {
      return "";
    }
  };

  return (
    <div className="flex min-h-screen bg-[#070b14] text-slate-100 font-sans selection:bg-indigo-600 selection:text-white">
      {/* SIDEBAR NAVIGATION */}
      <aside className="w-64 shrink-0 bg-[#0c111d] border-r border-slate-800/80 flex flex-col justify-between hidden md:flex">
        <div>
          {/* Logo */}
          <div className="p-6 border-b border-slate-800/80">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center shadow-lg shadow-indigo-600/30">
                <Sparkles size={18} className="text-white" />
              </div>
              <div>
                <h1 className="font-bold text-sm tracking-wide text-white font-mono">
                  AI LECTURE
                </h1>
                <p className="text-[10px] text-indigo-400 font-mono uppercase tracking-wider">
                  Knowledge Analyzer
                </p>
              </div>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="p-4 space-y-1.5">
            <button
              onClick={() => setActiveView("new")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
                activeView === "new"
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/20"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
              }`}
            >
              <Play size={16} />
              <span>New Analysis</span>
            </button>

            <button
              onClick={() => setActiveView("results")}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
                activeView === "results"
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/20"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
              }`}
            >
              <div className="flex items-center gap-3">
                <Layers size={16} />
                <span>Dashboard & Graph</span>
              </div>
              {result && (
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              )}
            </button>

            <button
              onClick={() => {
                refreshHistory();
                setActiveView("history");
              }}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
                activeView === "history"
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/20"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
              }`}
            >
              <div className="flex items-center gap-3">
                <FolderArchive size={16} />
                <span>Lecture Archive</span>
              </div>
              <span className="text-[10px] font-mono bg-slate-800 text-slate-400 px-2 py-0.5 rounded-full">
                {history.length}
              </span>
            </button>
          </nav>
        </div>

        {/* Bottom System Health */}
        <div className="p-4 border-t border-slate-800/80 space-y-3">
          <div
            onClick={() => setShowDiagnostics(true)}
            className="p-3 bg-slate-900/90 border border-slate-800 rounded-xl cursor-pointer hover:border-slate-700 transition"
          >
            <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 mb-1">
              <span>Engine Status</span>
              <span className="flex items-center gap-1.5 text-emerald-400 font-semibold">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
                {backendOnline ? "Online" : "Connecting"}
              </span>
            </div>
            <div className="text-[10px] text-slate-500 font-mono flex items-center justify-between">
              <span>FastAPI · spaCy · SQLite</span>
              <Activity size={12} className="text-indigo-400" />
            </div>
          </div>

          <div className="text-[10px] text-slate-500 font-mono text-center">
            PBL Capstone Project • v2.0
          </div>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Header */}
        <header className="h-16 border-b border-slate-800/80 bg-[#090d16]/80 backdrop-blur-md px-6 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-white tracking-wide">
              {activeView === "new" && "Analyze YouTube Educational Lecture"}
              {activeView === "results" && (result?.title || "Lecture Knowledge Dashboard")}
              {activeView === "history" && "Saved Lecture Knowledge Library"}
            </h2>
            {activeView === "results" && result && (
              <span className="hidden sm:inline-flex text-[11px] font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-slate-700">
                {result.source || "Hybrid Pipeline"}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowDiagnostics(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800/80 hover:bg-slate-800 text-slate-300 text-xs font-medium rounded-lg border border-slate-700/80 transition"
            >
              <Activity size={14} className="text-indigo-400" />
              <span className="hidden sm:inline">System Diagnostics</span>
            </button>
          </div>
        </header>

        {/* Scrollable Body */}
        <div className="flex-1 p-6 md:p-8 overflow-y-auto">
          {/* VIEW 1: NEW LECTURE ANALYZER */}
          {activeView === "new" && (
            <div className="max-w-3xl mx-auto space-y-8 animate-in fade-in">
              {/* Hero Banner */}
              <div className="text-center space-y-2 pt-2">
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-950/80 border border-indigo-800/60 text-indigo-300 text-xs font-mono font-medium mb-1">
                  <Sparkles size={12} />
                  <span>Dual-Path Speech-to-Text & Graph Synthesis</span>
                </div>
                <h2 className="text-2xl md:text-3xl font-bold text-white tracking-tight">
                  Transform Lectures into Structured Knowledge
                </h2>
                <p className="text-xs md:text-sm text-slate-400 max-w-xl mx-auto">
                  Extract transcripts via official captions or OpenAI Whisper fallback, synthesize structured revision notes, and compute a NetworkX ontology graph.
                </p>
              </div>

              {/* Input Card */}
              <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 shadow-xl space-y-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-mono uppercase tracking-wider text-slate-400 font-semibold flex items-center justify-between">
                    <span>YouTube Lecture URL</span>
                    <span className="text-slate-500 font-normal">Supports Standard, Short & Embed Links</span>
                  </label>
                  <div className="relative">
                    <input
                      type="text"
                      placeholder="https://www.youtube.com/watch?v=..."
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && !loading && handleAnalyze()}
                      disabled={loading}
                      className="w-full px-4 py-3 bg-slate-950 border border-slate-800 rounded-xl text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 font-mono transition"
                    />
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-1">
                  <button
                    onClick={() => handleAnalyze()}
                    disabled={loading}
                    className="w-full sm:w-auto flex items-center justify-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs md:text-sm font-semibold rounded-xl shadow-lg shadow-indigo-600/25 transition"
                  >
                    {loading ? (
                      <>
                        <RotateCw size={16} className="animate-spin" />
                        <span>Processing Lecture Pipeline...</span>
                      </>
                    ) : (
                      <>
                        <Sparkles size={16} />
                        <span>Analyze & Generate Knowledge Graph</span>
                      </>
                    )}
                  </button>

                  <span className="text-[11px] text-slate-500 font-mono">
                    Auto-saved to local SQLite database
                  </span>
                </div>

                {error && (
                  <div className="flex items-start gap-2.5 p-3.5 bg-rose-950/40 border border-rose-800/80 rounded-xl text-rose-300 text-xs leading-relaxed animate-in fade-in">
                    <AlertCircle size={16} className="shrink-0 mt-0.5 text-rose-400" />
                    <span>{error}</span>
                  </div>
                )}

                {/* Stepper Progress Animation */}
                {loading && (
                  <div className="pt-4 border-t border-slate-800 space-y-3">
                    <div className="flex items-center justify-between text-xs font-mono text-indigo-400 font-semibold">
                      <span>Pipeline Progress</span>
                      <span>Stage {stepIndex + 1} of {pipelineSteps.length}</span>
                    </div>
                    <div className="space-y-2">
                      {pipelineSteps.map((step, idx) => {
                        const isDone = idx < stepIndex;
                        const isCurrent = idx === stepIndex;
                        return (
                          <div
                            key={idx}
                            className={`flex items-center gap-3 p-2 rounded-lg transition-all ${
                              isCurrent
                                ? "bg-indigo-950/40 border border-indigo-800/60"
                                : isDone
                                ? "opacity-75"
                                : "opacity-30"
                            }`}
                          >
                            <div className="w-5 h-5 rounded-full flex items-center justify-center shrink-0">
                              {isDone ? (
                                <CheckCircle2 size={16} className="text-emerald-400" />
                              ) : isCurrent ? (
                                <div className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-ping" />
                              ) : (
                                <div className="w-2 h-2 rounded-full bg-slate-700" />
                              )}
                            </div>
                            <div className="text-xs">
                              <span className="font-medium text-slate-200">{step.label}</span>
                              <span className="text-slate-500 font-mono text-[11px] ml-2">— {step.desc}</span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {/* Quick Presets for Demo */}
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs font-mono text-slate-400">
                  <span className="uppercase tracking-wider">Quick Presets (1-Click Evaluation)</span>
                  <span className="text-slate-500">Tested Educational URLs</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {QUICK_SAMPLES.map((sample, idx) => (
                    <button
                      key={idx}
                      onClick={() => {
                        setUrl(sample.url);
                        handleAnalyze(sample.url);
                      }}
                      disabled={loading}
                      className="p-3.5 bg-slate-900/60 hover:bg-slate-900 border border-slate-800 hover:border-indigo-500/50 rounded-xl text-left transition group space-y-1.5"
                    >
                      <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-slate-800 text-indigo-400 font-semibold border border-slate-700">
                        {sample.badge}
                      </span>
                      <h4 className="text-xs font-semibold text-white group-hover:text-indigo-300 transition line-clamp-2">
                        {sample.title}
                      </h4>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* VIEW 2: RESULTS DASHBOARD */}
          {activeView === "results" && (
            <div className="max-w-6xl mx-auto space-y-6">
              {!result ? (
                <div className="flex flex-col items-center justify-center p-16 bg-slate-900/40 border border-slate-800/60 rounded-2xl text-slate-500 gap-3">
                  <Layers size={42} className="text-slate-600" />
                  <p className="text-sm font-medium text-slate-400">No active lecture loaded.</p>
                  <button
                    onClick={() => setActiveView("new")}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg transition"
                  >
                    Analyze New Lecture
                  </button>
                </div>
              ) : (
                <>
                  {/* Results Navigation Tabs */}
                  <div className="flex flex-wrap items-center justify-between gap-3 pb-2 border-b border-slate-800">
                    <div className="flex items-center gap-1.5 overflow-x-auto">
                      {[
                        { key: "notes", label: "Structured Notes", icon: BookOpen },
                        { key: "graph", label: "Knowledge Graph", icon: Share2 },
                        { key: "concepts", label: "Key Concepts", icon: Brain },
                        { key: "flashcards", label: "Flashcards", icon: HelpCircle },
                        { key: "video", label: "Lecture Video", icon: Video },
                      ].map(({ key, label, icon: Icon }) => (
                        <button
                          key={key}
                          onClick={() => setActiveTab(key)}
                          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
                            activeTab === key
                              ? "bg-indigo-600 text-white shadow-sm"
                              : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
                          }`}
                        >
                          <Icon size={15} />
                          <span>{label}</span>
                        </button>
                      ))}
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-slate-400 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg">
                        {result.concepts?.length || result.concepts_detail?.length || 0} Concepts Extracted
                      </span>
                    </div>
                  </div>

                  {/* Active Tab Panel */}
                  <div className="pt-2">
                    {activeTab === "notes" && <NotesView result={result} />}

                    {activeTab === "graph" && (
                      <div className="h-[640px]">
                        <GraphView graphData={result.graph} />
                      </div>
                    )}

                    {activeTab === "concepts" && (
                      <ConceptsView
                        conceptsDetail={result.concepts_detail}
                        graphData={result.graph}
                      />
                    )}

                    {activeTab === "flashcards" && (
                      <FlashcardsView flashcards={result.flashcards} />
                    )}

                    {activeTab === "video" && (
                      <div className="max-w-4xl mx-auto space-y-4">
                        <div className="aspect-video w-full rounded-2xl overflow-hidden border border-slate-800 shadow-2xl bg-black">
                          <iframe
                            src={getEmbedUrl(result.url)}
                            title="Lecture Player"
                            className="w-full h-full"
                            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                            allowFullScreen
                          />
                        </div>
                        <div className="flex items-center justify-between text-xs text-slate-400 font-mono">
                          <span>Lecture Stream URL: {result.url}</span>
                          <a
                            href={result.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-indigo-400 hover:underline flex items-center gap-1"
                          >
                            Open in YouTube
                            <ExternalLink size={12} />
                          </a>
                        </div>
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          )}

          {/* VIEW 3: HISTORY & DATABASE ARCHIVE */}
          {activeView === "history" && (
            <HistoryView
              lectures={history}
              onLoadLecture={handleLoadLecture}
              onDeleteLecture={handleDeleteLecture}
              loading={loading}
            />
          )}
        </div>
      </main>

      {/* Diagnostics Modal */}
      <DiagnosticsModal
        isOpen={showDiagnostics}
        onClose={() => setShowDiagnostics(false)}
      />
    </div>
  );
}