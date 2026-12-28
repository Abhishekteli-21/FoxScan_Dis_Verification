import type { RunResult, Credits } from "./types";

// Backend base URL the browser calls:
//  - NEXT_PUBLIC_API_BASE (Vercel env var) always wins, if set.
//  - On localhost (local dev) -> "" so next.config.ts proxies /api to the local backend.
//  - On any deployed host (e.g. *.vercel.app) -> the Render backend directly.
const RENDER_BACKEND = "https://foxscan-backend-tb4c.onrender.com";
const isLocalHost =
  typeof window !== "undefined" &&
  /^(localhost|127\.0\.0\.1|\[::1\])$/i.test(window.location.hostname);
const BASE = process.env.NEXT_PUBLIC_API_BASE || (isLocalHost ? "" : RENDER_BACKEND);

// Render's free backend sleeps after ~15 min idle; the first request then takes
// ~30-40s to wake it. Probe /api/health so the UI can show a "waking up" state
// instead of looking frozen. Resolves true once the API answers.
export async function checkHealth(timeoutMs = 50000): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/api/health`, { cache: "no-store", signal: AbortSignal.timeout(timeoutMs) });
    return r.ok;
  } catch {
    return false;
  }
}

export async function getCredits(): Promise<Credits | null> {
  try {
    const r = await fetch(`${BASE}/api/credits`, { cache: "no-store" });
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
  const r = await fetch(`${BASE}/api/process`, { method: "POST", body: fd });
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
  const r = await fetch(`${BASE}/api/jobs/${jobId}`, { cache: "no-store" });
  if (!r.ok) throw new Error("Lost connection to the processing job.");
  return (await r.json()) as JobState;
}

export function downloadUrl(jobId: string, kind: string): string {
  return `${BASE}/api/download/${jobId}/${kind}`;
}

function fallbackName(kind: string): string {
  if (kind === "zip") return "FoxScan_reports.zip";
  if (kind === "summary") return "FoxScan_summary.xlsx";
  return `FoxScan_engineer_${kind}.xlsx`;
}

/**
 * Download a report as a blob and save it via a temporary object URL, so the
 * download never navigates the page (which would trigger the beforeunload
 * "Leave site?" warning while results are held in the browser).
 */
export async function saveDownload(jobId: string, kind: string): Promise<void> {
  const r = await fetch(downloadUrl(jobId, kind), { cache: "no-store" });
  if (!r.ok) throw new Error("Download failed");
  const blob = await r.blob();
  let name = "";
  const cd = r.headers.get("content-disposition") || "";
  const m = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(cd);
  if (m) { try { name = decodeURIComponent(m[1].replace(/"$/, "")); } catch { name = m[1]; } }
  if (!name) name = fallbackName(kind);
  const obj = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = obj;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(obj), 2000);
}

async function safeMsg(r: Response): Promise<string> {
  try {
    const j = await r.json();
    return j.detail || "";
  } catch {
    return "";
  }
}
