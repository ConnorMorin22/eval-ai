"use client";

import { useEffect, useState } from "react";
import { call, useToken, type Project } from "@/lib/api";

export default function Expert() {
  const token = useToken();
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (token === null) return;
    call("/project", token)
      .then((r) => r.json())
      .then(setProject, (e: Error) => setError(e.message));
  }, [token]);

  return (
    <main>
      {error ? (
        <p className="error" role="alert">{error}</p>
      ) : project ? (
        <>
          <h1>{project.name}</h1>
          <p>There is nothing for you to do yet. When the interview is ready, this link will open it.</p>
        </>
      ) : (
        <p className="soft">Loading…</p>
      )}
    </main>
  );
}
