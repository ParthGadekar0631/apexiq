import React, { useState, useRef, useEffect, useMemo } from "react";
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
import { sample, poses, type Attempt, type Data } from "./sync";
import { createScene } from "./scene";
const data: Data = JSON.parse(document.getElementById("data")!.textContent!);
const end = (a: Attempt) => a.frames.at(-1)![0];
const ms = (t: number) => (t > 0 ? "+" : "") + Math.round(t * 1000) + " ms";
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
  }, [a, b, failed]);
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
    </div>
  );
}
const X = (s: number) => ((s - 450) * 1000) / 750,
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
                x={X(r[0]) - 6.67}
                y="130"
                width="13.4"
                height="4"
                fill="#87caff"
              />
            ))}
        </>
      )}
      {[a, ...(failed ? [] : [b])].map((d, i) => {
        const brake = d.frames.find((r) => r[7] < -0.05);
        return (
          <g
            key={i}
            stroke={i || failed ? "#ff725c" : "#c2fa48"}
            strokeWidth="2.5"
            fill="none"
            strokeDasharray={i ? "6 4" : ""}
          >
            <polyline points={curve(d)} />
            {brake && <path d={"M" + X(brake[1]) + " 0v125"} strokeWidth="1" />}
          </g>
        );
      })}
    </>
  );
}
function App() {
  const [index, select] = useState(0),
    [stage, checkpoint] = useState("250k"),
    [mode, sync] = useState("Time"),
    [camera, view] = useState("Overhead"),
    [visible, toggle] = useState(true),
    [rate, change] = useState("1×"),
    [play, start] = useState(false),
    [t, seek] = useState(data.runs[0].base.gates[1]),
    [driver, overlay] = useState("VER");
  const failed = index === -1,
    pair = data.runs[Math.max(0, index)],
    a = failed ? data.failure! : pair.base,
    b = failed ? a : stage === "250k" ? pair.late : pair.early;
  const distance = mode === "Distance",
    max = distance ? end(a) : Math.max(end(a), end(b));
  const [x, y] = poses(a, b, t, distance);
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
  const band = data.derived[driver]?.speed[Math.round((x[1] - 450) / 10)];
  const delta = end(b) - end(a);
  const brake = a.frames.find((r) => r[7] < -0.05);
  return (
    <main>
      <header className="flex">
        <div className="brand">
          <em>///</em> ApexIQ <span>RACING LAB</span>
        </div>
        <small>MONZA-INSPIRED SIMULATION　 /　 M5</small>
      </header>
      <section className="flex heading">
        <div>
          <small className="accent">ITALY　 /　 TURNS 01 — 02</small>
          <h1>Variante del Rettifilo</h1>
        </div>
        <div className="tools">
          <select
            aria-label="Scenario"
            value={index}
            onChange={(e) => {
              const i = +e.target.value;
              select(i);
              jump(i < 0 ? 0 : data.runs[i].base.gates[1]);
            }}
          >
            {data.runs.map((r, i) => (
              <option key={i} value={i}>
                Case {r.case} · {(r.grip_scale * 100).toFixed(2)}% grip
              </option>
            ))}
            {data.failure && <option value="-1">M3 · DQN failure</option>}
          </select>
          {!failed && (
            <Toggle
              items={["25k", "250k"]}
              value={stage}
              set={(s) => {
                checkpoint(s);
                jump(Math.min(t, end(a)));
              }}
            />
          )}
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
                items={["Overhead", "Chase", "Trackside"]}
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
            <div className="hud">
              {failed
                ? "DQN"
                : x[1] < 900
                  ? "Approach"
                  : x[1] < 952
                    ? "Turn 01"
                    : x[1] < 995
                      ? "Turn 02"
                      : "Exit"}
              　 /　{x[1].toFixed(1)} m
            </div>
            {Math.min(x[8], y[8]) < 0.25 && (
              <div className="alert">
                <TriangleAlert />{" "}
                {failed && t >= max ? "Boundary violation" : "Low clearance"}
              </div>
            )}
          </div>
          <div className="controls">
            <input
              aria-label="Replay position"
              type="range"
              min={distance ? 450 : 0}
              max={distance ? a.frames.at(-1)![1] : max}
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
                  jump(Math.min(t, end(a)));
                }}
              />
            </div>
            <div className="jumps">
              {brake && (
                <button onClick={() => jump(brake[0])}>
                  Brake · {Math.round(brake[1])} m
                </button>
              )}
              {!failed &&
                [1, 2].map((i) => (
                  <button key={i} onClick={() => jump(a.gates[i])}>
                    T{i} · {ms(b.gates[i] - a.gates[i])}
                  </button>
                ))}
              {!failed && (
                <button
                  onClick={() =>
                    jump(distance ? sample(a.frames, tight[1], 1)[0] : tight[0])
                  }
                >
                  PPO min · {tight[8].toFixed(2)} m
                </button>
              )}
              <button onClick={() => jump(max)}>
                <Flag />
                {failed ? "Failure" : "Finish"}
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
                <small>FINISH GAP　 /　 PPO − OPTIMIZED</small>
                <div className="flex">
                  <strong>{ms(delta)}</strong>
                  <span>
                    {delta > 0
                      ? "Optimized wins"
                      : delta < 0
                        ? "PPO wins"
                        : "Tie"}
                  </span>
                </div>
                <code>
                  {end(a).toFixed(3)} s　 /　{end(b).toFixed(3)} s
                </code>
              </div>
              <Metrics r={x} title="Optimized" />
              <Metrics r={y} title={"PPO · " + stage} second />
            </>
          )}
        </aside>
      </div>
      <section className="chart">
        <div className="flex wrap">
          <h2>
            <Activity /> Speed <small>KM/H</small>
          </h2>
          <div className="tools">
            <span>
              {band && (
                <>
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
                  a.frames,
                  450 + (750 * (e.clientX - rect.left)) / rect.width,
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
            {[450, 600, 750, 900, 1050, 1200].map((s) => (
              <span key={s}>{s} m</span>
            ))}
          </div>
        </div>
        <p>
          {driver !== "Off" && (
            <span>
              Blue shows OpenF1 speed and braking (bottom strip) across 11
              matched laps.{" "}
            </span>
          )}
          Distance alignment is approximate. Vertical colored marks show
          simulated brake onset. All paths are simulated.
        </p>
      </section>
      <footer>
        {failed
          ? "M3 · Nominal grip · DQN steering only"
          : data.run +
            " · PPO seed 84 · No speed reference · Entry " +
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
