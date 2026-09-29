"""FastAPI backend for FoxScan Distance Verification.

Reuses the tested Python core (foxscan/*). The Next.js frontend calls these
endpoints. Run:  uvicorn api:app --port 8000
"""
from __future__ import annotations

import io
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from foxscan import analyze, config, excel_writer, usage

app = FastAPI(title="FoxScan Distance Verification API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"], expose_headers=["Content-Disposition"])

JOBS: dict[str, dict] = {}


def _run_job(job_id: str, paths: list[str], threshold: float) -> None:
    job = JOBS[job_id]
    config.FLAG_KM = float(threshold)
    before = usage.today()

    def cb(done, total, name, msg):
        job["progress"] = {"files_done": done, "files_total": total,
                           "current_file": name, "message": msg}
    try:
        run = analyze.analyze_files(paths, progress=cb)
        after = usage.today()
        run["run"]["run_usage"] = {k: after.get(k, 0) - before.get(k, 0)
                                   for k in ("geocode", "routes", "gemini", "places")}
        job["result"] = run
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = str(e)


@app.get("/api/health")
def health():
    return {"ok": True, "engine": config.ENGINE,
            "gemini": bool(config.GEMINI_API_KEY), "places": config.USE_PLACES}


@app.get("/api/credits")
def credits():
    return usage.credits()


@app.post("/api/process")
async def process(files: list[UploadFile] = File(...), threshold: float = Form(2.0)):
    if not files:
        raise HTTPException(400, "No files uploaded")
    tmpdir = Path(tempfile.mkdtemp(prefix="foxscan_api_"))
    src, paths = {}, []
    for f in files:
        p = tmpdir / (f.filename or "sheet.xlsx")
        p.write_bytes(await f.read())
        src[p.name] = str(p)
        paths.append(str(p))
    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {"status": "running", "progress": {}, "src": src}
    threading.Thread(target=_run_job, args=(job_id, paths, threshold), daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    out = {"status": job["status"], "progress": job.get("progress", {})}
    if job["status"] == "done":
        out["result"] = job["result"]
    if job["status"] == "error":
        out["error"] = job.get("error")
    return out


@app.get("/api/download/{job_id}/{kind}")
def download(job_id: str, kind: str):
    job = JOBS.get(job_id)
    if not job or job.get("status") != "done":
        raise HTTPException(404, "result not ready")
    run, src = job["result"], job["src"]
    if kind == "summary":
        out = excel_writer.write_summary(run)
        return FileResponse(str(out), filename=out.name)
    if kind == "zip":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            s = excel_writer.write_summary(run)
            z.write(str(s), s.name)
            for e in run["engineers"]:
                sp = src.get(e.get("source_file", ""))
                if sp:
                    ap = excel_writer.write_annotated(e, sp)
                    z.write(str(ap), ap.name)
        buf.seek(0)
        return StreamingResponse(buf, media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=FoxScan_results.zip"})
    try:
        idx = int(kind)
        e = run["engineers"][idx]
    except (ValueError, IndexError):
        raise HTTPException(400, "bad download id")
    sp = src.get(e.get("source_file", ""))
    ap = excel_writer.write_annotated(e, sp or e.get("employee_name", "report"))
    return FileResponse(str(ap), filename=ap.name)
