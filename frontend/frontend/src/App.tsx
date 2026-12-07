import { useState } from "react";
import "./App.css";

// Backend base URL, baked in at build time. Empty locally, so requests go to
// "/api" and the Vite dev proxy forwards them to localhost:8000.
const API_URL = import.meta.env.VITE_API_URL ?? "";

// TODO: replace with the logged-in user's ID once auth exists.
const USER_ID = 1;

function App() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_URL}/api`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: USER_ID, query }),
      });

      if (!res.ok) throw new Error(`Server responded ${res.status}`);
      const data: { answer: string } = await res.json();
      setAnswer(data.answer);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <form onSubmit={handleSubmit}>
        <textarea value={query} onChange={(e) => setQuery(e.target.value)} />
        <button type="submit" disabled={loading || !query.trim()}>
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>
      {error && <p style={{ color: "red" }}> {error}</p>}
      {answer && <p>{answer}</p>}
    </main>
  );
}

export default App;
