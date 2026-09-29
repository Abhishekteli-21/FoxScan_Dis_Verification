import type { RunResult, Engineer, Leg, Flag } from "./types";

const ep = (raw: string, clean: string) => ({ raw, clean, lat: 23.02, lng: 72.57, geocode_confidence: "high" });

function L(
  row: number, date: string, from: [string, string], to: [string, string],
  se: number | null, ai: number | null, flag: Flag, reasons: string[]
): Leg {
  const measurable = ai != null;
  const over = measurable && se != null ? Math.max(0, +(se - ai!).toFixed(1)) : null;
  const diff = measurable && se != null ? +(se - ai!).toFixed(1) : null;
  return {
    row, sr_no: String(row - 1), date,
    from: ep(from[0], from[1]), to: ep(to[0], to[1]),
    client: "Site", purpose: "Inspection",
    se_km: se, ai_km: ai, ai_km_max: ai == null ? null : +(ai + 0.6).toFixed(1),
    over_km: over, diff_km: diff, flag, reasons,
    route_polyline: null, needs_review: !measurable,
  };
}

function eng(name: string, id: string, file: string, legs: Leg[]): Engineer {
  const meas = legs.filter((l) => l.ai_km != null && l.se_km != null);
  const se_total = meas.reduce((s, l) => s + (l.se_km || 0), 0);
  const ai_total = meas.reduce((s, l) => s + (l.ai_km || 0), 0);
  const flagged = legs.filter((l) => l.flag !== "none");
  const padded = legs.reduce((s, l) => s + (l.over_km || 0), 0);
  return {
    employee_name: name, employee_id: id, month: "September 2026", source_file: file,
    status: "ok", se_total_km: +se_total.toFixed(1), ai_total_km: +ai_total.toFixed(1),
    diff_km: +(se_total - ai_total).toFixed(1), flagged_count: flagged.length,
    padded_km: +padded.toFixed(1), legs,
  };
}

