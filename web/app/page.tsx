"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Credits, RunResult } from "@/lib/types";
import { getCredits, pollJob, startProcess, saveDownload, checkHealth } from "@/lib/api";
import { demoResult } from "@/lib/demo";
import Sidebar, { type View } from "@/components/Sidebar";
import UploadView from "@/components/UploadView";
import TopOffenders from "@/components/TopOffenders";
import EngineerView from "@/components/EngineerView";
import { IcMenu, IcAlert, IcCheck, IcArrow, IcUpload } from "@/components/icons";

type Phase = "idle" | "processing" | "done" | "error";
interface Toast { id: number; kind: "info" | "error" | "success"; msg: string; }

const TITLES: Record<View, [string, string]> = {
  upload: ["Workspace", "New verification"],
  top: ["Results", "Top offenders"],
  engineer: ["Results", "By engineer"],
};

export default function Page() {
  const [files, setFiles] = useState<File[]>([]);
  const [threshold, setThreshold] = useState(2);
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState({ done: 0, total: 0, msg: "" });
  const [result, setResult] = useState<RunResult | null>(null);
  const [credits, setCredits] = useState<Credits | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [view, setView] = useState<View>("upload");
  const [sel, setSel] = useState(0);
  const [jobId, setJobId] = useState("");
  const [navOpen, setNavOpen] = useState(false);
  const [waking, setWaking] = useState(false);
  const jobRef = useRef("");

  const toast = useCallback((kind: Toast["kind"], msg: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, kind, msg }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5200);
  }, []);

  // Wake the Render free-tier backend (asleep after ~15 min idle). A cold request
  // may FAIL FAST (edge 429, no CORS) or HANG ~30-40s, so keep the "waking up"
  // banner up and retry through both for ~90s until the API answers.
  const ensureAwake = useCallback(async (): Promise<boolean> => {
    if (await checkHealth(4000)) return true;            // already warm -> no banner
    setWaking(true);
    const deadline = Date.now() + 90000;
    try {
      while (Date.now() < deadline) {
        if (await checkHealth(45000)) return true;
        await new Promise((r) => setTimeout(r, 3000));   // pause before retry (fast-fail case)
      }
      return false;
    } finally {
      setWaking(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    ensureAwake().then((ok) => {
      if (ok && !cancelled) getCredits().then((c) => c && setCredits(c));
    });
    return () => { cancelled = true; };
  }, [ensureAwake]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const q = new URLSearchParams(window.location.search);
    if (q.get("demo") === "1") {
      setResult(demoResult); setPhase("done"); setSel(0);
      const v = q.get("view") as View | null;
      setView(v && ["upload", "top", "engineer"].includes(v) ? v : "top");
    }
  }, []);

  useEffect(() => {
    const h = (ev: BeforeUnloadEvent) => { if (result) { ev.preventDefault(); ev.returnValue = ""; } };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [result]);

  const addFiles = useCallback((list: FileList | null) => {
    if (!list) return;
    const all = Array.from(list);
    const ok = all.filter((f) => /\.(xlsx|xls|xlsm)$/i.test(f.name));
    const skipped = all.length - ok.length;
    if (skipped > 0) toast("error", skipped + " file" + (skipped > 1 ? "s" : "") + " skipped. Only .xlsx, .xls and .xlsm are accepted.");
    if (ok.length) setFiles((prev) => {
      const names = new Set(prev.map((f) => f.name));
      return [...prev, ...ok.filter((f) => !names.has(f.name))];
    });
  }, [toast]);

  const removeFile = (name: string) => setFiles((p) => p.filter((x) => x.name !== name));
  const clearFiles = () => setFiles([]);

  const run = async () => {
    if (!files.length) return;
    setPhase("processing"); setResult(null);
    setProgress({ done: 0, total: files.length, msg: "Waking the server if it has been idle\u2026" });
    if (!(await ensureAwake())) {
      setPhase("error");
      toast("error", "The server didn't wake up in time. Give it a few seconds and try again.");
      return;
    }
    setProgress({ done: 0, total: files.length, msg: "Uploading the sheets" });
    try {
      const id = await startProcess(files, threshold);
      setJobId(id); jobRef.current = id;
      let finished = false;
      while (!finished) {
        await new Promise((r) => setTimeout(r, 900));
        const s = await pollJob(id);
        const p = s.progress || {};
        setProgress({
          done: p.files_done || 0,
          total: p.files_total || files.length,
          msg: p.message || (p.current_file ? "Checking " + p.current_file : ""),
        });
        if (s.status === "done") {
          finished = true;
          setResult(s.result || null); setPhase("done");
          setView("top"); setSel(0);
          getCredits().then(setCredits);
          toast("success", "Verification complete.");
        } else if (s.status === "error") {
          finished = true; setPhase("error");
          toast("error", s.error || "Processing failed. Check the backend logs.");
        }
      }
    } catch (err) {
      setPhase("error");
      toast("error", err instanceof Error ? err.message : "Something went wrong.");
    }
  };

  const openEngineer = (i: number) => { setSel(i); setView("engineer"); };

  const download = useCallback((kind: string) => {
    saveDownload(jobId, kind).catch(() =>
      toast("error", "Could not download the file. Check the backend and try again.")
    );
  }, [jobId, toast]);

  const [crumb, title] = TITLES[view];

  return (
    <div className="app">
      <Sidebar view={view} setView={setView} result={result} credits={credits}
        open={navOpen} onClose={() => setNavOpen(false)} />

      <div className="main">
        <header className="topbar">
          <button className="menu-btn" aria-label="Menu" onClick={() => setNavOpen(true)}><IcMenu /></button>
          <div className="head-l">
            <div className="crumb">FoxScan <b>/ {crumb}</b></div>
            <h1>{title}</h1>
          </div>
          <div className="spacer" />
          {result && view !== "upload" ? (
            <button className="btn ghost sm" onClick={() => setView("upload")}><IcUpload width={15} height={15} />New run</button>
          ) : null}
          {result && view === "upload" ? (
            <button className="btn primary sm" onClick={() => setView("top")}>View results<IcArrow width={15} height={15} /></button>
          ) : null}
        </header>

        <div className="content">
          {waking ? (
            <div className="notice slim" role="status" aria-live="polite">
              <span className="wspin" aria-hidden="true" />
              <span><b>Starting the server…</b> The first visit after a quiet spell takes about 30 seconds while it wakes up. This page updates on its own.</span>
            </div>
          ) : null}
          <div className="notice slim">
            <IcAlert width={17} height={17} />
            <span><b>Results live in this browser only.</b> Refreshing or closing this tab clears them. Download the reports before you leave.</span>
          </div>

          {view === "upload" ? (
            <UploadView
              files={files} threshold={threshold} setThreshold={setThreshold}
              phase={phase} progress={progress} addFiles={addFiles}
              removeFile={removeFile} clearFiles={clearFiles} run={run}
            />
          ) : null}

          {view !== "upload" && result ? (
            <>
              {view === "top" ? <TopOffenders result={result} openEngineer={openEngineer} onDownload={download} /> : null}
              {view === "engineer" ? <EngineerView result={result} sel={sel} setSel={setSel} onDownload={download} /> : null}
            </>
          ) : null}

          {view !== "upload" && !result ? (
            <div className="empty"><h4>No results yet</h4><p>Run a verification from the workspace to see results here.</p></div>
          ) : null}
        </div>
      </div>

      <div className="toast-wrap">
        {toasts.map((t) => (
          <div key={t.id} className={"toast " + t.kind}>
            {t.kind === "success" ? <IcCheck width={16} height={16} /> : t.kind === "error" ? <IcAlert width={16} height={16} /> : null}
            <span>{t.msg}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
