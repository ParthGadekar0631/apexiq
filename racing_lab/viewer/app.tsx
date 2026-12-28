import React, { useState, useRef, useEffect, useMemo } from "react";
import { Tyres } from "./tyres";
import { createRoot } from "react-dom/client";
import {
  Play,
  Pause,
  RotateCcw,
  Flag,
  Eye,
  EyeOff,
  Activity,
  Maximize,
  TriangleAlert,
} from "lucide-react";
import { sample, poses, limit, type Attempt, type Data } from "./sync";
import { createScene } from "./scene";
const data: Data = JSON.parse(document.getElementById("data")!.textContent!);
const m6 = data.selection;
const m12 = data.version === 8;
const m11 = m12 || data.version === 7;
const m10 = m11 || data.version === 6;
const generation = m12 ? "M12" : m11 ? "M11" : "M10";
const m9 = m10 || data.version === 5;
const m8 = data.version === 4 || m9;
const origin = data.gates[0],
  span = data.gates.at(-1)! - origin;
const ticks = Array.from({ length: 6 }, (_, i) => origin + (span * i) / 5);
const firstTurn = m12 ? 8 : m10 ? 1 : m9 ? 2 : 1;
function referenceCar(pair: Data["runs"][number], name: string) {
  if (name === "Live" || name === "PPO live") return pair.variants!.live;
  if (name === "M10") return pair.variants!.m10;
  if (name === "Brake only") return pair.variants!.coast;
  if (name === "M8") return pair.variants!.m8;
  if (name === "Nominal") return pair.variants!.planner;
  return pair.base;
}
const m7 = data.version === 3;
const end = (a: Attempt) => a.frames.at(-1)![0];
const ms = (t: number) =>
  (t > 0 ? "+" : "") +
  (m9 && Math.abs(t) < 0.001 ? (t * 1000).toFixed(2) : Math.round(t * 1000)) +
  " ms";
function Toggle({
  items,
  value,
  set,
}: {
  items: string[];
  value: string;
  set: (s: string) => void;
}) {
  return (
    <div className="toggle">
      {items.map((item) => (
        <button
          key={item}
          aria-pressed={value === item}
          onClick={() => set(item)}
        >
          {item}
        </button>
      ))}
    </div>
  );
}
function Track({
  a,
  b,
  x,
  y,
  camera,
  show,
  failed,
}: {
  a: Attempt;
  b: Attempt;
  x: number[];
  y: number[];
  camera: string;
  show: boolean;
  failed: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null),
    scene = useRef<ReturnType<typeof createScene> | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    try {
      scene.current = createScene(ref.current!, data.road, a, b, failed);
    } catch (e) {
      console.error(e);
      setError(true);
    }
    return () => {
      scene.current?.dispose();
      scene.current = null;
    };
  }, [m11 ? null : a, m11 ? null : b, failed]);
  useEffect(() => {
    if (m11) scene.current?.replaceRuns(a, b);
  }, [a, b]);
  useEffect(() => {
    scene.current?.render(x, y, camera, show);
  }, [x, y, camera, show]);
  const latest = useRef(() => {});
  latest.current = () => scene.current?.render(x, y, camera, show);
  useEffect(() => {
    const resize = new ResizeObserver(() => latest.current());
    resize.observe(ref.current!);
    return () => resize.disconnect();
  }, []);
  return (
    <>
      <canvas aria-label="Simulated chicane" ref={ref} />
      {error && (
        <p>
          3D unavailable. Enable WebGL 2 and reload. Telemetry is still
          available.
        </p>
      )}
    </>
  );
}
function Metrics({
  r,
  title,
  second = false,
}: {
  r: number[];
  title: string;
  second?: boolean;
}) {
  const warn = r[8] < 0.25;
  return (
    <div className={"metrics " + (second ? "ppo" : "")}>
      <div className="flex">
        <strong>
          <i />
          {title}
        </strong>
        <code>{r[0].toFixed(3)} s</code>
      </div>
      <div className="flex speed">
        <div>
          {(r[5] * 3.6).toFixed(1)} <small>km/h</small>
        </div>
        <code>{r[1].toFixed(1)} m</code>
      </div>
      {["Throttle", "Brake"].map((name, i) => {
        const v = Math.max(0, r[7] * (i ? -1 : 1)) * 100;
        return (
          <div className="bar" key={name}>
            {name}
            <span>
              <b
                style={{
                  width: v + "%",
                  background: i ? "#ff7056" : "var(--green)",
                }}
              />
            </span>
            <code>{v.toFixed(0)}%</code>
          </div>
        );
      })}
      <div className="flex detail">
        <span>Steer {((r[6] * 180) / Math.PI).toFixed(1)}°</span>
        <span className={warn ? "warn" : ""}>
          {warn ? "⚠ " : ""}Clearance {r[8].toFixed(2)} m
        </span>
      </div>
      {m11 && r.length >= 12 && (
        <>
          <div className="flex detail">
            <span>Effective slip</span>
            <code>{r[9].toFixed(2)}°</code>
          </div>
          <div className="flex detail">
            <span>Downforce {r[10]} N</span>
            <span>Drag {r[11]} N</span>
          </div>
        </>
      )}
    </div>
  );
}
const X = (s: number) => ((s - origin) * 1000) / span,
  Y = (v: number) => 125 - v / 3;
