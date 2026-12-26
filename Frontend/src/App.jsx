import { useState } from "react";

const API = "http://localhost:8001";

async function post(path, body) {
  const response = await fetch(API + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`Server returned ${response.status}`);
  return response;
}

export default function App() {
  const [channel, setChannel] = useState("Manhwa Verse");
  const [ideas, setIdeas] = useState([]);
  const [selected, setSelected] = useState("");
  const [script, setScript] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function getIdeas() {
    setBusy(true);
    setError("");
    setSelected("");
    setScript("");
    try {
      const response = await post("/ideas", { channel });
      const data = await response.json();
      setIdeas(data.ideas);
      if (data.ideas.length === 0) setError("No ideas came back. Try again.");
    } catch (err) {
      setError(`Something went wrong: ${err.message}`);
    } finally {
      setBusy(false);
    }
  }

  async function writeScript(idea) {
    setBusy(true);
    setError("");
    setSelected(idea);
    setScript("");
    try {
      const response = await post("/script", { channel, idea });
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const text = decoder.decode(value, { stream: true });
        setScript((old) => old + text);
      }
    } catch (err) {
      setError(`Something went wrong: ${err.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>StoryForge</h1>
      <select value={channel} onChange={(e) => setChannel(e.target.value)}>
        <option>Manhwa Verse</option>
        <option>Dharma Tales</option>
        <option>Small Stories</option>
      </select>
      <button onClick={getIdeas} disabled={busy}>
        {busy ? "Working..." : "Give me ideas"}
      </button>
      {error && <p>{error}</p>}
      {ideas.map((idea, index) => (
        <p key={index}>
          <button onClick={() => writeScript(idea)} disabled={busy}>
            {idea}
          </button>
        </p>
      ))}
      {selected && <h2>{selected}</h2>}
      <p style={{ whiteSpace: "pre-wrap" }}>{script}</p>
    </main>
  );
}