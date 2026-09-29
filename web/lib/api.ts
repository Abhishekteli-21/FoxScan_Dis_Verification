import type { RunResult, Credits } from "./types";

export async function getCredits(): Promise<Credits | null> {
  try {
    const r = await fetch("/api/credits", { cache: "no-store" });
    if (!r.ok) return null;
    return (await r.json()) as Credits;
  } catch {
    return null;
  }
}

export async function startProcess(files: File[], threshold: number): Promise<string> {
  const fd = new FormData();
  files.forEach((f) => fd.append("files", f));
  fd.append("threshold", String(threshold));
  const r = await fetch("/api/process", { method: "POST", body: fd });
  if (!r.ok) throw new Error((await safeMsg(r)) || "Upload failed. Is the backend running?");
  const j = await r.json();
  return j.job_id as string;
}

export interface JobState {
  status: "running" | "done" | "error";
  progress?: { files_done?: number; files_total?: number; current_file?: string; message?: string };
  result?: RunResult;
  error?: string;
}

export async function pollJob(jobId: string): Promise<JobState> {
  const r = await fetch(`/api/jobs/${jobId}`, { cache: "no-store" });
  if (!r.ok) throw new Error("Lost connection to the processing job.");
  return (await r.json()) as JobState;
}

export function downloadUrl(jobId: string, kind: string): string {
  return `/api/download/${jobId}/${kind}`;
}

async function safeMsg(r: Response): Promise<string> {
  try {
    const j = await r.json();
    return j.detail || "";
  } catch {
    return "";
  }
}
