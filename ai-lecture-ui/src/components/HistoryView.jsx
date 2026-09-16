import { useState } from "react";
import { Clock, Search, Trash2, ArrowRight, Video, Calendar, FileText, Share2, Layers } from "lucide-react";

export default function HistoryView({ lectures, onLoadLecture, onDeleteLecture, loading }) {
  const [searchTerm, setSearchTerm] = useState("");
  const [deletingId, setDeletingId] = useState(null);

  const filteredLectures = (lectures || []).filter((item) => {
    const term = searchTerm.toLowerCase();
    return (
      (item.title && item.title.toLowerCase().includes(term)) ||
      (item.summary && item.summary.toLowerCase().includes(term)) ||
      (item.url && item.url.toLowerCase().includes(term))
    );
  });

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    if (confirm("Are you sure you want to delete this lecture from your database archive?")) {
      setDeletingId(id);
      await onDeleteLecture(id);
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Header & Stats */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
        <div>
          <h3 className="text-lg font-bold text-white flex items-center gap-2">
            <Clock className="text-indigo-400" size={20} />
            Historical Archive & Database
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Persisted lectures, structured summaries, and NetworkX knowledge graphs in SQLite.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative w-64">
            <Search className="absolute left-3 top-2.5 text-slate-500" size={15} />
            <input
              type="text"
              placeholder="Search past lectures..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 bg-slate-900 border border-slate-800 rounded-lg text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <span className="text-xs font-mono text-indigo-400 bg-indigo-950/80 border border-indigo-800/60 px-2.5 py-1.5 rounded-lg shrink-0">
            {filteredLectures.length} Saved
          </span>
        </div>
      </div>

      {/* Lectures List */}
      {filteredLectures.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-16 bg-slate-900/40 border border-slate-800/60 rounded-2xl text-slate-500 gap-3">
          <Clock size={42} className="text-slate-600" />
          <p className="text-sm font-medium text-slate-400">
            {searchTerm ? "No matching lectures found in history." : "No lectures analyzed yet."}
          </p>
          <p className="text-xs text-slate-500 max-w-sm text-center">
            Analyze any YouTube lecture URL from the "New Lecture" tab to automatically save its structured notes and knowledge graph here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5">
          {filteredLectures.map((lecture) => {
            const formattedDate = lecture.created_at
              ? new Date(lecture.created_at).toLocaleDateString(undefined, {
                  month: "short",
                  day: "numeric",
                  year: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })
              : "Saved Record";

            const conceptCount = lecture.concepts?.length || lecture.concepts_detail?.length || 0;
            const edgeCount = lecture.graph?.edges?.length || 0;
            const sectionCount = lecture.sections?.length || 0;

            return (
              <div
                key={lecture.id}
                onClick={() => onLoadLecture(lecture)}
                className="group bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-indigo-500/50 rounded-xl p-4 sm:p-5 transition cursor-pointer shadow-sm hover:shadow-md flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
              >
                <div className="space-y-1.5 flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h4 className="text-sm sm:text-base font-semibold text-white group-hover:text-indigo-300 transition truncate">
                      {lecture.title || "Untitled Lecture"}
                    </h4>
                    <span className="text-[11px] font-mono text-slate-500 flex items-center gap-1">
                      <Calendar size={12} />
                      {formattedDate}
                    </span>
                  </div>

                  {lecture.summary && (
                    <p className="text-xs text-slate-400 line-clamp-1">
                      {lecture.summary}
                    </p>
                  )}

                  <div className="flex items-center gap-2 flex-wrap pt-1">
                    <span className="text-[11px] font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-slate-700/60 flex items-center gap-1">
                      <Layers size={11} className="text-indigo-400" />
                      {conceptCount} Concepts
                    </span>
                    <span className="text-[11px] font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-slate-700/60 flex items-center gap-1">
                      <Share2 size={11} className="text-amber-400" />
                      {edgeCount} Graph Edges
                    </span>
                    {sectionCount > 0 && (
                      <span className="text-[11px] font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-slate-700/60 flex items-center gap-1">
                        <FileText size={11} className="text-emerald-400" />
                        {sectionCount} Sections
                      </span>
                    )}
                    <span className="text-[11px] font-mono text-slate-500 truncate max-w-[220px]">
                      {lecture.url}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
                  <button
                    onClick={(e) => handleDelete(e, lecture.id)}
                    disabled={deletingId === lecture.id}
                    title="Delete Lecture Record"
                    className="p-2 text-slate-500 hover:text-rose-400 bg-slate-800/60 hover:bg-slate-800 rounded-lg transition"
                  >
                    <Trash2 size={15} />
                  </button>
                  <button
                    onClick={() => onLoadLecture(lecture)}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600/20 hover:bg-indigo-600 text-indigo-300 hover:text-white text-xs font-semibold rounded-lg border border-indigo-500/30 transition"
                  >
                    <span>Open Analysis</span>
                    <ArrowRight size={13} />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