function Plot({
  a,
  b,
  driver,
  failed,
}: {
  a: Attempt;
  b: Attempt;
  driver: string;
  failed: boolean;
}) {
  const band = data.derived[driver];
  const curve = (d: Attempt) =>
    d.frames.map((r) => X(r[1]) + "," + Y(r[5] * 3.6)).join(" ");
  const points = (col: number, reverse = false) =>
    (reverse ? [...band.speed].reverse() : band.speed)
      .map((r) => X(r[0]) + "," + Y(r[col]))
      .join(" ");
  return (
    <>
      {[0, 100, 200, 300].map((v) => (
        <path key={v} d={"M0 " + Y(v) + "h1000"} stroke="#30363e" />
      ))}
      {band && (
        <>
          <polygon
            points={points(1) + " " + points(3, true)}
            fill="#77bcff"
            opacity=".3"
          />
          <polyline
            points={points(2)}
            stroke="#87caff"
            strokeWidth="2"
            fill="none"
          />
          {band.brake
            .filter((r) => r[2] >= 50)
            .map((r) => (
              <rect
                key={r[0]}
                x={X(r[0]) - 5000 / span}
                y="130"
                width={10000 / span + 0.1}
                height="4"
                fill="#87caff"
              />
            ))}
        </>
      )}
      {[a, ...(failed ? [] : [b])].map((d, i) => {
        const marks = (
          m12 ? [450, 1800, 2400, 2700] : m10 ? [450, 1800] : [origin]
        ).map((s) =>
          d.frames.find((r) => r[1] >= s && r[7] < (m10 ? -0.16 : -0.05)),
        );
        return (
          <g
            key={i}
            stroke={i || failed ? "#ff725c" : "#c2fa48"}
            strokeWidth="2.5"
            fill="none"
            strokeDasharray={i ? "6 4" : ""}
          >
            <polyline points={curve(d)} />
            {marks.map(
              (brake, i) =>
                brake && (
                  <path
                    key={i}
                    d={"M" + X(brake[1]) + " 0v125"}
                    strokeWidth="1"
                  />
                ),
            )}
          </g>
        );
      })}
    </>
  );
}
function gripAt(b: Attempt, t: number) {
  const rows = b.grip!;
  return rows[Math.min(rows.length - 1, Math.floor(t * 100 + 1e-6))];
}
const pct = (v: number) => (v * 100).toFixed(1) + "%";
function Grip({
  a,
  b,
  x,
  y,
  go,
}: {
  a: Attempt;
  b: Attempt;
  x: number[];
  y: number[];
  go: (s: number) => void;
}) {
  const reading = gripAt(b, y[0]);
  const baseline = m12
    ? a
    : m11 &&
        data.runs.some((p) => p.variants?.m10 === a || p.variants?.coast === a)
      ? a
      : m10
        ? data.runs.find((pair) => pair.variants?.m8 === a)?.variants?.m8
        : undefined;
  const graph = useMemo(() => {
    const rows = b.grip!;
    const pts = (f: (g: number[]) => number) =>
      rows.map((g, i) => X(b.frames[i][1]) + "," + (1.07 - f(g)) * 500);
    const bounds = (sign: number) =>
      pts((g) => Math.min(1.06, Math.max(0.9, g[1] + sign * g[3])));
    return (
      <>
        <polygon
          points={[...bounds(1), ...bounds(-1).reverse()].join(" ")}
          fill="#ff8065"
          opacity=".15"
        />
        {[0.9, 0.98, 1.06].map((n) => (
          <path
            key={n}
            d={"M0 " + (1.07 - n) * 500 + "h1000"}
            stroke="#424953"
          />
        ))}
        {baseline && (
          <polyline
            stroke="#c2fa48"
            strokeWidth="1.6"
            fill="none"
            points={baseline
              .grip!.map(
                (g, i) => X(baseline.frames[i][1]) + "," + (1.07 - g[1]) * 500,
              )
              .join(" ")}
          />
        )}
        {[0, 2, 1].map((i) => (
          <polyline
            key={i}
            fill="none"
            strokeWidth="2"
            stroke={["#89ccff", "#ff785c", "#f6e8a2"][i]}
            strokeDasharray={["", "7 3", "2 3"][i]}
            points={pts((g) => g[i]).join(" ")}
          />
        ))}
        {rows.map(
          (g, i) =>
            !g[4] && (
              <rect
                key={i}
                x={X(b.frames[i][1])}
                y="89"
                width="1"
                height="4"
                fill="#ff7056"
              />
            ),
        )}
      </>
    );
  }, [b, baseline]);
  return (
    <section className="chart grip">
      <div className="flex wrap">
        <h2>
          {m12 ? "Effective grip" : "Surface grip"}{" "}
          <small>
            AT {m10 ? generation : "M8"} · {y[1].toFixed(1)} M
          </small>
        </h2>
        <div className="tools">
          <code style={{ color: "#89ccff" }}>Actual {pct(reading[0])}</code>
          {baseline && (
            <code style={{ color: "#c2fa48" }}>
              {m11 ? "Reference" : "M8"} estimate{" "}
              {pct(gripAt(a, sample(a.frames, y[1], 1)[0])[1])}
            </code>
          )}
          <code style={{ color: "#ff785c" }}>
            {m10 ? generation + " estimate" : "Estimate"} {pct(reading[1])}
          </code>
          <code style={{ color: "#f6e8a2" }}>Applied {pct(reading[2])}</code>
          <code>
            {m9 ? "Reference" : "M7"} input {pct(gripAt(a, x[0])[2])}
          </code>
        </div>
      </div>
      <div className="plot">
        <div className="axis">
          {[106, 98, 90].map((n, i) => (
            <span key={n} style={{ top: 5 + i * 40 + "%" }}>
              {n}%
            </span>
          ))}
        </div>
        <svg
          viewBox="0 0 1000 100"
          preserveAspectRatio="none"
          onClick={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            go(origin + (span * (e.clientX - r.left)) / r.width);
          }}
        >
          {graph}
          <path d={"M" + X(y[1]) + " 0v94"} stroke="white" />
        </svg>
        <div className="flex">
          {ticks.map((s) => (
            <span key={s}>{s} m</span>
          ))}
        </div>
      </div>
      <p>
        Shading shows the filter’s uncertainty estimate. Red ticks mark missing
        packets. The dotted line shows the conservative grip used for control.
        Click the chart to seek.
      </p>
    </section>
  );
}
const route = m9
  ? data.road
      .filter((r, i) => i % 5 === 0 && r[0] >= origin && r[0] <= origin + span)
      .map((r) => [(r[1] + r[3]) / 2, -(r[2] + r[4]) / 2].join(","))
      .join(" ")
  : "";
