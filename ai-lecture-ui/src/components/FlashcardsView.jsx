import { useState } from "react";
import { HelpCircle, ArrowLeft, ArrowRight, RotateCw, CheckCircle2 } from "lucide-react";

export default function FlashcardsView({ flashcards }) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);

  const cards = flashcards && flashcards.length > 0 ? flashcards : [];

  if (cards.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-slate-500 gap-2">
        <HelpCircle size={36} className="text-slate-600" />
        <p className="text-sm">No flashcards available for this lecture.</p>
      </div>
    );
  }

  const currentCard = cards[currentIndex];

  const handleNext = () => {
    setShowAnswer(false);
    setCurrentIndex((prev) => (prev + 1) % cards.length);
  };

  const handlePrev = () => {
    setShowAnswer(false);
    setCurrentIndex((prev) => (prev - 1 + cards.length) % cards.length);
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <HelpCircle className="text-indigo-400" size={20} />
          <h3 className="text-base font-semibold text-white">Active Recall & Revision</h3>
        </div>
        <span className="text-xs font-mono text-slate-400 bg-slate-900 border border-slate-800 px-2.5 py-1 rounded-full">
          Card {currentIndex + 1} of {cards.length}
        </span>
      </div>

      {/* Main Flashcard */}
      <div
        onClick={() => setShowAnswer(!showAnswer)}
        className="min-h-[260px] bg-gradient-to-b from-slate-900 to-slate-950 border border-slate-800 hover:border-slate-700 rounded-2xl p-8 flex flex-col justify-between cursor-pointer select-none shadow-xl transition-all relative overflow-hidden"
      >
        <div className="flex items-center justify-between text-xs font-mono text-slate-500">
          <span className="uppercase tracking-wider font-semibold text-indigo-400">
            {showAnswer ? "ANSWER" : "QUESTION"}
          </span>
          <span className="text-slate-500 flex items-center gap-1">
            <RotateCw size={12} />
            Click card to flip
          </span>
        </div>

        <div className="my-6">
          {!showAnswer ? (
            <p className="text-lg md:text-xl font-medium text-slate-100 leading-relaxed text-center">
              {currentCard.question}
            </p>
          ) : (
            <div className="space-y-2 text-center animate-in fade-in">
              <CheckCircle2 className="mx-auto text-emerald-400 mb-2" size={28} />
              <p className="text-base md:text-lg text-emerald-200 leading-relaxed font-normal">
                {currentCard.answer}
              </p>
            </div>
          )}
        </div>

        <div className="text-center text-xs text-slate-500 font-mono">
          {showAnswer ? "Click to view question" : "Click to check answer"}
        </div>
      </div>

      {/* Navigation Controls */}
      <div className="flex items-center justify-between pt-2">
        <button
          onClick={handlePrev}
          disabled={cards.length <= 1}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 text-xs font-medium rounded-lg border border-slate-700 transition"
        >
          <ArrowLeft size={14} />
          Previous
        </button>

        <button
          onClick={() => setShowAnswer(!showAnswer)}
          className="px-4 py-2 bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 text-xs font-medium rounded-lg border border-indigo-500/30 transition"
        >
          {showAnswer ? "Hide Answer" : "Reveal Answer"}
        </button>

        <button
          onClick={handleNext}
          disabled={cards.length <= 1}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 text-xs font-medium rounded-lg border border-slate-700 transition"
        >
          Next
          <ArrowRight size={14} />
        </button>
      </div>
    </div>
  );
}
