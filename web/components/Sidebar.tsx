"use client";

import type { Credits, RunResult } from "@/lib/types";
import { FoxLogo, IcUpload, IcFlag, IcUsers } from "./icons";

export type View = "upload" | "top" | "engineer";

export default function Sidebar({
  view, setView, result, credits, open, onClose,
}: {
  view: View; setView: (v: View) => void; result: RunResult | null;
  credits: Credits | null; open: boolean; onClose: () => void;
}) {
  const has = !!result;
  const flagged = result?.run.totals.flagged_leg_count ?? 0;
  const engineers = result?.engineers.length ?? 0;
  const pct = credits ? Math.min(100, (credits.used / credits.limit) * 100) : 0;

  const go = (v: View) => { setView(v); onClose(); };
  const item = (
    v: View, Icon: (p: { className?: string }) => React.ReactElement, label: string,
    opts: { badge?: number; disabled?: boolean; flag?: boolean } = {}
  ) => (
    <button
      className={"nav-item" + (opts.flag ? " flag" : "") + (view === v ? " active" : "")}
      disabled={opts.disabled} onClick={() => go(v)}
    >
      <Icon />
      <span>{label}</span>
      {opts.badge != null && opts.badge > 0 ? (
        <span className={"np" + (opts.flag && view !== v ? " hot" : "")}>{opts.badge}</span>
      ) : null}
    </button>
  );

  return (
    <>
      {open ? <div className="scrim" onClick={onClose} /> : null}
      <aside className={"side" + (open ? " open" : "")}>
        <div className="side-brand">
          <FoxLogo className="logo" style={{ height: 36 }} />
          <div className="tag">Distance Verification</div>
        </div>
        <nav className="side-nav">
          <div className="side-sec">Workflow</div>
          {item("upload", IcUpload, "Upload & run")}
          <div className="side-sec">Results</div>
          {item("top", IcFlag, "Top offenders", { disabled: !has, badge: flagged, flag: true })}
          {item("engineer", IcUsers, "By engineer", { disabled: !has, badge: engineers })}
        </nav>
        <div className="side-foot">
          <div className="credit">
            <div className="ch">
              <span className="lab">Credits</span>
              <span className="dot" />
            </div>
            {credits ? (
              <>
                <div className="big"><b>{Math.round(credits.left)}</b> of {Math.round(credits.limit)}</div>
                <div className="sub">sheet credits &middot; this month</div>
                <div className="bar"><i style={{ width: pct + "%" }} /></div>
                <div className="hint">1 credit &asymp; 1 sheet</div>
              </>
            ) : (
              <div className="sub">Checking usage</div>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