const roadBox = (() => {
  const x = data.road.map((r) => r[1]),
    y = data.road.map((r) => -r[2]);
  return [
    Math.min(...x) - 90,
    Math.min(...y) - 90,
    Math.max(...x) - Math.min(...x) + 180,
    Math.max(...y) - Math.min(...y) + 180,
  ].join(" ");
})();
function App() {
  const [index, select] = useState(0),
    [reference, compare] = useState(
      m12 ? "M11" : m11 ? "M10" : m10 ? "M8" : m9 ? "Aware" : "Entry",
    ),
    [stage, checkpoint] = useState(
      m8 ? "Noisy" : m7 ? "M7" : m6 ? "Optimized" : "250k",
    ),
    [mode, sync] = useState(m11 ? "Distance" : "Time"),
    [camera, view] = useState(m11 ? "Front" : m10 ? "Chase" : "Overhead"),
    [visible, toggle] = useState(true),
    [rate, change] = useState("1×"),
    [play, start] = useState(false),
    [t, seek] = useState(
      (m10 ? referenceCar(data.runs[0], reference) : data.runs[0].base).gates[
        firstTurn
      ],
    ),
    [driver, overlay] = useState("VER");
  const failed = index === -1,
    pair = data.runs[Math.max(0, index)],
    a = failed
      ? data.failure!
      : m8
        ? referenceCar(pair, reference)
        : !m6 || stage === "Optimized"
          ? pair.base
          : stage === "Old 25k"
            ? pair.early
            : pair.late,
    primary = m9
      ? reference
      : m8
        ? "M7 " + reference
        : m6
          ? stage
          : "Optimized",
    policyName = m10 ? generation : m8 ? "M8" : m7 ? stage : m6 ? "M6" : "PPO",
    candidate = m8
      ? policyName + " " + stage
      : m7
        ? stage
        : m6
          ? "M6 · " + pair.steps! / 1000 + "k"
          : "PPO · " + stage,
    b = failed
      ? a
      : m8
        ? pair.variants![stage.toLowerCase()]
        : (pair.selected ??
          (stage === "250k" || stage === "M7" ? pair.late : pair.early));
  const distance = mode === "Distance",
    max = limit(a, b, distance);
  const [x, y] = poses(a, b, Math.min(t, max), distance);
  const plot = useMemo(
    () => <Plot a={a} b={b} driver={driver} failed={failed} />,
    [a, b, driver, failed],
  );
  const jump = (v: number) => {
    start(false);
    seek(Math.min(v, max));
  };
  const run = () => {
    if (t >= max) seek(0);
    start(!play);
  };
  useEffect(() => {
    if (!play) return;
    const origin = performance.now(),
      initial = t;
    let handle = 0;
    function frame(now: number) {
      const next =
        initial + (Math.max(0, now - origin) / 1000) * parseFloat(rate);
      seek(Math.min(next, max));
      if (next >= max) start(false);
      else handle = requestAnimationFrame(frame);
    }
    handle = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(handle);
  }, [play, rate, max]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if ((e.target as HTMLElement).matches("button,select,input")) return;
      if (e.code === "Space") {
        e.preventDefault();
        run();
      }
      if (e.key === "ArrowRight" || e.key === "ArrowLeft")
        jump(Math.max(0, t + (e.key === "ArrowRight" ? 0.01 : -0.01)));
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  const tight = useMemo(
    () => b.frames.reduce((r, f) => (f[8] < r[8] ? f : r)),
    [b],
  );
  const band =
    data.derived[driver]?.speed[Math.round(((m10 ? y : x)[1] - origin) / 10)];
  const delta = end(b) - end(a);
  const brake = (m11 || (m10 && !distance) ? b : a).frames.find(
    (r) => r[7] < (m10 ? -0.16 : -0.05),
  );
  return (
    <main>
      <header className="flex">
        <div className="brand">
          <em>///</em> ApexIQ <span>RACING LAB</span>
        </div>
        <small>
          MONZA-INSPIRED SIMULATION　 /　{" "}
          {m10
            ? generation
            : m9
              ? "M9"
              : m8
                ? "M8"
                : m7
                  ? "M7"
                  : m6
                    ? "M6"
                    : "M5"}
        </small>
      </header>
      <section className="flex heading">
        <div>
          <small className="accent">
            ITALY　 /　 TURNS{" "}
            {m12 ? "01 — 07" : m10 ? "01 — 05" : m9 ? "03 — 05" : "01 — 02"}
          </small>
          <h1>
            {m10
              ? m12
                ? "Rettifilo to Lesmo"
                : "Rettifilo to Roggia"
              : m9
                ? "Curva Grande & Roggia"
                : "Variante del Rettifilo"}
          </h1>
        </div>
        <div className="tools">
          {m12 ? (
            <>
              <span>Tyres</span>
              <select
                aria-label="Scenario"
                value={pair.case}
                onChange={(e) => {
                  const next = data.runs.findIndex(
                    (r) => r.case === +e.target.value && r.seed === pair.seed,
                  );
                  select(next);
                  start(false);
                  seek(data.runs[next].base.gates[8]);
                }}
              >
                {data.runs
                  .filter((r) => r.seed === pair.seed)
                  .map((r) => (
                    <option key={r.case} value={r.case}>
                      {r.source} · {r.base.grip![0][6].toFixed(0)}°C ·{" "}
                      {pct(r.base.grip![0][7])} wear
                    </option>
                  ))}
              </select>
              <span>Seed</span>
              <Toggle
                items={data.runs
                  .filter((r) => r.case === pair.case)
                  .map((r) => String(r.seed))}
                value={String(pair.seed)}
                set={(seed) => {
                  const next = data.runs.findIndex(
                    (r) => r.seed === +seed && r.case === pair.case,
                  );
                  select(next);
                  start(false);
                  seek(sample(data.runs[next].base.frames, x[1], 1)[0]);
                }}
              />
            </>
          ) : (
            <>
              {" "}
              <select
                aria-label="Scenario"
                value={index}
                onChange={(e) => {
                  const i = +e.target.value;
                  select(i);
                  start(false);
                  const r = data.runs[Math.max(0, i)];
                  seek(
                    i < 0
                      ? 0
                      : (m8
                          ? referenceCar(r, reference)
                          : stage === "Old 25k"
                            ? r.early
                            : stage === "Old 250k"
                              ? r.late
                              : r.base
                        ).gates[firstTurn],
                  );
                }}
              >
                {data.runs.map((r, i) => (
                  <option key={i} value={i}>
                    {r.source} Case {r.case} · {pct(r.grip_scale)}
                    {m8 && r.target !== r.grip_scale
                      ? " → " + pct(r.target!)
                      : " grip"}
                  </option>
                ))}
                {data.failure && <option value="-1">M3 · DQN failure</option>}
              </select>
              {!failed && (
                <>
                  {m8 && (
                    <>
                      <span>{m9 ? "Reference" : "M7"}</span>
                      <Toggle
                        items={
                          m10
                            ? m11
                              ? ["M10", "Brake only", "Aware", "PPO live"]
                              : ["M8", "Aware", "PPO live"]
                            : m9
                              ? ["Nominal", "Aware", "PPO live"]
                              : ["Entry", "Live"]
                        }
                        value={reference}
                        set={(v) => {
                          const next = referenceCar(pair, v);
                          start(false);
                          compare(v);
                          seek(
                            Math.min(
                              distance ? sample(next.frames, x[1], 1)[0] : t,
                              limit(next, b, distance),
                            ),
                          );
                        }}
                      />
                      <span>{policyName}</span>
                    </>
                  )}
                  {m7 && <span>Ghost · seed {pair.seed}</span>}
                  {m6 && <span>M6 · seed {pair.seed} vs</span>}
                  <Toggle
                    items={
                      m8
                        ? ["Clean", "Noisy", "Stress"]
                        : m7
                          ? ["M6", "M7"]
                          : m6
                            ? ["Optimized", "Old 25k", "Old 250k"]
                            : ["25k", "250k"]
                    }
                    value={stage}
                    set={(s) => {
                      checkpoint(s);
                      start(false);
                      if (m8) {
                        seek(
                          Math.min(
                            t,
                            limit(a, pair.variants![s.toLowerCase()], distance),
                          ),
                        );
                        return;
                      }
                      const next =
                        s === "Old 25k"
                          ? pair.early
                          : s === "Old 250k"
                            ? pair.late
                            : pair.base;
                      seek(
                        Math.min(
                          distance ? sample(next.frames, x[1], 1)[0] : t,
                          m7
                            ? limit(
                                next,
                                s === "M7" ? pair.late : pair.early,
                                distance,
                              )
                            : m6
                              ? limit(next, b, distance)
                              : end(next),
                        ),
                      );
                    }}
                  />
                </>
              )}
            </>
          )}{" "}
        </div>
      </section>
      <div className="grid">
        <article>
          <div className="viewport">
            <Track
              a={a}
              b={b}
              x={x}
              y={y}
              camera={camera}
              show={visible && !failed}
              failed={failed}
            />
            <div className="float flex">
              <Toggle
                items={
                  m10
                    ? ["Overhead", "Chase", "Trackside", "Front"]
                    : ["Overhead", "Chase", "Trackside"]
                }
                value={camera}
                set={view}
              />
              <div className="tools">
                {!failed && (
                  <button
                    aria-pressed={visible}
                    onClick={() => toggle(!visible)}
                  >
                    {visible ? <Eye /> : <EyeOff />} Ghost
                  </button>
                )}
                <button
                  aria-label="Fullscreen"
                  onClick={() =>
                    document.fullscreenElement
                      ? document.exitFullscreen()
                      : document.querySelector("article")!.requestFullscreen()
                  }
                >
                  <Maximize />
                </button>
              </div>
            </div>
            {m9 && (
              <svg
                className="sectorMap"
                aria-label={
                  m12
                    ? "T1 to T7 sector position"
                    : m10
                      ? "T1 to T5 sector position"
                      : "T3 to T5 sector position"
                }
                viewBox={
                  m12
                    ? roadBox
                    : m10
                      ? "350 -90 1550 1100"
                      : "1080 -70 800 1030"
                }
              >
                <polyline
                  points={route}
                  stroke="#d6e1ea"
                  strokeWidth="29"
                  fill="none"
                  strokeLinecap="round"
                />
                <circle
                  cx={(m11 ? y : x)[2]}
                  cy={-(m11 ? y : x)[3]}
                  r="44"
                  stroke="#151821"
                  strokeWidth="14"
                  fill="#c2fa48"
                />
              </svg>
            )}
            <div className="hud">
              {failed
                ? "DQN"
                : m12 && y[1] >= 2400
                  ? y[1] < 2510
                    ? "Lesmo approach"
                    : y[1] < 2700
                      ? "T6 · Lesmo 1"
                      : y[1] < 2820
                        ? "Between Lesmos"
                        : y[1] < 2970
                          ? "T7 · Lesmo 2"
                          : "Lesmo exit"
                  : m9 && (m10 ? y : x)[1] >= 1200
                    ? (m10 ? y : x)[1] < 1800
                      ? "Curva Grande"
                      : (m10 ? y : x)[1] < 2110
                        ? "Roggia approach"
                        : (m10 ? y : x)[1] < 2170
                          ? "T4 · Left"
                          : (m10 ? y : x)[1] < 2220
                            ? "T5 · Right"
                            : "Exit"
                    : (m10 ? y : x)[1] < 900
                      ? "Approach"
                      : (m10 ? y : x)[1] < 952
                        ? "Turn 01"
                        : (m10 ? y : x)[1] < 995
                          ? "Turn 02"
                          : "Exit"}
              　 /　{(m10 ? y : x)[1].toFixed(1)} m
            </div>
            {m8 && (
              <div className="hud sensor">
                {policyName} · {pct(gripAt(b, y[0])[1])} ±{" "}
                {(gripAt(b, y[0])[3] * 100).toFixed(1)} pp ·{" "}
                {gripAt(b, y[0])[4]
                  ? gripAt(b, y[0])[5]
                    ? "Update"
                    : "Coast"
                  : "Dropout"}
              </div>
            )}
            {Math.min(x[8], y[8]) < 0.25 && (
              <div className="alert">
                <TriangleAlert />{" "}
                {(failed || a.failure || b.failure) && t >= max
                  ? "Boundary violation"
                  : "Low clearance"}
              </div>
            )}
          </div>
          <div className="controls">
            <input
              aria-label="Replay position"
              type="range"
              min={distance ? origin : 0}
              max={distance ? (b.failure ? b : a).frames.at(-1)![1] : max}
              value={distance ? x[1] : t}
              step="any"
              onChange={(e) =>
                jump(
                  distance
                    ? sample(a.frames, +e.target.value, 1)[0]
                    : +e.target.value,
                )
              }
            />
            <div className="flex wrap">
              <div className="tools">
                <button
                  className="play"
                  aria-label={play ? "Pause" : "Play"}
                  onClick={run}
                >
                  {play ? <Pause /> : <Play />}
                </button>
                <button aria-label="Restart" onClick={() => jump(0)}>
                  <RotateCcw />
                </button>
                <code>
                  {distance
                    ? x[1].toFixed(1) + " m"
                    : t.toFixed(3) + " / " + max.toFixed(3) + " s"}
                </code>
              </div>
              <Toggle items={["0.5×", "1×", "2×"]} value={rate} set={change} />
              <Toggle
                items={["Time", "Distance"]}
                value={mode}
                set={(s) => {
                  sync(s);
                  start(false);
                  seek(Math.min(t, limit(a, b, s === "Distance")));
                }}
              />
            </div>
            <div className="jumps">
              {m9 && (
                <button
                  onClick={() =>
                    jump(
                      sample(
                        m10 && !distance ? b.frames : a.frames,
                        1424,
                        1,
                      )[0],
                    )
                  }
                >
                  T3 · Bend
                </button>
              )}
              {brake && (
                <button
                  onClick={() =>
                    jump(
                      m11 && distance
                        ? sample(a.frames, brake[1], 1)[0]
                        : brake[0],
                    )
                  }
                >
                  Brake · {Math.round(brake[1])} m
                </button>
              )}
              {!failed &&
                (m12
                  ? [1, 2, 4, 5, 6, 7, 8, 9]
                  : m10
                    ? [1, 2, 3, 4, 5, 6]
                    : m9
                      ? [1, 2, 3]
                      : [1, 2]
                )
                  .filter((i) => i < b.gates.length && i < a.gates.length)
                  .map((i) => (
                    <button
                      key={i}
                      onClick={() =>
                        jump(m10 && !distance ? b.gates[i] : a.gates[i])
                      }
                    >
                      {m10
                        ? [
                            "",
                            "T1",
                            "T2",
                            "1200 m",
                            "T3 exit",
                            "T4",
                            "T5",
                            "2400 m",
                            "Lesmo 1",
                            "Lesmo 2",
                          ][i]
                        : m9 && i === 1
                          ? "T3 exit"
                          : "T" + (m9 ? i + 2 : i)}{" "}
                      · {ms(b.gates[i] - a.gates[i])}
                    </button>
                  ))}
              {!failed && !a.failure && !b.failure && (
                <button
                  onClick={() =>
                    jump(distance ? sample(a.frames, tight[1], 1)[0] : tight[0])
                  }
                >
                  {policyName} min · {tight[8].toFixed(2)} m
                </button>
              )}
              <button onClick={() => jump(max)}>
                <Flag />
                {failed || a.failure || b.failure ? "Failure" : "Finish"}
              </button>
            </div>
          </div>
        </article>
        <aside>
          {failed ? (
            <>
              <h2>Steering transfer</h2>
              <Metrics r={x} title="Frozen DQN" second />
              <p>
                The synthetic agent steers outside the buffered road at 524.74
                m, before Turn 1. The next 10 ms sweep fails. No finish time.
              </p>
            </>
          ) : (
            <>
              <div className="result">
                {a.failure || b.failure ? (
                  <>
                    <small>NO FINISH · {a.failure ? primary : candidate}</small>
                    <p className="warn">{a.failure || b.failure}</p>
                    <code>
                      {a.failure ? candidate : primary} ·{" "}
                      {end(a.failure ? b : a).toFixed(3)} s
                    </code>
                  </>
                ) : (
                  <>
                    <small>
                      {m11 && primary === "M10" ? "MODEL GAP" : "FINISH GAP"}　
                      /　 {policyName} − {primary.toUpperCase()}
                    </small>
                    <div className="flex">
                      <strong>{ms(delta)}</strong>
                      <span>
                        {m11 && primary === "M10"
                          ? "Physics changed"
                          : delta > 0
                            ? primary + " wins"
                            : delta < 0
                              ? policyName + " wins"
                              : "Tie"}
                      </span>
                    </div>
                    <code>
                      {end(a).toFixed(3)} s　 /　{end(b).toFixed(3)} s
                    </code>
                  </>
                )}
              </div>
              <Metrics r={x} title={primary} />
              <Metrics r={y} title={candidate} second />
            </>
          )}
        </aside>
      </div>
      {m12 && (
        <Tyres
          a={a}
          b={b}
          x={x}
          y={y}
          go={(s) => jump(sample(distance ? a.frames : b.frames, s, 1)[0])}
        />
      )}
      {m8 && (
        <Grip
          a={a}
          b={b}
          x={x}
          y={y}
          go={(s) =>
            jump(
              distance ? sample(a.frames, s, 1)[0] : sample(b.frames, s, 1)[0],
            )
          }
        />
      )}
      <section className="chart">
        <div className="flex wrap">
          <h2>
            <Activity /> Speed <small>KM/H</small>
          </h2>
          <div className="tools">
            <span>
              {band && (
                <>
                  {m10 &&
                    generation +
                      " Δ " +
                      (sample(b.frames, band[0], 1)[5] * 3.6 - band[2]).toFixed(
                        1,
                      ) +
                      " km/h · "}
                  2025 Race · {band[0]} m · {band[2].toFixed(1)} km/h (IQR{" "}
                  {band[1].toFixed(1)}–{band[3].toFixed(1)})
                </>
              )}
            </span>
            <Toggle
              items={["VER", "NOR", "PIA", "Off"]}
              value={driver}
              set={overlay}
            />
          </div>
        </div>
        <div className="plot">
          <div className="axis">
            {[300, 200, 100, 0].map((v) => (
              <span key={v} style={{ top: Y(v) / 1.4 + "%" }}>
                {v}
              </span>
            ))}
          </div>
          <svg
            viewBox="0 0 1000 140"
            preserveAspectRatio="none"
            onClick={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              jump(
                sample(
                  m10 && !distance ? b.frames : a.frames,
                  origin + (span * (e.clientX - rect.left)) / rect.width,
                  1,
                )[0],
              );
            }}
          >
            {plot}
            {(failed ? [x] : [x, y]).map((r, i) => (
              <g key={i} fill={i || failed ? "#ff725c" : "#c2fa48"}>
                <path
                  d={"M" + X(r[1]) + " 0v135"}
                  stroke="currentColor"
                  strokeDasharray={i ? "3 3" : ""}
                />
                <circle cx={X(r[1])} cy={Y(r[5] * 3.6)} r="4" />
              </g>
            ))}
          </svg>
          <div className="flex">
            {ticks.map((s) => (
              <span key={s}>{s} m</span>
            ))}
          </div>
        </div>
        <p>
          {driver !== "Off" && (
            <span>
              {m9 &&
                "Lap distance is speed-integrated and may shift the braking zone. "}
              Blue shows OpenF1 speed and braking (bottom strip) across{" "}
              {m11 ? (driver === "PIA" ? 11 : 4) : 11}
              {m11 ? "held-out" : "matched"} laps.{" "}
            </span>
          )}
          {m12 &&
            "Coral M12 and lime M11 share M11 physics, the same starting tyres and the same noisy sensors. Temperature and wear are simulated. "}
          {!m12 &&
            m11 &&
            "Coral follows M11. Lime shows the reference. M10 uses earlier physics. Brake only disables lateral grip updates. Aware and PPO live use exact grip. Slip and aerodynamic forces are simulated. "}
          {!m11 &&
            m10 &&
            "Follow the coral M10 car. The lime reference ghost hides during overlap. M8 uses the original noisy filter continuously. Aware uses exact grip without PPO. PPO live uses exact grip with M7. M10 filters synthetic sensors. "}
          {!m10 &&
            m9 &&
            "Nominal uses fixed grip. Aware uses live grip without PPO. PPO live adds the frozen M7 policy. M8 estimates grip. "}
          {m8 &&
            !m9 &&
            "M7 Entry holds initial grip. Live gets perfect updates. M8 uses synthetic sensors. "}
          {m7 && "M7 uses known simulated grip. M6 assumes nominal grip. "}
          Distance alignment is approximate. Vertical colored marks show
          simulated brake onset. All paths are simulated.
        </p>
      </section>
      <footer>
        {failed
          ? "M3 · Nominal grip · DQN steering only"
          : (m6 ? m6.run + " · " + pair.source : data.run) +
            " · PPO seed " +
            (pair.seed ?? 84) +
            " · No speed reference · Entry " +
            (a.frames[0][5] * 3.6).toFixed(1) +
            " km/h · Offset " +
            pair.lateral_m.toFixed(2) +
            " m"}
        　 /　 Road © TUMFTM · OpenStreetMap contributors
      </footer>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
