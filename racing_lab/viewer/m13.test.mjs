import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const { runs, version, loss, road } = JSON.parse(readFileSync("dist/m13.json"));
assert.equal(version, 9);
assert.equal(loss, 22);
assert.deepEqual(road[0].slice(1), road.at(-1).slice(1));
assert.ok(road.every((r, i) => !i || r[0] > road[i - 1][0]));
const expected = { "Stay out": 0, Early: 6, "Wear rule": 10, Late: 14 };
assert.deepEqual(Object.keys(runs), Object.keys(expected));
for (const [name, laps] of Object.entries(runs)) {
  assert.equal(laps.length, 20);
  let clock = 0,
    fuel = 40,
    wear = 0.14;
  for (const [i, { frames, gates, pit }] of laps.entries()) {
    assert.equal(gates.length, 16);
    assert.equal(gates[0], clock);
    assert.ok(gates.every((v, j) => !j || v > gates[j - 1]));
    assert.equal(pit, i + 1 === expected[name]);
    assert.equal(frames[0][0], 0);
    assert.equal(frames[0][10], fuel);
    assert.equal(frames[0][9], wear);
    assert.ok(Math.abs(frames.at(-1)[0] - gates.at(-1) + clock) < 0.00001);
    for (const [j, row] of frames.entries()) {
      assert.ok(row.length === 11 && row.every(Number.isFinite));
      if (j) assert.ok(row[0] > frames[j - 1][0] && row[1] > frames[j - 1][1]);
      assert.ok(row[10] <= fuel && row[10] > 0 && row[9] >= wear && row[9] < 1);
      fuel = row[10];
      wear = row[9];
    }
    if (pit) wear = 0;
    clock = gates.at(-1) + (pit ? loss : 0);
  }
}
const html = readFileSync("dist/m13.html", "utf8");
assert.ok(
  html.includes("data-detail") &&
    html.includes(JSON.stringify(JSON.parse(readFileSync("dist/m13.json")))),
);
console.log(
  "Verified 80 replay laps, pit charges, tyre resets, fuel, gates and embedded replay",
);
