import { useState } from "react";

export default function App() {
  const [section, setSection] = useState("new");
  const [url, setUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  // 🔥 ANALYZE LECTURE
  const generateNotes = async () => {
    if (!url) {
      alert("Paste YouTube URL");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/transcribe",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ url }),
        }
      );

      const data = await response.json();

      const newNotes = data.notes || data.transcript;

      setNotes(newNotes);
      setHistory((prev) => [newNotes, ...prev]);

      // 👉 go to dashboard automatically
      setSection("dashboard");

    } catch (error) {
      alert("Error connecting to backend");
    }

    setLoading(false);
  };

  // 🔥 DOWNLOAD NOTES
  const downloadNotes = () => {
    const blob = new Blob([notes], { type: "text/plain" });
    const link = document.createElement("a");

    link.href = URL.createObjectURL(blob);
    link.download = "lecture_notes.txt";
    link.click();
  };

  return (
    <div className="flex min-h-screen bg-gradient-to-br from-[#020617] to-[#000814] text-white">

      {/* ================= SIDEBAR ================= */}
      <div className="w-64 bg-[#020617] p-6 border-r border-gray-800">

        <h1 className="text-xl font-bold mb-10">
          AI Lecture
        </h1>

        <nav className="space-y-4">

          <button onClick={() => setSection("dashboard")}
            className="block w-full text-left hover:text-blue-400">
            Dashboard
          </button>

          <button onClick={() => setSection("new")}
            className="block w-full text-left hover:text-blue-400">
            New Lecture
          </button>

          <button onClick={() => setSection("graph")}
            className="block w-full text-left hover:text-blue-400">
            Learning Graph
          </button>

          <button onClick={() => setSection("downloads")}
            className="block w-full text-left hover:text-blue-400">
            Downloaded Notes
          </button>

          <button onClick={() => setSection("settings")}
            className="block w-full text-left hover:text-blue-400">
            Settings
          </button>

        </nav>
      </div>

      {/* ================= MAIN CONTENT ================= */}
      <div className="flex-1 p-10">

        {/* ========= NEW LECTURE ========= */}
        {section === "new" && (
          <>
            <h2 className="text-3xl font-bold mb-6">
              Add New Lecture
            </h2>

            <div className="bg-[#0b1220] p-6 rounded-xl max-w-2xl">

              <input
                type="text"
                placeholder="Paste YouTube link"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="w-full p-3 bg-[#020617] rounded border border-gray-700"
              />

              <button
                onClick={generateNotes}
                className="mt-4 bg-blue-600 px-6 py-2 rounded hover:bg-blue-500"
              >
                Analyze Lecture
              </button>

              {loading && (
                <p className="mt-4 text-gray-400 animate-pulse">
                  🤖 AI analyzing lecture...
                </p>
              )}

            </div>
          </>
        )}

        {/* ========= DASHBOARD ========= */}
        {section === "dashboard" && (
          <>
            <h2 className="text-3xl font-bold mb-6">
              Dashboard
            </h2>

            {!notes ? (
              <p className="text-gray-400">
                No lecture analyzed yet.
              </p>
            ) : (
              <div className="bg-[#0b1220] p-6 rounded-xl">

                <h3 className="text-xl font-semibold mb-4">
                  Current Lecture Notes
                </h3>

                <pre className="whitespace-pre-wrap text-gray-200">
                  {notes}
                </pre>

                <button
                  onClick={downloadNotes}
                  className="mt-6 bg-green-600 px-5 py-2 rounded hover:bg-green-500"
                >
                  Download Notes
                </button>

              </div>
            )}
          </>
        )}

        {/* ========= LEARNING GRAPH ========= */}
        {section === "graph" && (
          <>
            <h2 className="text-3xl font-bold mb-6">
              Learning Graph
            </h2>

            <div className="bg-[#0b1220] p-10 rounded-xl text-center text-gray-400">
              Interactive knowledge graph coming soon 🚀
            </div>
          </>
        )}

        {/* ========= DOWNLOADED NOTES ========= */}
        {section === "downloads" && (
          <>
            <h2 className="text-3xl font-bold mb-6">
              Downloaded Notes
            </h2>

            {history.length === 0 ? (
              <p className="text-gray-400">
                No notes generated yet.
              </p>
            ) : (
              history.map((item, index) => (
                <div
                  key={index}
                  className="bg-[#0b1220] p-4 rounded-xl mb-4"
                >
                  <pre className="whitespace-pre-wrap">
                    {item}
                  </pre>
                </div>
              ))
            )}
          </>
        )}

        {/* ========= SETTINGS ========= */}
        {section === "settings" && (
          <>
            <h2 className="text-3xl font-bold mb-6">
              Settings
            </h2>

            <div className="bg-[#0b1220] p-6 rounded-xl text-gray-400">
              App settings panel coming soon ⚙️
            </div>
          </>
        )}

      </div>
    </div>
  );
}
