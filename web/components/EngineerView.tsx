"use client";

import { useState } from "react";
import type { RunResult, Engineer, Leg } from "@/lib/types";
import { fmt1, signed, round0, gmaps, truncate } from "@/lib/format";
import { IcDownload, IcChevron, IcExternal, IcCheckCircle, IcArrow, IcSheet } from "./icons";

const REASONS: Record<string, string> = {
  over_route: "Claimed over route",
  repeat_inconsistent: "Repeat trip, different km",
  location_not_found: "Address not resolved",
  low_confidence: "Low geocode confidence",
};
const reasonLabel = (r: string) => REASONS[r] || r.replace(/_/g, " ");

function LegCard({ l }: { l: Leg }) {
  const measurable = l.ai_km != null;
  const over = l.over_km || 0;
  const cls = !measurable ? "na" : l.flag === "minor" ? "check" : "";
  let head: string;
  if (!measurable) head = "Location not found \u2014 verify";
  else if (over > 0.05) head = "+" + over.toFixed(1) + " km over-claimed";
  else if (l.reasons.includes("repeat_inconsistent")) head = "Same trip, different distances";
  else head = "Flagged for review";

  return (
    <div className={"legcard " + cls}>
      <div className="lh">
        <span className="rw">ROW {l.row}</span>
        <span className="dt">{l.date}</span>
        <span className="hd">{head}</span>
      </div>
      <div className="lb">
        <span className="cmp">
          <b>{fmt1(l.se_km)}</b> km claimed
          <IcArrow className="ar" width={13} height={13} />
          {measurable ? <><b className="ember">{fmt1(l.ai_km_max)}</b> km route</> : <span className="ember">route not found</span>}
        </span>
        <span className="sep" />
        <span className="ad">
          {truncate(l.from.raw || l.from.clean || "", 22)}
          <IcArrow className="ar" width={12} height={12} />
          {truncate(l.to.raw || l.to.clean || "", 22)}
        </span>
        {l.reasons.map((r) => <span className="tag" key={r}>{reasonLabel(r)}</span>)}
        <a className="gmaps" href={gmaps(l.from.clean || l.from.raw, l.to.clean || l.to.raw)} target="_blank" rel="noreferrer">
          <IcExternal width={13} height={13} />Verify on Google Maps
        </a>
      </div>
    </div>
  );
}

export default function EngineerView({
  result, sel, setSel, onDownload,
}: {
  result: RunResult; sel: number; setSel: (i: number) => void; onDownload: (kind: string) => void;
}) {
  const e: Engineer = result.engineers[sel];
  const flagged = e.legs.filter((l) => l.flag !== "none");
  const okCount = e.legs.length - flagged.length;
  const [sub, setSub] = useState<"wrong" | "excel">("wrong");

  return (
    <div>
      <div className="eng-top">
        <div className="sel">
          <select value={sel} onChange={(ev) => setSel(Number(ev.target.value))}>
            {result.engineers.map((x, i) => (
              <option key={i} value={i}>
                {(x.employee_name || "(unnamed)")}  {x.flagged_count ? "\u2014 " + x.flagged_count + " flagged" : "\u2014 all clear"}
              </option>
            ))}
          </select>
          <span className="cv"><IcChevron width={16} height={16} /></span>
        </div>
        <div className="grow" />
        <button className="btn gold" onClick={() => onDownload(String(sel))}><IcDownload width={16} height={16} />Download report (Excel)</button>
      </div>

      <div className="eng-sum">
        <div className="stat green"><div className="n">{okCount}</div><div className="l">Within range</div></div>
        <div className="stat red"><div className="n">{e.flagged_count}</div><div className="l">Over-claimed / review</div></div>
        <div className="stat amber"><div className="n">{e.padded_km.toFixed(1)}<span style={{ fontSize: ".9rem", marginLeft: 3 }}>km</span></div><div className="l">Total over-claimed</div></div>
        <div className="stat"><div className="n">{round0(e.se_total_km)}<span style={{ fontSize: ".9rem", marginLeft: 3 }}>km</span></div><div className="l">SE total distance</div></div>
      </div>

      <div className="subtabs">
        <button className={"subtab" + (sub === "wrong" ? " active" : "")} onClick={() => setSub("wrong")}>
          Wrong claims <span className="sc">{flagged.length}</span>
        </button>
        <button className={"subtab excel" + (sub === "excel" ? " active" : "")} onClick={() => setSub("excel")}>
          Excel sheet <span className="sc">{e.legs.length}</span>
        </button>
      </div>

      {sub === "wrong" ? (
        flagged.length ? (
          <div className="eng-cards">
            {flagged.map((l) => <LegCard key={l.row} l={l} />)}
          </div>
        ) : (
          <div className="empty">
            <div className="ei"><IcCheckCircle width={24} height={24} /></div>
            <h4>Every trip is within range</h4>
            <p>No claim from {e.employee_name || "this engineer"} exceeded the route past the threshold.</p>
          </div>
        )
      ) : (
        <div>
          <span className="xlsx-note"><IcSheet width={15} height={15} />This mirrors the downloadable Excel report</span>
          <div className="tablecard">
            <div className="tbl-scroll">
              <table className="tbl xlsx">
                <thead>
                  <tr>
                    <th style={{ width: 46 }}>Row</th><th>Date</th><th>From</th><th>To</th>
                    <th className="num">SE km</th><th className="num">Google km</th><th className="num">Difference</th><th>Status</th><th>Map</th>
                  </tr>
                </thead>
                <tbody>
                  {e.legs.map((l) => {
                    const st = !l.needs_review && l.ai_km == null ? "NA" : l.flag === "major" ? "FLAG" : l.flag === "minor" ? "CHECK" : l.ai_km == null ? "NA" : "OK";
                    const diff = l.se_km != null && l.ai_km_max != null ? +(l.se_km - l.ai_km_max).toFixed(1) : null;
                    const tint = st === "FLAG" ? "tint-red" : st === "CHECK" ? "tint-amber" : st === "OK" ? "tint-green" : "";
                    const pillc = st === "FLAG" ? "flag" : st === "CHECK" ? "check" : st === "OK" ? "ok" : "na";
                    return (
                      <tr key={l.row} className={tint}>
                        <td>{l.row}</td><td style={{ whiteSpace: "nowrap" }}>{l.date}</td>
                        <td>{truncate(l.from.raw || l.from.clean || "", 28)}</td>
                        <td>{truncate(l.to.raw || l.to.clean || "", 28)}</td>
                        <td className="num">{fmt1(l.se_km)}</td>
                        <td className="num">{fmt1(l.ai_km_max)}</td>
                        <td className="num"><span className={diff == null ? "zero" : diff > 0 ? "pos" : "neg"}>{signed(diff)}</span></td>
                        <td><span className={"pill " + pillc}>{st}</span></td>
                        <td>
                          <a className="dl" href={gmaps(l.from.clean || l.from.raw, l.to.clean || l.to.raw)} target="_blank" rel="noreferrer">
                            <IcExternal width={13} height={13} />Map
                          </a>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
