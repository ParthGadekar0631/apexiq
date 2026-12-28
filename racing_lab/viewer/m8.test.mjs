import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { poses, limit } from "./sync.ts";
const d = JSON.parse(readFileSync("dist/m8.json"));
assert.equal(d.version, 4);
let count = 0;
for (const r of d.runs) {
  for (const a of [r.base, r.variants.live]) {
    for (const mode of ["clean", "noisy", "stress"]) {
      const b = r.variants[mode];
      assert.equal(b.grip.length, b.frames.length - 1);
      assert.equal(b.grip[0][1], 0.98);
      assert.ok(
        b.grip.every((row) =>
          row.slice(0, 3).every((x) => x >= 0.9 && x <= 1.06),
        ),
      );
      assert.equal(
        b.grip.some((g) => !g[4]),
        mode !== "clean",
      );
      for (const distance of [true, false]) {
        const max = limit(a, b, distance);
        const [x, y] = poses(a, b, max, distance);
        assert.ok(Math.abs(x[1] - a.frames.at(-1)[1]) < 1e-6);
        if (distance) assert.ok(Math.abs(x[1] - y[1]) < 1e-6);
        if (a.failure) assert.ok(x[1] < 1200 && a.gates.length < 4);
        else assert.equal(y[1], 1200);
      }
      count++;
    }
  }
}
console.log(count, "M8 comparisons verified in both clocks");
