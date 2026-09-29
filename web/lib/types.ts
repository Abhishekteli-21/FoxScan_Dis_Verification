export type Flag = "none" | "minor" | "major";

export interface Endpoint {
  raw: string; clean: string; lat: number | null; lng: number | null; geocode_confidence: string;
}
export interface Leg {
  row: number; sr_no: string; date: string;
  from: Endpoint; to: Endpoint;
  client: string; purpose: string;
  se_km: number | null; ai_km: number | null; ai_km_max: number | null;
  over_km: number | null; diff_km: number | null; flag: Flag; reasons: string[];
  route_polyline: string | null; needs_review: boolean;
}
export interface Engineer {
  employee_name: string; employee_id: string; month: string; source_file: string;
  status: string; se_total_km: number; ai_total_km: number; diff_km: number;
  flagged_count: number; padded_km: number; legs: Leg[]; error?: string;
}
export interface RunResult {
  run: {
    generated_at: string; engine: string; threshold: { km: number };
    totals: {
      se_count: number; leg_count: number; flagged_leg_count: number;
      se_total_km: number; ai_total_km: number; total_padded_km: number;
    };
    run_usage?: Record<string, number>;
  };
  engineers: Engineer[];
}
export interface Credits { used: number; limit: number; left: number; places: number; gemini: number; }
