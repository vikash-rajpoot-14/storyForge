import { useState } from "react";
import { useAuth } from "react-oidc-context";

const API = import.meta.env.VITE_API_URL;

async function post(path, body, token) {
  const response = await fetch(API + path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  });
  if (response.status === 401) throw new Error("Your login has expired. Sign out and sign in again.");
  if (!response.ok) throw new Error(`Server returned ${response.status}`);
  return response;
}

export default function App() {
  const auth = useAuth();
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
      const response = await post("/ideas", { channel }, auth.user?.access_token);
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
      const response = await post("/script", { channel, idea }, auth.user?.access_token);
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

  if (auth.isLoading) return <p className="loading">Loading...</p>;

  if (!auth.isAuthenticated) {
    return (
      <main className="login">
        <h1>StoryForge</h1>
        <p className="tagline">Story ideas and scripts for your YouTube channels.</p>
        {auth.error && <p className="error" role="alert">Login problem: {auth.error.message}</p>}
        <button className="primary" onClick={() => auth.signinRedirect()}>Sign in</button>
      </main>
    );
  }

  return (
    <main>
      <header>
        <h1>StoryForge</h1>
        <div className="account">
          <span>{auth.user?.profile.email}</span>
          <button onClick={() => auth.removeUser()}>Sign out</button>
        </div>
      </header>

      <div className="controls">
        <select aria-label="Channel" value={channel} onChange={(e) => setChannel(e.target.value)}>
          <option>Manhwa Verse</option>
          <option>Dharma Tales</option>
          <option>Small Stories</option>
        </select>
        <button className="primary" onClick={getIdeas} disabled={busy}>
          {busy ? "Working..." : "Give me ideas"}
        </button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}

      <div className="ideas">
        {ideas.map((idea, index) => (
          <button
            key={index}
            className={idea === selected ? "idea selected" : "idea"}
            onClick={() => writeScript(idea)}
            disabled={busy}
          >
            {idea}
          </button>
        ))}
      </div>

      {selected && (
        <article>
          <h2>{selected}</h2>
          <p className="script">{script || (busy ? "Writing..." : "")}</p>
        </article>
      )}
    </main>
  );
}