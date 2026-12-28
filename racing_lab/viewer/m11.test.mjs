import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { sample, poses, limit } from "./sync.ts";
const data = JSON.parse(readFileSync("dist/m11.json"));
assert.equal(data.version, 7);
assert.deepEqual(data.gates, [450, 930, 974.5, 1200, 1800, 2147.5, 2192, 2400]);
for (const d of Object.values(data.derived)) {
  for (const series of [d.speed, d.brake])
    assert.deepEqual(
      series.map((r) => r[0]),
      Array.from({ length: 196 }, (_, i) => 450 + i * 10),
    );
}
let count = 0;
for (const r of data.runs) {
  for (const a of [r.base, r.variants.live, r.variants.m10, r.variants.coast]) {
    for (const b of [r.variants.clean, r.variants.noisy, r.variants.stress]) {
      for (const run of [a, b]) {
        assert.equal(run.frames.length, run.grip.length + 1);
        if (run !== r.variants.m10)
          assert.ok(
            run.frames.every(
              (row) =>
                row.length === 12 &&
                row.every(Number.isFinite) &&
                row[10] > 0 &&
                row[11] > 0,
            ),
          );
        for (const [i, s] of data.gates.entries())
          assert.ok(
            Math.abs(sample(run.frames, s, 1)[0] - run.gates[i]) < 0.01,
          );
      }
      for (const distance of [false, true]) {
        const [x, y] = poses(a, b, limit(a, b, distance), distance);
        assert.equal(x[1], 2400);
        assert.equal(y[1], 2400);
        for (const s of [930, 974.5, 1200, 1424, 1800, 2147.5, 2192]) {
          const [p, q] = poses(a, b, sample(a.frames, s, 1)[0], distance);
          assert.ok(Math.abs(p[+distance] - q[+distance]) < 0.000001);
        }
      }
      count++;
    }
  }
}
assert.equal(count, 72);
const model = JSON.parse(readFileSync("dist/formula11.json"));
for (const key of [
  "body_trim",
  "wheel_gold",
  "body_paint",
  "wheel_tyre",
  "wheel_metal",
  "body_carbon",
]) {
  assert.ok(
    model[key].length > 0 &&
      model[key].length % 18 === 0 &&
      model[key].every(Number.isFinite),
  );
}
console.log(count, "T1–5 comparisons passed both clocks and gate checks");
