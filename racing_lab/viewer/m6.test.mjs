import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { limit, poses, sample } from "./sync.ts";
const m7 = process.argv.includes("--m7");
const d = JSON.parse(readFileSync(m7 ? "dist/m7.json" : "dist/m6.json"));
assert.equal(d.version, m7 ? 3 : 2);
for (const { base, early, late, selected } of d.runs) {
  for (const [a, b] of m7
    ? [
        [base, early],
        [base, late],
      ]
    : [
        [base, selected],
        [early, selected],
        [late, selected],
      ]) {
    for (const distance of [true, false]) {
      const max = limit(a, b, distance);
      const [x, y] = poses(a, b, max, distance);
      const last = b.frames.at(-1);
      assert.ok(Math.abs(last[1] - y[1]) < 1e-6);
      if (distance) assert.ok(Math.abs(x[1] - y[1]) < 1e-6);
      if (b.failure) {
        assert.ok(last[1] < 1200);
        assert.equal(last[8], 0);
        assert.ok(max < a.gates[3]);
      } else assert.equal(last[1], 1200);
      for (const [i, t] of b.gates.entries())
        assert.ok(Math.abs(sample(b.frames, d.gates[i], 1)[0] - t) < 0.01);
    }
  }
}
console.log(d.runs.length * (m7 ? 2 : 3), "pairs passed in both clock modes");
