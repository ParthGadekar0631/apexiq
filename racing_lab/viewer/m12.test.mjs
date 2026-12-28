import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { sample, poses, limit } from "./sync.ts";
const data = JSON.parse(readFileSync("dist/m12.json"));
assert.equal(data.version, 8);
assert.equal(new Set(data.runs.map((r) => r.case + "-" + r.seed)).size, 30);
assert.deepEqual(data.gates.slice(-4), [2400, 2602, 2872, 3150]);
for (const d of Object.values(data.derived))
  for (const series of [d.speed, d.brake])
    assert.deepEqual(
      series.map((row) => row[0]),
      Array.from({ length: 271 }, (_, i) => 450 + 10 * i),
    );
for (const r of data.runs) {
  const a = r.base,
    b = r.variants.noisy;
  for (const run of [a, b]) {
    assert.equal(run.frames.length, run.grip.length + 1);
    assert.equal(run.grip[0][6], r.temp);
    assert.equal(run.grip[0][7], r.wear);
    assert.ok(
      run.grip.every(
        (g, i) =>
          g.length === 9 &&
          g.every(Number.isFinite) &&
          (!i || g[7] >= run.grip[i - 1][7]),
      ),
    );
    for (const [i, s] of data.gates.entries())
      assert.ok(Math.abs(sample(run.frames, s, 1)[0] - run.gates[i]) < 0.01);
  }
  for (const distance of [false, true]) {
    const [x, y] = poses(a, b, limit(a, b, distance), distance);
    assert.equal(x[1], 3150);
    assert.equal(y[1], 3150);
    for (const s of [930, 1424, 2400, 2602, 2872]) {
      const [p, q] = poses(a, b, sample(a.frames, s, 1)[0], distance);
      assert.ok(Math.abs(p[+distance] - q[+distance]) < 1e-6);
    }
  }
}
console.log("30 paired T1–7 replays passed both clocks, gates and tyre checks");
