import React, { useMemo } from "react";
import type { Attempt } from "./sync";
export function Tyres({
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
  const pos = (s: number) => ((s - 450) * 1000) / 2700;
  const graph = useMemo(
    () =>
      [a, b].map((run, i) => (
        <polyline
          key={i}
          points={run
            .grip!.map(
              (r, j) => pos(run.frames[j][1]) + "," + (130 - r[6]) * 1.5,
            )
            .join(" ")}
          stroke={i ? "#ff7865" : "#c2fa48"}
          strokeWidth={i ? 2 : 4}
          strokeDasharray={i ? "6 4" : ""}
          fill="none"
        />
      )),
    [a, b],
  );
  return (
    <section className="chart grip">
      <div className="flex wrap">
        <h2>
          Tyre temperature <small>SIMULATED · °C</small>
        </h2>
        <div className="tools">
          {[a, b].map((run, i) => {
            const g =
              run.grip![
                Math.min(run.grip!.length - 1, Math.floor((i ? y : x)[0] * 100))
              ];
            return (
              <code key={i} style={{ color: i ? "#ff7865" : "#c2fa48" }}>
                M{11 + i} · {g[6].toFixed(2)}°C · {(g[7] * 100).toFixed(2)}%
                worn · {((1 - g[8]) * 100).toFixed(2)}% grip loss
              </code>
            );
          })}
        </div>
      </div>
      <div className="plot">
        <div className="axis">
          {[120, 94, 70].map((v) => (
            <span key={v} style={{ top: (130 - v) * 1.5 + "%" }}>
              {v}
            </span>
          ))}
        </div>
        <svg
          viewBox="0 0 1000 100"
          preserveAspectRatio="none"
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            go(450 + (2700 * (e.clientX - rect.left)) / rect.width);
          }}
        >
          <path d="M0 54H1000" stroke="#74879b" strokeDasharray="4 4" />
          {[2602, 2872].map((s) => (
            <path key={s} d={"M" + pos(s) + " 0v100"} stroke="#547086" />
          ))}
          {graph}
          <path d={"M" + pos(y[1]) + " 0v100"} stroke="white" />
        </svg>
        <div className="flex">
          {[450, 990, 1530, 2070, 2610, 3150].map((v) => (
            <span key={v}>{v} m</span>
          ))}
        </div>
      </div>
      <p>
        The dashed guide marks the assumed 94°C peak-grip temperature. Grip loss
        combines temperature and wear. Select a point to seek.
      </p>
    </section>
  );
}
