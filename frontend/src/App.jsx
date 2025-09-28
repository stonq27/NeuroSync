// src/App.jsx
import React, { useState, useRef } from "react";
import "./App.css";
import MemoryGraph from "./MemoryGraph";

const BACKEND = "http://127.0.0.1:8000";

function useTTS() {
  const synth = window.speechSynthesis;
  const speakingRef = useRef(false);

  const speak = (text) => {
    if (!("speechSynthesis" in window)) return;
    if (synth.speaking) synth.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.0;
    utter.pitch = 1.0;
    synth.speak(utter);
  };

  const stop = () => {
    if ("speechSynthesis" in window) synth.cancel();
  };

  return { speak, stop, speakingRef };
}

export default function App() {
  const [file, setFile] = useState(null);
  const [uploadedIds, setUploadedIds] = useState([]);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("chat");
  const [answer, setAnswer] = useState("");
  const [structured, setStructured] = useState(null);
  const [loading, setLoading] = useState(false);
  const [userId, setUserId] = useState("alex123");
  const [aiResponse, setAiResponse] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const { speak, stop } = useTTS();

  async function uploadNote() {
    if (!file) {
      alert("Pick a file first.");
      return;
    }
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", file.name.replace(/\.[^/.]+$/, ""));
      fd.append("user_id", userId);

      const res = await fetch(`${BACKEND}/process`, {
        method: "POST",
        body: fd,
      });
      const data = await res.json();
      if (res.ok) {
        setUploadedIds((prev) => [...data.ids, ...prev]);
        alert(data.message);
      } else {
        alert("Upload error: " + (data.error || res.statusText));
      }
    } catch (e) {
      console.error(e);
      alert("Upload failed. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }

  async function askQuestion() {
    if (!question || question.length < 3) {
      alert("Type a question (3+ characters).");
      return;
    }
    setLoading(true);
    setAnswer("");
    setStructured(null);
    try {
      if (mode === "search") {
        // 🔎 Directly hit the search API
        const res = await fetch(
          `${BACKEND}/search?q=${encodeURIComponent(question)}&user_id=${encodeURIComponent(userId)}`
        );
        const data = await res.json();
        if (!res.ok) {
          setAnswer(`Search error: ${data.error || res.statusText}`);
        } else {
          setAnswer(data.answer || JSON.stringify(data, null, 2));
        }
        return;
      }

      if (mode === "chat") {
        // 💬 Use chat endpoint for natural conversation
        const fd = new FormData();
        fd.append("user_id", userId);
        fd.append("message", question);

        const res = await fetch(`${BACKEND}/chat`, {
          method: "POST",
          body: fd,
        });
        const data = await res.json();
        if (!res.ok) {
          setAnswer(`Chat error: ${data.error || res.statusText}`);
        } else {
          setAnswer(data.reply);
          setChatHistory(data.history || []);
        }
        return;
      }

      // 🧠 Default: use NeuroSync memory for structured modes
      const fd = new FormData();
      fd.append("text", question);
      fd.append("user_id", userId);
      fd.append("mode", mode);

      const res = await fetch(`${BACKEND}/process`, {
        method: "POST",
        body: fd,
      });
      const data = await res.json();
      if (!res.ok) {
        setAnswer(`Error: ${data.error || res.statusText}`);
        return;
      }

      if (data.json) {
        setStructured(data.json);
        setAnswer(data.json.summary || JSON.stringify(data.json, null, 2));
      } else {
        setAnswer(data.answer || JSON.stringify(data, null, 2));
      }
    } catch (e) {
      console.error(e);
      setAnswer("⚠️ Could not reach the backend.");
    } finally {
      setLoading(false);
    }
  }

  const onCopyAnswer = async () => {
    try {
      await navigator.clipboard.writeText(answer);
      alert("Copied answer");
    } catch {
      alert("Copy failed");
    }
  };

  const onCopyAiResponse = async () => {
    try {
      await navigator.clipboard.writeText(aiResponse);
      alert("Copied AI response");
    } catch {
      alert("Copy failed");
    }
  };

  const clearAiResponse = () => {
    setAiResponse("");
  };

  // 🔧 Backend utility buttons
  async function checkHealth() {
    try {
      const res = await fetch(`${BACKEND}/health`);
      const data = await res.json();
      alert("Health: " + JSON.stringify(data));
    } catch (e) {
      alert("Health check failed: " + e.message);
    }
  }

  async function resetMemory() {
    await fetch(`${BACKEND}/reset`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId }),
    });
    alert("Memory reset for " + userId);
  }

  async function resetAll() {
    await fetch(`${BACKEND}/reset_all`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId }),
    });
    alert("ALL memory wiped for " + userId);
  }

  return (
    <div className="app">
      <header className="hero">
        <div className="hero-left">
          <div className="logo-circle">🧠</div>
          <div>
            <h1>NeuroSync</h1>
            <p className="tagline">Your AI Brain Twin — Research, Learn, Remember</p>
          </div>
        </div>
        <div className="hero-right">
          <div className="user">
            User:{" "}
            <input
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              className="user-input"
              placeholder="Enter user ID"
            />
          </div>
        </div>
      </header>

      <main className="container">
        <section className="panel">
          <h2>Upload Notes</h2>
          <div className="upload-row">
            <input
              type="file"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              accept=".txt,.md,.pdf,.jpg,.jpeg,.png"
            />
            <button onClick={uploadNote} disabled={loading || !file}>
              {loading ? "Uploading..." : "Upload"}
            </button>
          </div>
          {uploadedIds.length > 0 && (
            <div className="uploaded-list">
              <strong>Uploaded chunks / doc IDs:</strong>
              <ul>
                {uploadedIds.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <section className="panel">
          <h2>Ask NeuroSync</h2>
          <textarea
            className="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask anything - chat naturally, request research, flashcards, quizzes, or study plans..."
            rows={4}
          />
          <div className="controls">
            <div className="modes">
              <label>
                <input
                  type="radio"
                  checked={mode === "chat"}
                  onChange={() => setMode("chat")}
                />
                💬 Chat
              </label>
              <label>
                <input
                  type="radio"
                  checked={mode === "research"}
                  onChange={() => setMode("research")}
                />
                🔍 Research
              </label>
              <label>
                <input
                  type="radio"
                  checked={mode === "flashcards"}
                  onChange={() => setMode("flashcards")}
                />
                📚 Flashcards
              </label>
              <label>
                <input
                  type="radio"
                  checked={mode === "quiz"}
                  onChange={() => setMode("quiz")}
                />
                🎯 Quiz
              </label>
              <label>
                <input
                  type="radio"
                  checked={mode === "plan"}
                  onChange={() => setMode("plan")}
                />
                📝 Study Plan
              </label>
              <label>
                <input
                  type="radio"
                  checked={mode === "search"}
                  onChange={() => setMode("search")}
                />
                🌐 Search Web
              </label>
            </div>
            <div className="actions">
              <button onClick={askQuestion} disabled={loading}>
                {loading ? "Thinking..." : "Ask"}
              </button>
              <button
                onClick={() => {
                  setQuestion("");
                  setAnswer("");
                  setStructured(null);
                }}
              >
                Clear
              </button>
              {/* ✅ Backend Buttons */}
              <button onClick={checkHealth}>🩺 Health</button>
              <button onClick={resetMemory}>🧹 Reset Memory</button>
              <button onClick={resetAll}>⚠️ Reset ALL</button>
            </div>
          </div>

          <div className="result">
            {loading && <div className="loader">NeuroSync is researching...</div>}

            {!loading && answer && (
              <div className="answer-card">
                <div className="answer-header">
                  <h3>Answer</h3>
                  <div className="answer-actions">
                    <button onClick={() => speak(answer)}>🔊 Play</button>
                    <button onClick={stop}>⏹ Stop</button>
                    <button onClick={onCopyAnswer}>📋 Copy</button>
                  </div>
                </div>

                <div className="answer-body">
                  <pre className="answer-pre">{answer}</pre>
                </div>

                {structured && structured.flashcards && (
                  <div className="flashcards">
                    <h4>Flashcards</h4>
                    <div className="cards-grid">
                      {structured.flashcards.map((fc, i) => (
                        <div key={i} className="card-mini">
                          <div className="q">{fc.q}</div>
                          <details>
                            <summary>Show answer</summary>
                            <div className="a">{fc.a}</div>
                          </details>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {structured && structured.plan && (
                  <div className="plan">
                    <h4>Study Plan</h4>
                    <ol>
                      {structured.plan.map((step, idx) => (
                        <li key={idx}>{step}</li>
                      ))}
                    </ol>
                  </div>
                )}
              </div>
            )}
          </div>
        </section>

        {/* Memory Graph Section */}
        <section className="panel">
          <h2>Memory Graph</h2>
          <MemoryGraph userId={userId} setAiResponse={setAiResponse} />

          {/* AI Response Box for Memory Graph */}
          {aiResponse && (
            <div className="response-box">
              <div className="response-header">
                <h4>AI Response</h4>
                <div className="response-actions">
                  <button onClick={() => speak(aiResponse)}>🔊 Play</button>
                  <button onClick={stop}>⏹ Stop</button>
                  <button onClick={onCopyAiResponse}>📋 Copy</button>
                  <button onClick={clearAiResponse}>🗑 Clear</button>
                </div>
              </div>
              <textarea
                value={aiResponse}
                readOnly
                className="ai-response"
                placeholder="AI responses from Memory Graph will appear here..."
              />
            </div>
          )}
        </section>

        {/* Chat History Display */}
        {chatHistory.length > 0 && mode === "chat" && (
          <section className="panel">
            <h2>Conversation History</h2>
            <div className="chat-container">
              {chatHistory.slice(-6).map((msg, idx) => (
                <div key={idx} className={`chat-message ${msg.role}`}>
                  <strong>{msg.role === 'user' ? 'You' : 'NeuroSync'}:</strong> {msg.content}
                </div>
              ))}
            </div>
          </section>
        )}
      </main>

      <footer className="footer">
        <div>Made with ⚡ for hackUMBC — Your AI Brain Twin is ready!</div>
      </footer>
    </div>
  );
}