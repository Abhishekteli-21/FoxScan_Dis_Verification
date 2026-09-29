"use client";

import type { RunResult } from "@/lib/types";
import { round0 } from "@/lib/format";
import { IcDownload, IcLayers, IcFlag } from "./icons";

export default function TopOffenders({
  result, openEngineer, onDownload,
}: {
  result: RunResult; openEngineer: (i: number) => void; onDownload: (kind: string) => void;
}) {
  const km = result.run.threshold.km;
  return (
    <div>
      <div className="results-head">
        <div className="thresh">
          <span className="ico"><IcFlag width={16} height={16} /></span>
          <span>Flag threshold <b>claimed over the route by more than {km} km</b></span>
        </div>
        <div className="grow" />
        <button className="btn ghost sm" onClick={() => onDownload("summary")}><IcDownload width={15} height={15} />Download summary</button>
        <button className="btn gold sm" onClick={() => onDownload("zip")}><IcLayers width={15} height={15} />Download all (zip)</button>
      </div>

      <div className="sec-h">
        <h2>All engineers</h2>
        <span className="sub">Ranked by over-claimed kilometres. Select a row to open that engineer.</span>
      </div>

      <div className="tablecard">
        <div className="tbl-scroll">
          <table className="tbl rows">
            <thead>
              <tr>
                <th style={{ width: 44 }}>#</th><th>Engineer</th>
                <th className="num">Trips</th><th className="num">Flagged</th>
                <th className="num">Over-claimed</th><th className="num">SE total</th>
                <th className="num">Google total</th><th style={{ textAlign: "right" }}>Report</th>
              </tr>
            </thead>
            <tbody>
              {result.engineers.map((e, i) => (
                <tr key={i} className={e.padded_km >= 10 ? "tint-red" : e.flagged_count ? "tint-amber" : ""}
                  onClick={() => openEngineer(i)}>
                  <td><span className={"rank" + (i === 0 ? " top" : "")}>{i + 1}</span></td>
                  <td><div className="ename">{e.employee_name || "(unnamed)"}<span className="em">{e.employee_id} &middot; {e.legs.length} trips</span></div></td>
                  <td className="num">{e.legs.length}</td>
                  <td className="num">{e.flagged_count > 0 ? <span className="pos">{e.flagged_count}</span> : <span className="zero">0</span>}</td>
                  <td className="num"><span className={e.padded_km > 0 ? "pos" : "zero"}>{e.padded_km.toFixed(1)} km</span></td>
                  <td className="num">{round0(e.se_total_km)} km</td>
                  <td className="num">{round0(e.ai_total_km)} km</td>
                  <td style={{ textAlign: "right" }} onClick={(ev) => ev.stopPropagation()}>
                    <button className="dl" onClick={() => onDownload(String(i))}><IcDownload width={14} height={14} />Excel</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
