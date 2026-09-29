"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Credits, Engineer, Leg, RunResult } from "@/lib/types";
import { downloadUrl, getCredits, pollJob, startProcess } from "@/lib/api";

type Phase = "idle" | "processing" | "done" | "error";
interface Toast { id: number; kind: "info" | "error" | "success"; msg: string; }

const fmt = (n: number | null) => (n == null ? "\u2014" : n.toFixed(1));
const signed = (n: number | null) => (n == null ? "\u2014" : (n > 0 ? "+" : "") + n.toFixed(1));
const gmaps = (a: string, b: string) =>
  "https://www.google.com/maps/dir/?api=1&origin=" + encodeURIComponent(a) + "&destination=" + encodeURIComponent(b);

export default function Page() {
  const [files, setFiles] = useState<File[]>([]);
  const [threshold, setThreshold] = useState(2);
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState({ done: 0, total: 0, msg: "" });
  const [result, setResult] = useState<RunResult | null>(null);
  const [credits, setCredits] = useState<Credits | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [tab, setTab] = useState<"top" | "eng">("top");
  const [sel, setSel] = useState(0);
  const [jobId, setJobId] = useState("");
  const [over, setOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const toast = useCallback((kind: Toast["kind"], msg: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, kind, msg }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5200);
  }, []);

  useEffect(() => { getCredits().then(setCredits); }, []);

  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (result) { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [result]);

  const addFiles = (list: FileList | null) => {
    if (!list) return;
    const all = Array.from(list);
    const ok = all.filter((f) => /\.(xlsx|xls|xlsm)$/i.test(f.name));
    if (all.length - ok.length > 0)
      toast("error", (all.length - ok.length) + " file(s) skipped. Only .xlsx, .xls and .xlsm are accepted.");
    if (ok.length)
      setFiles((prev) => {
        const names = new Set(prev.map((f) => f.name));
        return [...prev, ...ok.filter((f) => !names.has(f.name))];
      });
  };

  const run = async () => {
    if (!files.length) return;
    setPhase("processing"); setResult(null);
    setProgress({ done: 0, total: files.length, msg: "Starting" });
    try {
      const id = await startProcess(files, threshold);
      setJobId(id);
      let finished = false;
      while (!finished) {
        await new Promise((r) => setTimeout(r, 900));
        const s = await pollJob(id);
        const p = s.progress || {};
        setProgress({ done: p.files_done || 0, total: p.files_total || files.length, msg: p.message || "" });
        if (s.status === "done") {
          finished = true; setResult(s.result || null); setPhase("done");
          setTab("top"); setSel(0); getCredits().then(setCredits);
          toast("success", "Verification complete.");
        } else if (s.status === "error") {
          finished = true; setPhase("error");
          toast("error", s.error || "Processing failed. Check the backend logs.");
        }
      }
    } catch (e) {
      setPhase("error");
      toast("error", e instanceof Error ? e.message : "Something went wrong.");
    }
  };

  const reset = () => { setFiles([]); setResult(null); setPhase("idle"); };
  const t = result ? result.run.totals : null;
  const usage = result ? result.run.run_usage : null;
  const pct = progress.total ? Math.min(100, (progress.done / progress.total) * 100) : 8;
  const creditPct = credits ? Math.min(100, (credits.used / credits.limit) * 100) : 0;

  return (
    <>
      <header className="topbar">
        <div className="wrap">
          <img src="/brand/logo-white.svg" alt="FoxScan" />
          {credits ? (
            <div className="credit">
              <span>Monthly credits</span>
              <div className="bar"><i style={{ width: creditPct + "%" }} /></div>
              <span><b>{credits.left.toLocaleString()}</b> of {credits.limit.toLocaleString()} left</span>
            </div>
          ) : null}
        </div>
      </header>

      <main className="wrap">
        <section className="hero">
          <h1>Distance Verification</h1>
          <p>Every site-engineer trip is measured against Google Maps. Claimed distances that exceed
             the real route are surfaced for review. Distances come from Google; addresses are only
             cleaned, never guessed.</p>
          <span className="tag">Engine: Google Maps</span>
          <span className="tag">Routing: two-wheeler</span>
          <span className="tag">Address intelligence: Gemini and Places</span>
        </section>

        <div className="notice">
          Results are held in this browser only. Refreshing or closing this tab clears them.
          Download the reports before you leave.
        </div>

        <div className="card">
          <div className="section-num">Step 1</div>
          <div className="section-title">Add the travel sheets</div>
          <div
            className={over ? "drop over" : "drop"}
            onClick={() => inputRef.current && inputRef.current.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
          >
            <div className="big">Drag and drop the engineer sheets here</div>
            <div className="sub">or click to browse. Accepts .xlsx, .xls and .xlsm. Add one or many.</div>
            <input ref={inputRef} type="file" hidden multiple accept=".xlsx,.xls,.xlsm"
                   onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
          </div>
          {files.length > 0 ? (
            <div className="filelist">
              {files.map((f) => (
                <span className="chip" key={f.name}>{f.name}
                  <button onClick={() => setFiles((p) => p.filter((x) => x.name !== f.name))}>&times;</button>
                </span>
              ))}
            </div>
          ) : null}
          <div className="sp" />
          <div className="row">
            <div className="control">
              <label>Flag when claimed over the route by more than (km)</label>
              <input type="number" min={0.5} step={0.5} value={threshold}
                     onChange={(e) => setThreshold(Math.max(0.5, Number(e.target.value) || 2))} />
            </div>
            <div style={{ flex: 1 }} />
            <button className="btn primary" disabled={!files.length || phase === "processing"} onClick={run}>
              {phase === "processing" ? "Verifying" : "Run verification"}
            </button>
          </div>
          {phase === "processing" ? (
            <>
              <div className="progress"><i style={{ width: pct + "%" }} /></div>
              <div className="muted" style={{ marginTop: 8, fontSize: ".85rem" }}>
                {progress.msg || "Checking every trip on Google Maps"} &middot; {progress.done}/{progress.total} files
              </div>
            </>
          ) : null}
        </div>

        {result && t ? (
          <>
            <div style={{ marginTop: 26 }} className="section-num">Step 2</div>
            <div className="section-title">Results</div>
            <div className="kpis">
              <Kpi n={t.se_count} l="Engineers" />
              <Kpi n={t.leg_count} l="Trips checked" />
              <Kpi n={t.flagged_leg_count} l="Flagged" kind={t.flagged_leg_count ? "red" : "green"} />
              <Kpi n={Math.round(t.total_padded_km)} l="Over-claimed km" kind="amber" />
              <Kpi n={Math.round(t.se_total_km)} l="SE total km" />
            </div>
            {usage ? (
              <div className="notice" style={{ background: "var(--mist)", borderColor: "var(--line)", color: "var(--stone)" }}>
                This run used {(usage.geocode || 0) + (usage.routes || 0)} Google calls
                ({usage.geocode || 0} geocoding, {usage.routes || 0} routes, {usage.places || 0} places)
                and {usage.gemini || 0} Gemini calls. Cached lookups were free.
              </div>
            ) : null}
            <div className="tabs">
              <button className={tab === "top" ? "active" : ""} onClick={() => setTab("top")}>Top offenders</button>
              <button className={tab === "eng" ? "active" : ""} onClick={() => setTab("eng")}>By engineer</button>
              <div style={{ flex: 1 }} />
              <a className="btn ghost" style={{ padding: "8px 14px" }} href={downloadUrl(jobId, "zip")}>Download all (zip)</a>
            </div>
            {tab === "top" ? <TopOffenders run={result} jobId={jobId} onOpen={(i) => { setSel(i); setTab("eng"); }} /> : null}
            {tab === "eng" ? <EngineerView run={result} sel={sel} setSel={setSel} jobId={jobId} /> : null}
          </>
        ) : null}

        {phase === "error" && !result ? (
          <div className="card"><b>Could not complete the run.</b>
            <div className="muted" style={{ marginTop: 6 }}>Check that the backend is running, then try again.</div>
            <div className="sp" /><button className="btn ghost" onClick={reset}>Start over</button>
          </div>
        ) : null}
        <div style={{ height: 60 }} />
      </main>

      <div className="toast-wrap">
        {toasts.map((tt) => <div key={tt.id} className={"toast " + tt.kind}>{tt.msg}</div>)}
      </div>
    </>
  );
}

