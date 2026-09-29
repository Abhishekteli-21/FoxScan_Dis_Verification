export const fmt1 = (n: number | null | undefined) =>
  n == null ? "\u2014" : n.toFixed(1);

export const signed = (n: number | null | undefined) =>
  n == null ? "\u2014" : (n > 0 ? "+" : "") + n.toFixed(1);

export const round0 = (n: number) => Math.round(n).toLocaleString();

export const gmaps = (a: string, b: string) =>
  "https://www.google.com/maps/dir/?api=1&origin=" +
  encodeURIComponent(a) + "&destination=" + encodeURIComponent(b);

export const truncate = (s: string, n: number) =>
  s.length > n ? s.slice(0, n - 1) + "\u2026" : s;
