import * as T from "three";
import { type Attempt, sample } from "./sync";
import { formula, asphalt } from "./formula";
import { lighting } from "./lighting";
import { detailed, circuit } from "./monza";
const modern = !!document.getElementById("formula");
const V = T.Vector3;
function car(
  scene: T.Scene,
  tint: number,
  ghost: boolean,
  start: number,
  compounds = false,
) {
  if (modern) return formula(scene, tint, ghost, start, compounds);
  const body = new T.Group();
  scene.add(body);
  function part(
    g: T.BufferGeometry,
    color: number,
    x: number,
    y: number,
    z: number,
    parent = body,
  ) {
    const m = new T.Mesh(
      g,
      new T.MeshStandardMaterial({
        color,
        roughness: 0.55,
        transparent: ghost,
        opacity: ghost ? 0.48 : 1,
        depthWrite: !ghost,
      }),
    );
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  }
  const black = 0x10141a;
  function box(
    x: number,
    y: number,
    z: number,
    l: number,
    w: number,
    h: number,
    color = black,
  ) {
    return part(new T.BoxGeometry(l, w, h), color, x, y, z);
  }
  box(1.45, 0, 0.16, 3.5, 1.54, 0.12);
  box(1.55, 0, 0.44, 2.86, 0.72, 0.55, tint);
  box(2, 0, 0.73, 1, 0.61, 0.16);
  box(0.69, 0, 0.83, 1.23, 0.43, 0.48, tint).rotation.y = -0.18;
  box(3.51, 0, 0.36, 1.83, 0.36, 0.31, tint).rotation.y = 0.14;
  box(4.23, 0, 0.16, 0.62, 1.97, 0.09);
  box(4.07, 0, 0.24, 0.28, 1.93, 0.065, tint);
  box(-0.52, 0, 0.53, 0.12, 0.22, 0.78);
  box(-0.6, 0, 0.93, 0.57, 1.24, 0.12, tint);
  part(new T.SphereGeometry(0.239, 16, 10), 0xf6f5ef, 1.88, 0, 0.87);
  part(new T.TorusGeometry(0.37, 0.045, 6, 24), black, 1.93, 0, 1.02);
  const wheels: T.Group[] = [];
  for (const side of [-1, 1]) {
    box(1.28, 0.55 * side, 0.43, 1.64, 0.44, 0.41, tint);
    box(1.33, 0.55 * side, 0.65, 1.36, 0.26, 0.035);
    box(-0.6, side * 0.61, 0.86, 0.64, 0.045, 0.42);
    box(4.23, side * 0.96, 0.22, 0.62, 0.045, 0.26, tint);
    for (const x of [0, 3.6]) {
      box(x, side * 0.44, 0.36, 0.15, 0.8, 0.08);
      const wheel = new T.Group();
      wheel.position.set(x, side * 0.81, 0.36);
      body.add(wheel);
      wheels.push(wheel);
      const hub = part(
        new T.CylinderGeometry(0.36, 0.36, 0.36, 24),
        black,
        0,
        0,
        0,
        wheel,
      );
      part(
        new T.CylinderGeometry(0.216, 0.216, 0.37, 16),
        0x4a515b,
        0,
        0,
        0,
        wheel,
      );
      part(new T.BoxGeometry(0.32, 0.38, 0.034), tint, 0, 0, 0, wheel);
      hub.castShadow = false;
    }
  }
  if (!ghost) {
    const shadow = new T.Mesh(
      new T.PlaneGeometry(5.22, 1.97),
      new T.MeshBasicMaterial({
        color: 0x050608,
        transparent: true,
        opacity: 0.49,
      }),
    );
    shadow.position.set(1.77, 0.06, 0.043);
    body.add(shadow);
  }
  return (row: number[], show: boolean) => {
    body.visible = show;
    body.position.set(row[2], row[3], 0.04);
    body.rotation.z = row[4];
    wheels.forEach((wheel, i) => {
      wheel.rotation.order = "ZYX";
      wheel.rotation.z = i % 2 ? row[6] : 0;
      wheel.rotation.y = (row[1] - start) / 0.36;
    });
  };
}
function landscape(scene: T.Scene, road: number[][], lane?: number[][]) {
  const surface = new T.Mesh(
    road.at(-1)![0] > 6000
      ? new T.PlaneGeometry(7000, 7000)
      : new T.PlaneGeometry(2500, 2500),
    new T.MeshLambertMaterial({ color: 0x547449 }),
  );
  const middle = road[Math.floor(road.length / 2)];
  surface.position.set(middle[1], middle[2], -0.15);
  scene.add(surface);
  // Batch the road, kerbs, paint and guardrails into a single mesh.
  const vertices: number[] = [],
    colors: number[] = [];
  function point(r: number[], side: number, offset: number, h: number) {
    const dx = r[1] - r[3],
      dy = r[2] - r[4],
      k = (side * offset) / Math.hypot(dx, dy),
      i = side === 1 ? 1 : 3;
    return [r[i] + k * dx, r[i + 1] + k * dy, h];
  }
  function quad(
    a: number[],
    b: number[],
    c: number[],
    d: number[],
    color: number,
  ) {
    const rgb = new T.Color(color).toArray();
    for (const p of [a, b, c, c, b, d]) {
      vertices.push(...p);
      colors.push(...rgb);
    }
  }
  for (let i = 1; i < road.length; i++) {
    const r = road[i - 1],
      s = road[i];
    quad(
      point(r, 1, 0, 0),
      point(s, 1, 0, 0),
      point(r, -1, 0, 0),
      point(s, -1, 0, 0),
      detailed ? 0x484746 : 0x404751,
    );
    for (const side of [-1, 1]) {
      function strip(a: number, b: number, h: number, color: number, end = h) {
        quad(
          point(r, side, a, h),
          point(s, side, a, h),
          point(r, side, b, end),
          point(s, side, b, end),
          color,
        );
      }
      if (lane && side === -1 && r[0] >= 5440 && r[0] < 6230) {
        if (r[0] >= 5620 && r[0] < 6100) {
          strip(-0.2, 0, 0.012, 0xf2eee1);
          strip(0, 5.8, 0, 0x555457);
          strip(5.8, 6.2, 0, 0x999999, 1.05);
          strip(6.2, 6.5, 1.05, 0xe3e4e0);
        } else strip(0, 12, 0, 0x484746);
        continue;
      }
      strip(-0.2, 0, 0.012, 0xf2eee1);
      const kerb =
        !detailed ||
        (r[0] >= 870 && r[0] <= 1040) ||
        (r[0] > 2090 && r[0] < 2260) ||
        (r[0] > 2510 && r[0] < 2660) ||
        (r[0] > 3880 && r[0] < 4210) ||
        (r[0] > 5050 && r[0] < 5410) ||
        (r[0] > 2810 && r[0] < 2940);
      strip(
        0,
        1.1,
        0.01,
        kerb ? (Math.floor(i / 4) % 2 ? 0xd43e34 : 0xe8e7e1) : 0x55753a,
      );
      strip(1.1, 2.25, 0.006, kerb ? 0x20836a : 0x567d36);
      strip(2.25, 6, 0, kerb ? 0xb9ab8b : 0x66833a);
      strip(6, 6.2, 0, 0x92999c, 1);
      strip(6.2, 6.5, 1, 0xcad3d7);
    }
  }
  if (lane) {
    for (let i = 1; i < lane.length; i++) {
      const a = lane[i - 1],
        b = lane[i];
      function lanePoint(r: number[], offset: number, h: number) {
        return [r[3] + r[5] * offset, r[4] + r[6] * offset, h];
      }
      function band(u: number, v: number, h: number, color: number) {
        quad(
          lanePoint(a, u, h),
          lanePoint(b, u, h),
          lanePoint(a, v, h),
          lanePoint(b, v, h),
          color,
        );
      }
      const central = a[0] >= 5610 && a[0] < 6110;
      band(-3, central ? 9 : 3, 0.006, 0x504f4e);
      if (central) band(2.6, 9, 0.008, 0x878785);
      if (a[0] > 5500 && a[0] < 6180) {
        band(-2.6, -2.42, 0.015, 0xeeeeea);
        band(2.4, 2.6, 0.015, 0xeaeef3);
      }
      if (a[0] >= 5848 && a[0] <= 5854) {
        band(3.55, 3.75, 0.015, 0xffc326);
        band(6.25, 6.45, 0.015, 0xffc326);
      }
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
  g.setAttribute("color", new T.Float32BufferAttribute(colors, 3));
  const pavement = new T.Mesh(
    g,
    modern
      ? asphalt(g)
      : new T.MeshBasicMaterial({ side: T.DoubleSide, vertexColors: true }),
  );
  pavement.receiveShadow = modern;
  scene.add(pavement);
  if (detailed) {
    circuit(scene, road, lane);
    return;
  }
  const trees = new T.InstancedMesh(
    new T.IcosahedronGeometry(1, modern ? 1 : 0),
    new T.MeshLambertMaterial(),
    modern ? 3000 : 1200,
  );
  const dummy = new T.Object3D();
  for (let i = 0; i < trees.count; i++) {
    const r = road[(i * 127) % road.length],
      side = i % 2 ? 1 : -1;
    const [x, y] = point(r, side, 14 + ((i * 71) % 49), 0);
    const size = 2.2 + ((i * 31) % 17) / 6;
    const overlaps = road.some(
      (q, j) =>
        j % 4 === 0 &&
        (x - (q[1] + q[3]) / 2) ** 2 + (y - (q[2] + q[4]) / 2) ** 2 <
          (size + 13) ** 2,
    );
    dummy.position.set(x, y, size * 0.74);
    dummy.scale.set(size, size, size * 1.46);
    if (overlaps) dummy.scale.setScalar(0);
    dummy.rotation.z = i;
    dummy.updateMatrix();
    trees.setMatrixAt(i, dummy.matrix);
    trees.setColorAt(
      i,
      new T.Color([0x164437, 0x2b5837, 0x416436, 0x325134][i % 4]),
    );
  }
  trees.castShadow = modern;
  scene.add(trees);
}
function line(
  scene: T.Scene,
  rows: number[][],
  color: number,
  dashed: boolean,
) {
  const path = new T.CatmullRomCurve3(
    rows
      .filter((_, i) => i % 2 === 0)
      .map((r) => new V(r[2], r[3], dashed ? 0.094 : 0.05)),
  );
  const g = new T.TubeGeometry(path, rows.length, 0.115, 5);
  if (dashed) {
    const index = g.getIndex()!.array;
    const filtered = [];
    for (let i = 0; i < rows.length; i++)
      if (i % 6 < 3) filtered.push(...index.slice(i * 30, i * 30 + 30));
    g.setIndex(filtered);
  }
  const mesh = new T.Mesh(g, new T.MeshBasicMaterial({ color }));
  scene.add(mesh);
  return mesh;
}
export function createScene(
  canvas: HTMLCanvasElement,
  road: number[][],
  base: Attempt,
  other: Attempt,
  failed: boolean,
  lane?: number[][],
) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true });
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(43, 1, 0.1, 550);
  scene.background = new T.Color(0xb9d6eb);
  scene.fog = new T.Fog(0xb9d6eb, 78, 290);
  scene.add(new T.HemisphereLight(0xffffff, 0xb3bac8, modern ? 0.32 : 1.75));
  const light = new T.DirectionalLight(0xfff2d9, 2.15);
  light.position.set(-30, 40, 60);
  scene.add(light);
  landscape(scene, road, lane);
  const fx = modern
    ? lighting(renderer, scene, camera, light, road[960])
    : null;
  const a = car(
      scene,
      failed ? 0xff6451 : 0xc2fa48,
      modern,
      base.frames[0][1],
      !!lane,
    ),
    b = car(scene, 0xff674f, !modern, other.frames[0][1], !!lane);
  let referenceLine = line(
    scene,
    base.frames,
    failed ? 0xff6451 : 0xc2fa48,
    modern,
  );
  let overlay = line(scene, other.frames, 0xff654d, !modern);
  function replaceRuns(first: Attempt, second: Attempt) {
    // All M11 runs share the same start station, circuit and car meshes.
    if (first !== base) {
      scene.remove(referenceLine);
      referenceLine.geometry.dispose();
      referenceLine.material.dispose();
      referenceLine = line(scene, first.frames, 0xc2fa48, true);
      base = first;
    }
    if (second !== other) {
      scene.remove(overlay);
      overlay.geometry.dispose();
      overlay.material.dispose();
      overlay = line(scene, second.frames, 0xff654d, false);
      other = second;
    }
  }
  function render(row: number[], ghost: number[], view: string, show: boolean) {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width !== w || canvas.height !== h || camera.aspect !== w / h) {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      if (modern) camera.fov = 43 + Math.max(0, 1.45 - camera.aspect) * 27;
      camera.updateProjectionMatrix();
    }
    a(
      row,
      !modern ||
        (show && Math.hypot(row[2] - ghost[2], row[3] - ghost[3]) > 0.45),
    );
    b(ghost, modern || show);
    overlay.visible = modern || show;
    referenceLine.visible = !modern || show;
    if (modern) row = ghost;
    const p = new V(row[2], row[3], 0),
      dir = new V(Math.cos(row[4]), Math.sin(row[4]), 0);
    camera.up.set(0, 0, 1);
    if (view === "Overhead") {
      camera.up.set(0, 1, 0);
      camera.position.copy(p).add(new V(0, 0, 69));
      camera.lookAt(p);
    } else if (view === "Front") {
      camera.position
        .copy(p)
        .addScaledVector(dir, 6.7)
        .addScaledVector(new V(-dir.y, dir.x, 0), lane && row[12] ? 3.5 : -4.4);
      camera.position.z = 1.52;
      camera.lookAt(p.addScaledVector(dir, 2.1).setZ(0.54));
    } else if (view === "Chase") {
      camera.position.copy(p).addScaledVector(dir, modern ? -6 : -9);
      camera.position.z = modern ? 2.25 : 4.65;
      camera.lookAt(p.addScaledVector(dir, 6));
    } else {
      const station = Math.round(row[1] / 30) * 30;
      if (lane && row[12]) {
        const [, , , x, y, rx, ry] = sample(lane, station);
        camera.position.set(x - 3.3 * rx, y - 3.3 * ry, 4.5);
      } else {
        const [, x, y, u, v] = sample(road, station);
        camera.position.set(
          x + (x - u) * (detailed ? 0.38 : 0.91),
          y + (y - v) * (detailed ? 0.38 : 0.91),
          detailed ? 4.3 : 8,
        );
      }
      camera.lookAt(p.addScaledVector(dir, 1.8));
    }
    if (fx) fx.draw(row[2], row[3], w, h, view !== "Overhead");
    else renderer.render(scene, camera);
  }
  return {
    render,
    replaceRuns,
    dispose() {
      scene.traverse((o) => {
        if (o instanceof T.Mesh) {
          o.geometry.dispose();
          o.material.map?.dispose();
          o.material.normalMap?.dispose();
          o.material.dispose();
          if (o instanceof T.InstancedMesh) o.dispose();
        }
      });
      fx?.dispose();
      // The next renderer reuses this canvas and initializes 3D textures.
      const gl = renderer.getContext();
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      renderer.dispose();
    },
  };
}
