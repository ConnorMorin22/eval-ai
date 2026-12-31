"use client";

import { useState } from "react";
import { call, day, type Links } from "@/lib/api";
import { CopyLink } from "@/lib/copy-link";

export default function Start() {
  const [name, setName] = useState("Claims triage");
  const [links, setLinks] = useState<Links | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = JSON.stringify({ name, demo: "completed" });
      setLinks(await (await call("/projects", undefined, { method: "POST", body })).json());
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  return (
    <main className="start">
      <div>
        <h1>Turn an expert’s judgment into an agent you can test</h1>
        <p>
          Eval AI gives your team a starter agent and the tests that check it, built from what a
          domain expert knows.
        </p>
        <p className="soft">
          This early version creates a finished insurance claims example, written by hand. You can
          read it, export it and run it on your own machine. The expert interview comes later.
        </p>
      </div>
      <section className="panel" aria-live="polite">
        {links ? (
          <>
            <h2 style={{ marginTop: 0 }}>Save both links now</h2>
            <p>They are shown only once, and a lost FDE link can’t be recovered. They work until {day(links.expires_at)}.</p>
            <CopyLink id="fde" label="Your link (FDE)" url={links.fde_url} />
            <CopyLink id="expert" label="Link for the expert" url={links.expert_url} />
            <a href={links.fde_url}>Open the project</a>
          </>
        ) : (
          <form onSubmit={create}>
            <div>
              <label htmlFor="name">Project name</label>
              <input id="name" value={name} maxLength={120} required onChange={(e) => setName(e.target.value)} />
            </div>
            <button disabled={busy}>{busy ? "Creating…" : "Create the claims example"}</button>
            {error && <p className="error">{error}</p>}
          </form>
        )}
      </section>
    </main>
  );
}