function Kpi({ n, l, kind }: { n: number; l: string; kind?: string }) {
  return <div className={"kpi " + (kind || "")}><div className="n">{n.toLocaleString()}</div><div className="l">{l}</div></div>;
}

function TopOffenders({ run, jobId, onOpen }: { run: RunResult; jobId: string; onOpen: (i: number) => void }) {
  return (
    <table className="tbl">
      <thead><tr>
        <th>#</th><th>Engineer</th><th>Trips</th><th>Flagged</th><th>Over-claimed km</th>
        <th>SE total</th><th>Google total</th><th>Report</th>
      </tr></thead>
      <tbody>
        {run.engineers.map((e, i) => (
          <tr key={i} className={e.padded_km >= 10 ? "se-major" : e.flagged_count ? "se-minor" : ""}>
            <td>{i + 1}</td>
            <td><a style={{ cursor: "pointer", fontWeight: 600 }} onClick={() => onOpen(i)}>{e.employee_name || "(unnamed)"}</a></td>
            <td>{e.legs.length}</td><td>{e.flagged_count}</td>
            <td className={e.padded_km > 0 ? "numpos" : ""}>{e.padded_km.toFixed(1)}</td>
            <td>{Math.round(e.se_total_km)}</td><td>{Math.round(e.ai_total_km)}</td>
            <td><a className="gm" href={downloadUrl(jobId, String(i))}>Excel</a></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function EngineerView({ run, sel, setSel, jobId }: { run: RunResult; sel: number; setSel: (i: number) => void; jobId: string }) {
  const e: Engineer = run.engineers[sel];
  const flagged = e.legs.filter((l) => l.flag !== "none");
  const okCount = e.legs.length - flagged.length;
  return (
    <div>
      <div className="row" style={{ marginTop: 16 }}>
        <select value={sel} onChange={(ev) => setSel(Number(ev.target.value))}
                style={{ padding: "9px 12px", border: "1px solid var(--line)", borderRadius: 9, font: "inherit" }}>
          {run.engineers.map((x, i) => <option key={i} value={i}>{(x.employee_name || "(unnamed)") + " - " + x.flagged_count + " flagged"}</option>)}
        </select>
        <div style={{ flex: 1 }} />
        <a className="btn ghost" style={{ padding: "9px 14px" }} href={downloadUrl(jobId, String(sel))}>Download this report</a>
      </div>
      <p style={{ marginTop: 14 }}>
        <b>{okCount}</b> trips within range &middot; <b>{e.flagged_count}</b> over-claimed &middot;
        total over-claimed <b>{e.padded_km.toFixed(1)} km</b>
      </p>
      {flagged.map((l) => <LegCard key={l.row} l={l} />)}
      {flagged.length === 0 ? <div className="card">No over-claims for this engineer. Every trip is within range.</div> : null}
      <details style={{ marginTop: 18 }}>
        <summary className="muted" style={{ cursor: "pointer" }}>Show all {e.legs.length} trips</summary>
        <table className="tbl">
          <thead><tr>
            <th>Row</th><th>Date</th><th>From</th><th>To</th><th>SE km</th><th>Google km</th><th>Difference</th><th>Status</th>
          </tr></thead>
          <tbody>
            {e.legs.map((l) => {
              const st = l.flag === "major" ? "FLAG" : l.flag === "minor" ? "CHECK" : "OK";
              const diff = l.se_km != null && l.ai_km_max != null ? l.se_km - l.ai_km_max : null;
              return (
                <tr key={l.row} className={l.flag === "major" ? "se-major" : l.flag === "minor" ? "se-minor" : ""}>
                  <td>{l.row}</td><td>{l.date}</td>
                  <td>{(l.from.raw || "").slice(0, 34)}</td><td>{(l.to.raw || "").slice(0, 34)}</td>
                  <td>{fmt(l.se_km)}</td><td>{fmt(l.ai_km_max)}</td>
                  <td className={diff == null ? "" : diff > 0 ? "numpos" : "numneg"}>{signed(diff)}</td>
                  <td className={"st-" + st}>{st}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </details>
    </div>
  );
}

function LegCard({ l }: { l: Leg }) {
  const measurable = l.ai_km != null;
  const over = l.over_km || 0;
  const cls = l.flag === "minor" ? "legcard minor" : "legcard";
  let head: string;
  if (!measurable) head = "Location not found - verify manually";
  else if (over > 0.05) head = "+" + over.toFixed(1) + " km over-claimed";
  else if (l.reasons.includes("repeat_inconsistent")) head = "Same trip logged with different distances";
  else head = "Needs a look";
  return (
    <div className={cls}>
      <div className="top">
        <b>Row {l.row}</b><span className="muted">{l.date}</span>
        <span className="over">{head}</span>
      </div>
      <div>
        SE wrote <b>{fmt(l.se_km)} km</b>
        {measurable ? <> &middot; real bike route about <b>{fmt(l.ai_km_max)} km</b></> : null}
        {l.reasons.length > 0 ? <span className="muted" style={{ marginLeft: 8, fontSize: ".82rem" }}>{l.reasons.join(", ")}</span> : null}
      </div>
      <div className="addr">{(l.from.raw || "").slice(0, 52)} &rarr; {(l.to.raw || "").slice(0, 52)}</div>
      <a className="gm" href={gmaps(l.from.clean, l.to.clean)} target="_blank" rel="noreferrer">Verify on Google Maps</a>
    </div>
  );
}
