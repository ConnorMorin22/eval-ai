"use client";

import { useEffect, useState } from "react";
import { call, day, useToken, type Framework, type Project } from "@/lib/api";
import { CopyLink } from "@/lib/copy-link";
import { Cases, Criteria } from "./sections";

export default function Fde() {
  const token = useToken();
  const [project, setProject] = useState<Project | null>(null);
  const [framework, setFramework] = useState<Framework | null>(null);
  const [expertUrl, setExpertUrl] = useState("");
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    if (token === null) return;
    (async () => {
      const found: Project = await (await call("/project", token)).json();
      if (found.role !== "fde") throw new Error("This is the expert’s link. Open the FDE link instead.");
      setProject(found);
      if (found.state === "ready") setFramework(await (await call("/framework", token)).json());
    })().catch((e: Error) => setError(e.message));
  }, [token]);

  async function act(action: () => Promise<void>) {
    setActionError("");
    await action().catch((e: Error) => setActionError(e.message));
  }

  const download = () =>
    act(async () => {
      const response = await call(`/framework/versions/${framework!.number}/export`, token!);
      const url = URL.createObjectURL(await response.blob());
      const link = Object.assign(document.createElement("a"), {
        href: url,
        download: `eval-package-v${framework!.number}.zip`,
      });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    });

  const replaceLink = () =>
    act(async () => {
      if (!confirm("Replace the expert’s link? The current one stops working immediately.")) return;
      const response = await call("/project/expert-link", token!, { method: "POST" });
      setExpertUrl((await response.json()).expert_url);
    });

  if (error) return <main><p className="error" role="alert">{error}</p></main>;
  if (!project) return <main><p className="soft">Loading…</p></main>;

  const c = framework?.content;
  const calibration = framework?.calibration;
  return (
    <main>
      <div className="top">
        <div>
          <h1>{project.name}</h1>
          <p>{c ? c.task.summary : "This project has no framework yet."}</p>
          <p className="soft">Both links stop working on {day(project.expires_at)}.</p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button className="plain" onClick={replaceLink}>Replace expert link</button>
          {framework && <button onClick={download}>Export version {framework.number}</button>}
        </div>
      </div>
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {expertUrl && <CopyLink id="new-expert" label="New expert link. It is shown only once." url={expertUrl} />}

      {c && framework && (
        <>
          <dl className="facts">
            <div><dt>Cases</dt><dd>{c.cases.length}</dd></div>
            <div><dt>Confirmed by the expert</dt><dd>{c.cases.filter((k) => k.status === "confirmed").length}</dd></div>
            <div><dt>For tuning / measuring</dt><dd>{c.cases.filter((k) => k.split === "dev").length} / {c.cases.filter((k) => k.split === "test").length}</dd></div>
            <div><dt>Criteria</dt><dd>{c.criteria.length}</dd></div>
          </dl>

          <h2>Do the graders match the expert?</h2>
          {calibration ? (
            <>
              <p>
                {Object.entries(calibration.counts).map(([split, n]) => `${n.agree} of ${n.total} ${split} samples agree`).join(", ")}.{" "}
                {calibration.false_passes.length
                  ? `The graders passed these samples that the expert failed: ${calibration.false_passes.join(", ")}.`
                  : "The graders passed no sample that the expert failed."}
              </p>
              <p className="soft">These samples can expose a bad grader. They can’t prove a good one.</p>
            </>
          ) : (
            <p>Not checked yet. After you export, run <code>python -m evalkit calibrate</code> before you rely on a result.</p>
          )}

          <h2>Risks, most harmful first</h2>
          <ol className="rows">
            {[...c.risks].sort((a, b) => a.rank - b.rank).map((r) => (
              <li key={r.id} className="row">
                <span className="id">{r.id}</span>
                <span><strong>{r.statement}</strong><br />{r.harm}</span>
                <span className={r.critical ? "tag critical" : "tag"}>{r.critical ? "Never acceptable" : "Tolerable"}</span>
              </li>
            ))}
          </ol>

          <Criteria criteria={c.criteria} graders={c.graders} />
          <Cases cases={c.cases} />

          <h2>Starter agent</h2>
          <p className="soft">{c.agent.model}, {c.agent.effort} effort. It also receives the policy text.</p>
          <div className="panel"><pre>{c.agent.prompt}</pre></div>

          <h2>Known gaps</h2>
          <ul>{c.gaps.map((g) => <li key={g.description}>{g.description}</li>)}</ul>
        </>
      )}
    </main>
  );
}
