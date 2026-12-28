import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { sample, poses, limit } from "./sync.ts";
const data = JSON.parse(readFileSync("dist/m9.json"));
assert.equal(data.version, 5);
assert.deepEqual(data.gates, [1200, 1800, 2147.5, 2192, 2400]);
for (const d of Object.values(data.derived)) {
  for (const series of [d.speed, d.brake])
    assert.deepEqual(
      series.map((r) => r[0]),
      Array.from({ length: 121 }, (_, i) => 1200 + i * 10),
    );
}
let count = 0;
for (const r of data.runs) {
  for (const a of [r.base, r.variants.live, r.variants.planner]) {
    for (const b of [r.variants.clean, r.variants.noisy, r.variants.stress]) {
      for (const run of [a, b]) {
        assert.equal(run.frames.length, run.grip.length + 1);
        for (const [i, s] of data.gates.entries())
          assert.ok(
            Math.abs(sample(run.frames, s, 1)[0] - run.gates[i]) < 0.01,
          );
      }
      for (const distance of [false, true]) {
        const [x, y] = poses(a, b, limit(a, b, distance), distance);
        assert.equal(x[1], 2400);
        assert.equal(y[1], 2400);
        for (const s of [1424, 1800, 2147.5, 2192]) {
          const [p, q] = poses(a, b, sample(a.frames, s, 1)[0], distance);
          assert.ok(Math.abs(p[+distance] - q[+distance]) < 0.000001);
        }
      }
      count++;
    }
  }
}
console.log(count, "T3–5 comparisons passed both clocks and gate checks");
