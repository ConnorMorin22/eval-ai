"use client";

import { useState } from "react";

export function CopyLink({ id, label, url }: { id: string; label: string; url: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      (document.getElementById(id) as HTMLInputElement).select();
    }
  }
  return (
    <>
      <label htmlFor={id}>{label}</label>
      <div className="link">
        <input id={id} readOnly value={url} onFocus={(e) => e.target.select()} />
        <button type="button" className="plain" onClick={copy}>{copied ? "Copied" : "Copy"}</button>
      </div>
    </>
  );
}