const engineers: Engineer[] = [
  eng("Bhavesh Patel", "SE-114", "bhavesh sept 2026 TA SHEET.xlsx", [
    L(2, "02 Sep", ["Bopal ghar", "Bopal, Ahmedabad"], ["Prahladnagar site", "Prahladnagar, Ahmedabad"], 12, 11.4, "none", []),
    L(3, "04 Sep", ["Bopal", "Bopal, Ahmedabad"], ["Sanand plot", "Sanand, Ahmedabad"], 46, 28.6, "major", ["over_route"]),
    L(4, "06 Sep", ["office", "SG Highway, Ahmedabad"], ["Naroda site", "Naroda, Ahmedabad"], 24, 18.9, "minor", ["over_route"]),
    L(5, "09 Sep", ["Bopal", "Bopal, Ahmedabad"], ["Gota flat", "Gota, Ahmedabad"], 15.5, 14.8, "none", []),
    L(6, "11 Sep", ["home", "Bopal, Ahmedabad"], ["Kalol client", "Kalol, Gandhinagar"], 62, 38.4, "major", ["over_route", "repeat_inconsistent"]),
    L(7, "13 Sep", ["Bopal", "Bopal, Ahmedabad"], ["Naroda site", "Naroda, Ahmedabad"], 24, 18.9, "none", []),
  ]),
  eng("Navaneeth R", "SE-088", "Navaneeth Aug - Sep.xlsx", [
    L(2, "01 Sep", ["Chandkheda", "Chandkheda, Ahmedabad"], ["Motera stadium rd", "Motera, Ahmedabad"], 8, 7.2, "none", []),
    L(3, "03 Sep", ["Chandkheda", "Chandkheda, Ahmedabad"], ["nr xyz complex", "Location not resolved"], 30, null, "major", ["location_not_found"]),
    L(4, "05 Sep", ["Chandkheda", "Chandkheda, Ahmedabad"], ["Adalaj", "Adalaj, Gandhinagar"], 21, 16.1, "minor", ["over_route"]),
    L(5, "08 Sep", ["Chandkheda", "Chandkheda, Ahmedabad"], ["Adalaj", "Adalaj, Gandhinagar"], 26, 16.1, "major", ["over_route", "repeat_inconsistent"]),
    L(6, "12 Sep", ["Chandkheda", "Chandkheda, Ahmedabad"], ["Vastral", "Vastral, Ahmedabad"], 19.5, 18.7, "none", []),
  ]),
  eng("Vivek Sharma", "SE-052", "Vivek Travel Allowances Aug-Sep.xlsx", [
    L(2, "02 Sep", ["Maninagar", "Maninagar, Ahmedabad"], ["Isanpur", "Isanpur, Ahmedabad"], 6.5, 5.9, "none", []),
    L(3, "05 Sep", ["Maninagar", "Maninagar, Ahmedabad"], ["Nadiad", "Nadiad, Kheda"], 71, 52.3, "major", ["over_route"]),
    L(4, "07 Sep", ["Maninagar", "Maninagar, Ahmedabad"], ["Vatva GIDC", "Vatva, Ahmedabad"], 12, 11.2, "none", []),
    L(5, "10 Sep", ["Maninagar", "Maninagar, Ahmedabad"], ["Kheda site", "Kheda"], 68, 64.5, "none", []),
    L(6, "14 Sep", ["Maninagar", "Maninagar, Ahmedabad"], ["Isanpur", "Isanpur, Ahmedabad"], 9, 5.9, "minor", ["over_route", "repeat_inconsistent"]),
  ]),
  eng("Nithin Kumar", "SE-201", "NIthin SEP26.xlsx", [
    L(2, "03 Sep", ["Vejalpur", "Vejalpur, Ahmedabad"], ["Jodhpur cross rd", "Jodhpur, Ahmedabad"], 5, 4.4, "none", []),
    L(3, "06 Sep", ["Vejalpur", "Vejalpur, Ahmedabad"], ["Bavla", "Bavla, Ahmedabad"], 41, 33.8, "minor", ["over_route"]),
    L(4, "09 Sep", ["Vejalpur", "Vejalpur, Ahmedabad"], ["Sarkhej", "Sarkhej, Ahmedabad"], 7.5, 6.8, "none", []),
    L(5, "13 Sep", ["Vejalpur", "Vejalpur, Ahmedabad"], ["Bavla", "Bavla, Ahmedabad"], 34, 33.8, "none", []),
  ]),
  eng("Kalaiselvan M", "SE-167", "Kalai.xlsx", [
    L(2, "04 Sep", ["Thaltej", "Thaltej, Ahmedabad"], ["Science City", "Science City, Ahmedabad"], 6, 5.2, "none", []),
    L(3, "08 Sep", ["Thaltej", "Thaltej, Ahmedabad"], ["Mehsana", "Mehsana"], 84, 71.6, "minor", ["over_route"]),
    L(4, "11 Sep", ["Thaltej", "Thaltej, Ahmedabad"], ["Shilaj", "Shilaj, Ahmedabad"], 5.5, 4.9, "none", []),
  ]),
];

engineers.sort((a, b) => b.padded_km - a.padded_km);

const allLegs = engineers.flatMap((e) => e.legs);
const flaggedLegs = allLegs.filter((l) => l.flag !== "none").length;

export const demoResult: RunResult = {
  run: {
    generated_at: new Date().toISOString(),
    engine: "google",
    threshold: { km: 2 },
    totals: {
      se_count: engineers.length,
      leg_count: allLegs.length,
      flagged_leg_count: flaggedLegs,
      se_total_km: +engineers.reduce((s, e) => s + e.se_total_km, 0).toFixed(1),
      ai_total_km: +engineers.reduce((s, e) => s + e.ai_total_km, 0).toFixed(1),
      total_padded_km: +engineers.reduce((s, e) => s + e.padded_km, 0).toFixed(1),
    },
    run_usage: { geocode: 34, routes: 26, places: 9, gemini: 12 },
  },
  engineers,
};
