import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { sample, poses } from "./sync.ts";
const d = JSON.parse(readFileSync("dist/replay.json"));
for (const { base, early, late } of d.runs) {
  for (const alt of [early, late]) {
    for (const a of [base, alt]) {
      for (const [i, s] of d.gates.entries()) {
        const r = sample(a.frames, s, 1);
        assert.ok(Math.abs(r[0] - a.gates[i]) < 0.01);
      }
      for (const row of a.frames)
        assert.deepEqual(sample(a.frames, row[0]), row);
    }
    for (let t = 0; t < base.gates[3]; t += 0.025) {
      const [p, q] = poses(base, alt, t, true);
      assert.ok(Math.abs(p[1] - q[1]) < 1e-7);
      assert.ok(Math.abs(poses(base, alt, t, false)[1][0] - t) < 1e-7);
    }
    assert.deepEqual(poses(base, alt, 20, false), [
      base.frames.at(-1),
      alt.frames.at(-1),
    ]);
  }
}
console.log("Six pairs passed pose, gate, seek, clamp and clock checks");
