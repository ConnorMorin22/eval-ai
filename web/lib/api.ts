import { useSyncExternalStore } from "react";

export type Links = { fde_url: string; expert_url: string; expires_at: string };
export type Project = { name: string; role: "fde" | "expert"; state: string; expires_at: string };

export type Criterion = {
  id: string;
  statement: string;
  severity: "critical" | "major" | "minor";
  risk_ids: string[];
  pass_example: string;
  fail_example: string;
  sources: { kind: string; id: string; quote: string }[];
};
export type Grader = { id: string; criterion_id: string; type: string; config: Record<string, unknown> };
export type Case = {
  id: string;
  input: string;
  tags: string[];
  criterion_ids: string[];
  reference: Record<string, unknown> | null;
  status: "confirmed" | "unconfirmed";
  split: "dev" | "test";
};
export type Framework = {
  number: number;
  content: {
    task: { summary: string; input_description: string; output_description: string };
    risks: { id: string; rank: number; statement: string; harm: string; critical: boolean }[];
    criteria: Criterion[];
    cases: Case[];
    graders: Grader[];
    agent: { prompt: string; model: string; effort: string };
    scoring: { major_threshold: number; critical_trials: number; default_trials: number };
    gaps: { topic: string; description: string }[];
    open_issues: { description: string }[];
  };
  calibration: {
    counts: Record<string, { agree: number; total: number }>;
    false_passes: string[];
    judge_model: string;
  } | null;
};

export async function call(path: string, token?: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body) headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...init, headers });
  } catch {
    throw new Error("Could not reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.error?.message ?? "The server could not complete this request.");
  }
  return response;
}

function onHashChange(run: () => void) {
  window.addEventListener("hashchange", run);
  return () => window.removeEventListener("hashchange", run);
}

/** The token from the link. Null while the page is still loading. */
export function useToken(): string | null {
  return useSyncExternalStore(onHashChange, () => window.location.hash.slice(1), () => null);
}

export const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-US", { day: "numeric", month: "long", year: "numeric" });
