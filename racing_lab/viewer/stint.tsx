import { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { Play, Pause, Flag, RotateCcw } from "lucide-react";
import { createScene } from "./scene";
import { sample, type Attempt } from "./sync";

type Lap = Attempt & { pit: boolean };
const { runs, road, loss, seed, lane } = JSON.parse(
  document.getElementById("data")!.textContent!,
) as {
  runs: Record<string, Lap[]>;
  road: number[][];
  loss: number;
  seed: number;
  lane?: number[][];
};
const names = Object.keys(runs);
const count = runs[names[0]].length;
const map = road
  .filter((_, i) => i % 10 === 0)
  .map(([, a, b, c, d]) => [(a + c) / 2, -(b + d) / 2]);
const xs = map.map((p) => p[0]),
  ys = map.map((p) => p[1]);
const rect = [
  Math.min(...xs) - 100,
  Math.min(...ys) - 100,
  Math.max(...xs) - Math.min(...xs) + 200,
  Math.max(...ys) - Math.min(...ys) + 200,
].join(" ");
const points = map.join(" ");
function time(t: number) {
  const ms = Math.round(1000 * t);
  return (
    Math.floor(ms / 60000) +
    "∶" +
    ((ms % 60000) / 1000).toFixed(3).padStart(6, "0")
  );
}
function signed(t: number) {
  return (t > 0 ? "+" : "") + t.toFixed(3) + " s";
}
function duration(l: Lap) {
  return l.frames.at(-1)![0];
}
function stop(name: string) {
  return runs[name].findIndex((l) => l.pit) + 1;
}
function App() {
  const [focus, setFocus] = useState(lane ? "M24 H" : "Wear rule"),
    [ref, setRef] = useState(lane ? "M37 H" : "Stay out");
  const [cost, setCost] = useState(loss),
    [view, setView] = useState("Chase"),
    [speed, setSpeed] = useState(1);
  const [lap, setLap] = useState(lane ? 23 : 10),
    [playing, play] = useState(false);
  const [t, seek] = useState(() =>
    lane
      ? runs[focus][lap].frames.find((f) => f[12] === 3)![0] - 1.8
      : runs[focus][lap].gates[11] - runs[focus][lap].gates[0] - 0.8,
  );
  const canvas = useRef<HTMLCanvasElement>(null),
    scene = useRef<ReturnType<typeof createScene> | null>(null);
  const [raceClock, setRaceClock] = useState(!!lane);
  const b = runs[focus][lap];
  const end = raceClock
      ? duration(b)
      : Math.max(duration(runs[ref][lap]), duration(b)),
    pos = Math.min(t, end);
  const clock = b.gates[0] + pos;
  const ghostLap = raceClock
    ? Math.max(0, runs[ref].filter((l) => l.gates[0] <= clock).length - 1)
    : lap;
  const a = runs[ref][ghostLap];
  const car = sample(b.frames, pos),
    ghost = sample(a.frames, raceClock ? clock - a.gates[0] : pos);
  function elapsed(name: string, i: number) {
    return (
      runs[name][i].gates.at(-1)! +
      (!lane && stop(name) && i >= stop(name) ? cost - loss : 0)
    );
  }
  const gap = (i: number) => elapsed(focus, i) - elapsed(ref, i);
  const max = Math.max(0.1, ...runs[ref].map((_, i) => Math.abs(gap(i))));
  function jump(i: number, at = 0) {
    play(false);
    setLap(i);
    seek(at);
  }
  useEffect(() => {
    const s = createScene(canvas.current!, road, a, b, false, lane);
    scene.current = s;
    return () => s.dispose();
  }, []);
  useEffect(() => {
    const s = scene.current!;
    s.replaceRuns(a, b);
    const draw = () => s.render(ghost, car, view, true);
    draw();
    window.addEventListener("resize", draw);
    return () => window.removeEventListener("resize", draw);
  }, [a, b, pos, view, raceClock]);
  useEffect(() => {
    if (!playing) return;
    let last = performance.now(),
      id = 0;
    function tick(now: number) {
      const delta = Math.max(0, now - last);
      last = now;
      seek((v) => Math.min(end, v + (delta * speed) / 1000));
      id = requestAnimationFrame(tick);
    }
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [playing, speed, end]);
  useEffect(() => {
    if (t >= end && playing) {
      if (lap < count - 1) {
        setLap(lap + 1);
        seek(0);
      } else play(false);
    }
  }, [playing, t, end, lap]);
  const sector =
    lane && car[12]
      ? ["", "Pit entry", "Limiter • 80 km/h", "Tyre change", "Pit exit"][
          car[12]
        ]
      : car[1] < 1100
        ? "Rettifilo"
        : car[1] < 1900
          ? "Curva Grande"
          : car[1] < 2410
            ? "Roggia"
            : car[1] < 2750
              ? "Lesmo 1"
              : car[1] < 3200
                ? "Lesmo 2"
                : car[1] < 3800
                  ? "Serraglio"
                  : car[1] < 4250
                    ? "Ascari"
                    : car[1] < 4930
                      ? "Back straight"
                      : car[1] < 5500
                        ? "Parabolica"
                        : "Main straight";
  return (
    <main className={lane ? "race" : ""}>
      <header>
        <h1>
          <i>ApexIQ</i> <span>/</span> Racing Lab
        </h1>
        <small>
          {lane ? "M14" : "M13"} &nbsp; • &nbsp; MONZA &nbsp; / &nbsp; {count}{" "}
          LAPS
        </small>
      </header>
      <div className="grid">
        <section>
          <div className="screen">
            <canvas ref={canvas} />
            <div className="badge">
              {raceClock ? time(clock) + " · " : null}L{lap + 1} &nbsp; / &nbsp;{" "}
              {sector}
            </div>
            <svg viewBox={rect}>
              <polygon
                points={points}
                fill="none"
                stroke="white"
                strokeWidth="29"
              />
              <circle cx={ghost[2]} cy={-ghost[3]} r="70" fill="#c2fa48" />
              <circle cx={car[2]} cy={-car[3]} r="52" fill="#ff674f" />
            </svg>
            <strong>
              {pos >= duration(b) ? "Finish" : Math.round(car[5] * 3.6)}{" "}
              <small>{pos < duration(b) && "KM/H"}</small>
            </strong>
          </div>
          <div className="row">
            <button
              className="action"
              aria-label={playing ? "Pause" : "Play"}
              onClick={() => {
                if (pos >= end) seek(0);
                play(!playing);
              }}
            >
              {playing ? <Pause /> : <Play />}
            </button>
            <button aria-label="Restart lap" onClick={() => jump(lap)}>
              <RotateCcw size={16} />
            </button>
            <input
              aria-label="Lap clock"
              type="range"
              min="0"
              max={end}
              step=".01"
              value={pos}
              onChange={(e) => jump(lap, +e.target.value)}
            />
            {time(pos)}
            <select
              aria-label="Playback speed"
              value={speed}
              onChange={(e) => setSpeed(+e.target.value)}
            >
              {[0.25, 0.5, 1, 2, 5, ...(lane ? [10, 25] : [])].map((v) => (
                <option key={v} value={v}>
                  {v}×
                </option>
              ))}
            </select>
          </div>
          <div className="row wrap">
            <select
              aria-label="Camera"
              value={view}
              onChange={(e) => setView(e.target.value)}
            >
              {["Chase", "Front", "Trackside", "Overhead"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            {Object.entries({
              T1: 1,
              Lesmos: 8,
              Ascari: 11,
              Parabolica: 14,
            }).map(([s, i]) => (
              <button
                key={i}
                onClick={() => jump(lap, b.gates[i] - b.gates[0] - 0.8)}
              >
                {s}
              </button>
            ))}
            {lane ? null : (
              <button disabled={!stop(focus)} onClick={() => jump(stop(focus))}>
                After pit
              </button>
            )}
          </div>
          {lane && (
            <div className="row wrap pitlinks">
              <select
                aria-label="Sync"
                value={raceClock ? "Race clock" : "Lap clock"}
                onChange={(e) => setRaceClock(e.target.value === "Race clock")}
              >
                <option>Race clock</option>
                <option>Lap clock</option>
              </select>
              {runs[focus].map(
                (l, i) =>
                  l.pit && (
                    <div key={i}>
                      L{i + 1}{" "}
                      {["Entry", "Box", "Exit"].map((label, j) => (
                        <button
                          key={label}
                          onClick={() =>
                            jump(
                              i,
                              l.frames.find((f) => f[12] === [1, 3, 4][j])![0] -
                                (j === 0 ? 1.3 : 0.6),
                            )
                          }
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  ),
              )}
            </div>
          )}
        </section>
        <aside>
          <h2>Strategy comparison</h2>
          {[
            [focus, car],
            [ref, ghost],
          ].map(([name, row], i) => {
            const n = String(name),
              f = row as number[];
            return (
              <article key={i}>
                <div className="row">
                  <b>{i ? "Ghost" : "Focus"}</b>
                  <select
                    aria-label={i ? "Ghost strategy" : "Focus strategy"}
                    value={n}
                    onChange={(e) => {
                      const next = e.target.value;
                      if (i) {
                        if (next === focus) setFocus(ref);
                        setRef(next);
                      } else {
                        if (next === ref) setRef(focus);
                        setFocus(next);
                      }
                    }}
                  >
                    {names.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                  <small>
                    {lane ? (
                      <span className={"tyre tyre" + f[11]}>
                        {["SOFT", "MEDIUM", "HARD"][f[11]]}
                      </span>
                    ) : stop(n) ? (
                      "Pit L" + stop(n)
                    ) : (
                      "No pit"
                    )}
                  </small>
                </div>
                <div className="stats">
                  {["km/h", "wear", "tread °C", "fuel"].map((u, j) => (
                    <div key={u}>
                      {
                        [
                          Math.round(f[5] * 3.6),
                          (f[9] * 100).toFixed(1) + "%",
                          Math.round(f[8]),
                          f[10].toFixed(1) + " kg",
                        ][j]
                      }
                      <small>{u}</small>
                    </div>
                  ))}
                </div>
                <div className="meter">
                  <div style={{ width: f[9] * 100 + "%" }} />
                </div>
                <small className="row">
                  Lap {(i ? ghostLap : lap) + 1} · {time(duration(i ? a : b))}{" "}
                  <output>Finish {time(elapsed(n, count - 1))}</output>
                </small>
              </article>
            );
          })}
          <div className="row">
            <Flag size={17} /> Finish gap{" "}
            <output>{signed(gap(count - 1))}</output>
          </div>
          <p>
            {focus} finishes {Math.abs(gap(count - 1)).toFixed(3)} s{" "}
            {gap(count - 1) > 0 ? "behind" : "ahead of"} {ref}.
          </p>
          <div className="row">
            {lane ? (
              <small>80 km/h limiter · 2.9 s stationary · No refuelling</small>
            ) : (
              <>
                <label htmlFor="cost">Pit loss</label>
                <input
                  type="range"
                  min="0"
                  max="35"
                  id="cost"
                  value={cost}
                  onChange={(e) => setCost(+e.target.value)}
                />
                {cost} s <button onClick={() => setCost(loss)}>Reset</button>
              </>
            )}
          </div>
          <p>
            {lane
              ? "Race clock follows elapsed time. Lap clock aligns lap starts. Gaps include pit travel and service. M37 H means medium to hard on lap 37."
              : "Net time added after the stop lap. Cars replay from equal lap starts. The pit lane is skipped."}
          </p>
        </aside>
      </div>
      {lane && (
        <div className="ranking">
          {[...names]
            .sort((x, y) => elapsed(x, count - 1) - elapsed(y, count - 1))
            .map((name, i, list) => (
              <button
                key={name}
                aria-label={"Compare " + name}
                className={name === focus ? "active" : ""}
                onClick={() => {
                  if (name === ref) setRef(focus);
                  setFocus(name);
                  jump(
                    stop(name) - 1,
                    runs[name][stop(name) - 1].frames.find(
                      (f) => f[12] === 1,
                    )![0] - 1,
                  );
                }}
              >
                {i + 1} · {name}
                <small>
                  {i
                    ? signed(
                        elapsed(name, count - 1) - elapsed(list[0], count - 1),
                      )
                    : time(elapsed(name, count - 1))}
                </small>
              </button>
            ))}
        </div>
      )}
      <footer>
        <div className="row">
          <h2>Gap at each lap finish</h2>
          <small>+ BEHIND &nbsp; / &nbsp; − AHEAD</small>
          <output>
            L{lap + 1} &nbsp; {signed(gap(lap))}
          </output>
        </div>
        <div className="bars">
          {runs[focus].map((l, i) => (
            <button
              key={i}
              aria-label={"Lap " + (i + 1)}
              title={signed(gap(i))}
              className={lap === i ? "active" : ""}
              onClick={() => jump(i)}
            >
              <div>
                <em
                  style={{
                    height: Math.max(2, (Math.abs(gap(i)) * 48) / max) + "%",
                    [gap(i) > 0 ? "bottom" : "top"]: "50%",
                  }}
                />
              </div>
              {i + 1}
              {(l.pit || runs[ref][i].pit) && " P"}
            </button>
          ))}
        </div>
      </footer>
      <p>
        Dry simulation • 35°C track • M12 PPO seed {seed} •{" "}
        {lane
          ? "105 kg starting fuel • S soft / M medium / H hard • P marks a stop for either strategy. Guided pit route and compound performance are simulated."
          : "40 kg starting fuel • Wear rule changes tyres at ≥43% wear with at least five laps left. P marks a stop for either strategy."}
      </p>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
