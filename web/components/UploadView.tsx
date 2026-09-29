"use client";

import { useRef, useState } from "react";
import { IcUpload, IcSheet, IcX, IcArrow } from "./icons";

interface Progress { done: number; total: number; msg: string; }

const STEPS: [string, string][] = [
  ["Read every leg", "The From and To of each trip is read from the sheet, xlsx, xls or xlsm."],
  ["Clean the address", "FoxScan AI rewrites messy, informal addresses into precise, mappable queries."],
  ["Measure on Google", "Geocoding, Places and two-wheeler routing establish the real distance."],
  ["Flag over-claims", "Anything claimed beyond the route, past your threshold, is surfaced for review."],
];

export default function UploadView({
  files, threshold, setThreshold, phase, progress, addFiles, removeFile, clearFiles, run,
}: {
  files: File[]; threshold: number; setThreshold: (n: number) => void;
  phase: string; progress: Progress; addFiles: (l: FileList | null) => void;
  removeFile: (name: string) => void; clearFiles: () => void; run: () => void;
}) {
  const [over, setOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const busy = phase === "processing";
  const pct = progress.total ? Math.min(100, Math.round((progress.done / progress.total) * 100)) : 6;
  const bump = (d: number) => setThreshold(Math.max(0.5, +(threshold + d).toFixed(1)));

  return (
    <div className="work">
      <div>
        <div className="card">
          <div className="card-h">
            <div className="step">1</div>
            <div>
              <div className="t">Add the travel sheets</div>
              <div className="d">Drop one file or fifty. Each engineer sheet is processed in turn.</div>
            </div>
          </div>

          <div
            className={"drop" + (over ? " over" : "")}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
          >
            <div className="ic"><IcUpload width={22} height={22} /></div>
            <div className="big">Drag and drop the engineer sheets here</div>
            <div className="sub">or click to browse from your computer</div>
            <div className="exts"><span>.XLSX</span><span>.XLS</span><span>.XLSM</span></div>
            <input ref={inputRef} type="file" hidden multiple accept=".xlsx,.xls,.xlsm"
              onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
          </div>

          {files.length > 0 ? (
            <div className="files">
              <div className="files-h">
                <div className="c">{files.length} file{files.length > 1 ? "s" : ""} ready</div>
                <button onClick={clearFiles}>Clear all</button>
              </div>
              <div className="chips">
                {files.map((f) => (
                  <span className="chip" key={f.name}>
                    <IcSheet className="fi" width={15} height={15} />
                    <span className="nm">{f.name}</span>
                    <button aria-label="Remove" onClick={() => removeFile(f.name)}><IcX width={12} height={12} /></button>
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          <div className="runbar">
            <div className="field">
              <label>Flag threshold <span className="hint">over the route</span></label>
              <div className="stepper">
                <button aria-label="decrease" onClick={() => bump(-0.5)}>&minus;</button>
                <input type="number" min={0.5} step={0.5} value={threshold}
                  onChange={(e) => setThreshold(Math.max(0.5, Number(e.target.value) || 2))} />
                <button aria-label="increase" onClick={() => bump(0.5)}>+</button>
                <span className="u">km</span>
              </div>
            </div>
            <div className="grow" />
            <button className="btn primary" disabled={!files.length || busy} onClick={run}>
              {busy ? "Verifying" : "Run verification"}{!busy ? <IcArrow width={17} height={17} /> : null}
            </button>
          </div>

          {busy ? (
            <div className="proc">
              <div className="pt"><span className="spin" />Measuring every trip on Google Maps</div>
              <div className="bar"><i style={{ width: pct + "%" }} /></div>
              <div className="msg">{progress.msg || "Preparing the sheets"}</div>
              <div className="cnt">{progress.done} of {progress.total} files processed &middot; {pct}%</div>
            </div>
          ) : null}
        </div>
      </div>

      <div className="aside">
        <div className="panel">
          <div className="ph">How verification works</div>
          <div className="flow">
            {STEPS.map(([h, p], i) => (
              <div className="flowrow" key={i}>
                <div className="rail"><div className="k">{i + 1}</div><div className="line" /></div>
                <div className="tx"><h5>{h}</h5><p>{p}</p></div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
