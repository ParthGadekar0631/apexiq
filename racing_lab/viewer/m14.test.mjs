import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const raw = readFileSync("dist/m14.json", "utf8"),
  { runs, road, lane, version } = JSON.parse(raw);
assert.equal(version, 10);
assert.equal(Object.keys(runs).length, 7);
assert.equal(lane[0][0], 5440);
assert.equal(lane.at(-1)[0], 6230);
assert.deepEqual(road[0].slice(1), road.at(-1).slice(1));
const scores = readFileSync("../../docs/racing-lab/m14/results.csv", "utf8")
  .trim()
  .split(/\r?\n/)
  .map((s) => s.split(","));
for (const [name, laps] of Object.entries(runs)) {
  assert.equal(laps.length, 53);
  let clock = 0,
    fuel = 105,
    compound = "SMH".indexOf(name[0]),
    changes = 0;
  for (const [i, { frames, gates, pit }] of laps.entries()) {
    assert.equal(gates[0], clock);
    assert.ok(gates.every((g, j) => !j || g > gates[j - 1]));
    assert.ok(Math.abs(gates.at(-1) - clock - frames.at(-1)[0]) < 0.00001);
    clock = gates.at(-1);
    assert.equal(frames[0][11], compound);
    assert.equal(
      pit,
      name
        .match(/\d+/g)
        .map(Number)
        .includes(i + 1),
    );
    assert.deepEqual(
      [...new Set(frames.map((f) => f[12]))],
      pit ? [0, 1, 2, 3, 4] : [0],
    );
    for (const [j, row] of frames.entries()) {
      assert.ok(row.length === 13 && row.every(Number.isFinite));
      if (j) {
        const prev = frames[j - 1],
          dt = row[0] - prev[0];
        assert.ok(dt > 0 && row[1] >= prev[1]);
        assert.ok(
          Math.hypot(row[2] - prev[2], row[3] - prev[3]) < dt * 100 + 0.02,
        );
        if (prev[12] === 3) {
          assert.ok(Math.abs(dt - 2.9) < 0.00002);
          assert.equal(row[5] + prev[5], 0);
          assert.deepEqual(row.slice(1, 4), prev.slice(1, 4));
          assert.equal(row[9], 0);
          assert.notEqual(row[11], compound);
          compound = row[11];
          changes++;
        }
      }
      if (row[12] === 2) assert.ok(row[5] * 3.6 <= 80.001);
      assert.equal(compound, row[11]);
      assert.ok(row[10] <= fuel && row[10] > 0 && row[9] < 1);
      fuel = row[10];
    }
  }
  const result = scores.find((r) => r[0] === "42" && r[1] === name);
  assert.equal(changes, +result[2]);
  assert.equal(clock, +result[3]);
}
assert.ok(
  readFileSync("dist/m14.html", "utf8").includes(
    JSON.stringify(JSON.parse(raw)),
  ),
);
console.log("371 laps and eight stops verified against seed 42 results");
