export type Attempt = {
  grip?: number[][];
  failure?: string;
  frames: number[][];
  gates: number[];
};
export type Pair = {
  case: number;
  variants?: Record<string, Attempt>;
  target?: number;
  onset?: number;
  grip_scale: number;
  speed_delta_mps: number;
  lateral_m: number;
  base: Attempt;
  early: Attempt;
  late: Attempt;
  selected?: Attempt;
  steps?: number;
  seed?: number;
  source?: string;
};
export type Data = {
  version: number;
  run: string;
  selection?: { run: string };
  road: number[][];
  gates: number[];
  runs: Pair[];
  failure: Attempt | null;
  derived: Record<string, { speed: number[][]; brake: number[][] }>;
};
export function sample(rows: number[][], value: number, axis = 0) {
  let l = 0,
    h = rows.length - 1;
  if (value <= rows[0][axis]) return rows[0];
  if (value >= rows[h][axis]) return rows[h];
  while (h - l > 1) {
    const m = (l + h) >> 1;
    if (rows[m][axis] <= value) l = m;
    else h = m;
  }
  const a = rows[l],
    b = rows[h],
    u = (value - a[axis]) / (b[axis] - a[axis]);
  return a.map((x, i) => (i >= 7 ? x : x + (b[i] - x) * u));
}
export function poses(a: Attempt, b: Attempt, t: number, distance: boolean) {
  const primary = sample(a.frames, t);
  return [
    primary,
    distance ? sample(b.frames, primary[1], 1) : sample(b.frames, t),
  ];
}

export function limit(a: Attempt, b: Attempt, distance: boolean) {
  const last = b.frames.at(-1)!;
  if (b.failure) return distance ? sample(a.frames, last[1], 1)[0] : last[0];
  const end = a.frames.at(-1)![0];
  return distance || a.failure ? end : Math.max(end, last[0]);
}
