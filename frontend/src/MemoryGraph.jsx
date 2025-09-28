import React, { useRef, useEffect, useState, useCallback } from "react";
import { Network, DataSet } from "vis-network/standalone";

const BACKEND = "http://127.0.0.1:8000";

export default function MemoryGraph({ userId, setAiResponse }) {
  const networkRef = useRef(null);
  const [contextMenu, setContextMenu] = useState(null);
  const [networkInstance, setNetworkInstance] = useState(null);

  // Graph options
  const options = {
    nodes: {
      shape: "dot",
      size: 20,
      font: { color: "#f8fafc", size: 14 },
      borderWidth: 2,
      color: {
        background: "#38bdf8",
        border: "#818cf8",
        highlight: { background: "#22d3ee", border: "#4f46e5" },
      },
    },
    edges: {
      color: { color: "#818cf8" },
      width: 2,
      smooth: true,
    },
    physics: {
      stabilization: true,
      barnesHut: { gravitationalConstant: -20000 },
    },
  };

  // Fetch graph data
  const fetchMemory = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await fetch(`${BACKEND}/memory?user_id=${userId}`);
      const data = await res.json();

      if (res.ok && networkRef.current) {
        const currentData = {
          nodes: new DataSet(data.nodes),
          edges: new DataSet(data.edges),
        };

        let network = networkInstance;
        if (!network) {
          network = new Network(networkRef.current, currentData, options);
          setNetworkInstance(network);
        } else {
          network.setData(currentData);
        }

        // Attach right-click context menu
        if (!network.__listeners_attached) {
          network.on("oncontext", (params) => {
            params.event.preventDefault();
            const nodeId = network.getNodeAt(params.pointer.DOM);

            if (nodeId) {
              setContextMenu({
                mouseX: params.event.clientX,
                mouseY: params.event.clientY,
                nodeId,
              });
            } else {
              setContextMenu(null);
            }
          });
          network.__listeners_attached = true;
        }
      }
    } catch (e) {
      console.error("Memory fetch error", e);
    }
  }, [userId, networkInstance]);

  // Auto-refresh every 10s
  useEffect(() => {
    fetchMemory();
    const interval = setInterval(fetchMemory, 10000);
    return () => clearInterval(interval);
  }, [fetchMemory]);

  // Global click closes menu
  useEffect(() => {
    const handleGlobalClick = () => setContextMenu(null);
    document.addEventListener("click", handleGlobalClick);
    return () => document.removeEventListener("click", handleGlobalClick);
  }, []);

  // Delete all notes
  const handleDeleteAll = async () => {
    if (!userId) return;
    try {
      const res = await fetch(`${BACKEND}/reset_all`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId }),
      });
      if (res.ok) {
        alert(`All notes deleted for user: ${userId}`);
        fetchMemory();
      } else {
        const errorData = await res.json();
        alert("Deletion failed: " + (errorData.error || res.statusText));
      }
    } catch (e) {
      console.error("Delete all error:", e);
    } finally {
      setContextMenu(null);
    }
  };

  // Delete one node
  const handleDeleteNode = async (nodeId) => {
    if (!nodeId || nodeId === userId) {
      alert("Cannot delete the user node.");
      setContextMenu(null);
      return;
    }
    try {
      const res = await fetch(`${BACKEND}/delete_node`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, doc_id: nodeId }),
      });
      if (res.ok) {
        alert(`Deleted note: ${nodeId}`);
        fetchMemory();
      } else {
        const errorData = await res.json();
        alert("Deletion failed: " + (errorData.error || res.statusText));
      }
    } catch (e) {
      console.error("Delete node error:", e);
    } finally {
      setContextMenu(null);
    }
  };

  // Quiz one node
  const handleQuizNode = async (nodeId) => {
    if (!nodeId || nodeId === userId) return;
    setAiResponse("Generating quiz...");
    try {
      const res = await fetch(`${BACKEND}/quiz_node`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, doc_id: nodeId }),
      });
      const data = await res.json();
      if (res.ok) {
        const responseText = data.text || JSON.stringify(data, null, 2);
        setAiResponse(responseText);
      } else {
        const errorText = "Quiz failed: " + (data.error || res.statusText);
        setAiResponse(errorText);
        alert(errorText);
      }
    } catch (e) {
      console.error("Quiz node error:", e);
      const errorText = "Could not connect to backend.";
      setAiResponse(errorText);
      alert(errorText);
    } finally {
      setContextMenu(null);
    }
  };

  return (
    <>
      <div
        ref={networkRef}
        style={{
          height: "400px",
          background: "rgba(0,0,0,0.3)",
          marginTop: "1rem",
          borderRadius: "18px",
        }}
      ></div>

      {contextMenu && (
        <div
          className="context-menu"
          style={{ top: contextMenu.mouseY, left: contextMenu.mouseX }}
          onContextMenu={(e) => e.preventDefault()}
        >
          <div
            style={{
              padding: "6px 12px",
              borderBottom: "1px solid #475569",
              color: "#94a3b8",
              fontSize: "0.8rem",
              marginBottom: "4px",
            }}
          >
            Node:{" "}
            {contextMenu.nodeId === userId
              ? "User Profile"
              : contextMenu.nodeId.split("_")[0]}
          </div>

          <button
            onClick={() => handleQuizNode(contextMenu.nodeId)}
            disabled={contextMenu.nodeId === userId}
            style={{ color: "#38bdf8" }}
          >
            📝 Quiz this Node
          </button>

          <button
            onClick={() => handleDeleteNode(contextMenu.nodeId)}
            disabled={contextMenu.nodeId === userId}
            style={{
              color: contextMenu.nodeId === userId ? "#475569" : "#f87171",
            }}
          >
            🗑️ Delete Selected Note
          </button>

          <button onClick={handleDeleteAll}>❌ Delete All User Notes</button>
        </div>
      )}
    </>
  );
}
