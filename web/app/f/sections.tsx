import { useState } from "react";
import type { Case, Criterion, Grader } from "@/lib/api";

const words = (s: string) => s.replaceAll("_", " ");
const show = (v: unknown) => (typeof v === "string" ? words(v) : JSON.stringify(v));

function describe(g: Grader): string {
  const c = g.config;
  switch (g.type) {
    case "schema_valid": return "Every field is present and has an allowed value";
    case "field_equals_reference": return `${words(String(c.field))} equals the reference answer`;
    case "number_within": return `${words(String(c.field))} is within ${c.tolerance} of the reference answer`;
    case "field_in_set": return `${words(String(c.field))} is one of ${JSON.stringify(c.allowed)}`;
    case "text_matches": return `${words(String(c.field))} ${c.should_match ? "contains" : "does not contain"} the pattern ${c.pattern}`;
    case "word_count": return `${words(String(c.field))} has ${c.min} to ${c.max} words`;
    default: return `Model judge: ${c.question}`;
  }
}

export function Criteria({ criteria, graders }: { criteria: Criterion[]; graders: Grader[] }) {
  return (
    <>
      <h2>Criteria</h2>
      <ul className="rows">
        {criteria.map((c) => (
          <li key={c.id}>
            <div className="row">
              <span className="id">{c.id}</span>
              <strong>{c.statement}</strong>
              <span className={`tag ${c.severity}`}>{c.severity}</span>
            </div>
            <details>
              <summary>Examples, checks and sources</summary>
              <dl>
                <dt>Passes</dt><dd>{c.pass_example}</dd>
                <dt>Fails</dt><dd>{c.fail_example}</dd>
                <dt>Checked by</dt>
                <dd>{graders.filter((g) => g.criterion_id === c.id).map((g) => <div key={g.id}>{describe(g)}</div>)}</dd>
                <dt>Sources</dt>
                <dd>{c.sources.map((s) => <div key={s.id + s.quote}>“{s.quote}” ({s.kind === "turn" ? "expert answer" : s.kind}, {s.id})</div>)}</dd>
              </dl>
            </details>
          </li>
        ))}
      </ul>
    </>
  );
}

export function Cases({ cases }: { cases: Case[] }) {
  const [split, setSplit] = useState("all");
  const [status, setStatus] = useState("all");
  const shown = cases.filter((c) => (split === "all" || c.split === split) && (status === "all" || c.status === status));
  return (
    <>
      <h2>Cases</h2>
      <p className="soft">Unconfirmed cases have a reference answer that no expert has checked.</p>
      <div className="filters">
        <label>Use
          <select value={split} onChange={(e) => setSplit(e.target.value)}>
            <option value="all">All</option><option value="dev">Tuning (dev)</option><option value="test">Measuring (test)</option>
          </select>
        </label>
        <label>Answer
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="all">All</option><option value="confirmed">Confirmed</option><option value="unconfirmed">Unconfirmed</option>
          </select>
        </label>
      </div>
      {shown.length === 0 && <p>No cases match these filters.</p>}
      <ul className="rows">
        {shown.map((c) => (
          <li key={c.id}>
            <div className="row">
              <span className="id">{c.id}</span>
              <strong>{c.tags.map(words).join(", ")}</strong>
              <span className="tag">{show(c.reference?.decision ?? "no reference")} · {c.status} · {c.split}</span>
            </div>
            <details>
              <summary>Claim and reference answer</summary>
              <dl>
                <dt>Claim</dt><dd><pre>{c.input}</pre></dd>
                <dt>Reference</dt>
                <dd>{Object.entries(c.reference ?? {}).map(([k, v]) => <div key={k}>{words(k)}: {show(v)}</div>)}</dd>
                <dt>Criteria</dt><dd>{c.criterion_ids.join(", ")}</dd>
              </dl>
            </details>
          </li>
        ))}
      </ul>
    </>
  );
}
