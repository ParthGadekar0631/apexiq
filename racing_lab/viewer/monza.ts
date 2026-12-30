import * as T from "three";
import { sample } from "./sync";

export const detailed = !!document
  .getElementById("formula")
  ?.hasAttribute("data-detail");

function decal(label: string) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const number = /^\d/.test(label);
  canvas.width = number ? 256 : 1024;
  canvas.height = 256;
  ctx.fillStyle = number ? "#fbfbec" : "#111d2f";
  ctx.fillRect(0, 0, canvas.width, 256);
  ctx.fillStyle = number ? "#172134" : "#f5f5f4";
  ctx.font = number ? "900 118px Arial" : "italic 900 130px Arial";
  ctx.textAlign = "center";
  ctx.fillText(label, canvas.width * 0.5, 168, canvas.width * 0.9);
  ["#0e9969", "#f2f4f2", "#ec4234"].forEach((c, i) => {
    ctx.fillStyle = c;
    ctx.fillRect((i * canvas.width) / 3, 226, canvas.width / 3 + 1, 30);
  });
  const tex = new T.CanvasTexture(canvas);
  tex.colorSpace = T.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

export function circuit(scene: T.Scene, road: number[][], lane?: number[][]) {
  let seed = 1107;
  function rand() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const dummy = new T.Object3D();
  const solid = new T.InstancedMesh(
    new T.BoxGeometry(),
    new T.MeshStandardMaterial({ roughness: 0.78 }),
    road.at(-1)![0] > 6000 ? 30000 : 12000,
  );
  const crowd = new T.InstancedMesh(
    new T.IcosahedronGeometry(0.5, 0),
    new T.MeshLambertMaterial(),
    17000,
  );
  const crowns = new T.InstancedMesh(
    new T.IcosahedronGeometry(1, 1),
    new T.MeshLambertMaterial(),
    road.at(-1)![0] > 6000 ? 36000 : 13500,
  );
  for (const m of [solid, crowd, crowns]) {
    m.count = 0;
    m.receiveShadow = true;
    m.castShadow = m !== crowd;
    scene.add(m);
  }
  function add(
    mesh: T.InstancedMesh,
    x: number,
    y: number,
    z: number,
    l: number,
    w: number,
    h: number,
    angle: number,
    color: number,
  ) {
    const id = mesh.count++;
    if (id >= mesh.instanceMatrix.count)
      throw Error("Exceeded instance budget");
    dummy.position.set(x, y, z);
    dummy.scale.set(l, w, h);
    dummy.rotation.set(0, 0, angle);
    dummy.updateMatrix();
    mesh.setMatrixAt(id, dummy.matrix);
    mesh.setColorAt(id, new T.Color(color));
  }
  function station(s: number, side: number) {
    const [, ax, ay, bx, by] = sample(road, s);
    const angle = Math.atan2(bx - ax, ay - by);
    const cos = Math.cos(angle),
      sin = Math.sin(angle);
    const x = side > 0 ? ax : bx,
      y = side > 0 ? ay : by;
    const xy = (u: number, v: number) =>
      [x + cos * u - side * sin * v, y + sin * u + side * cos * v] as const;
    function beam(
      u: number,
      v: number,
      z: number,
      l: number,
      w: number,
      h: number,
      c: number,
    ) {
      add(solid, ...xy(u, v), z, l, w, h, angle, c);
    }
    function sign(
      label: string,
      offset: number,
      z: number,
      w: number,
      h: number,
      across: boolean,
    ) {
      const panel = new T.Mesh(
        new T.PlaneGeometry(w, h),
        new T.MeshStandardMaterial({ map: decal(label), side: T.DoubleSide }),
      );
      panel.position.set(...xy(0, offset), z);
      panel.rotation.set(
        Math.PI / 2,
        0,
        angle + (across ? -Math.PI / 2 : side < 0 ? Math.PI : 0),
        "ZXY",
      );
      scene.add(panel);
    }
    return { xy, angle, beam, sign, width: Math.hypot(ax - bx, ay - by) };
  }
  if (lane) {
    // Build garage bays and the timing lines in the exported lane coordinates.
    for (const [s, , , x, y, rx, ry] of lane) {
      const angle = Math.atan2(rx, -ry);
      function block(
        u: number,
        v: number,
        z: number,
        l: number,
        w: number,
        h: number,
        c: number,
      ) {
        add(
          solid,
          x + rx * v - ry * u,
          y + ry * v + rx * u,
          z,
          l,
          w,
          h,
          angle,
          c,
        );
      }
      if (s === 5650 || s === 6070) {
        block(0, 0, 0.023, 0.38, 5, 0.015, 0xffffff);
        block(0, 3.6, 1.4, 0.12, 0.12, 2.8, 0x1d222a);
        const sign = new T.Mesh(
          new T.PlaneGeometry(1.65, 1),
          new T.MeshStandardMaterial({
            map: decal(s === 5650 ? "80" : "EXIT"),
            side: T.DoubleSide,
          }),
        );
        sign.position.set(x + rx * 3.6, y + ry * 3.6, 2.6);
        sign.rotation.set(Math.PI / 2, 0, angle - Math.PI / 2, "ZXY");
        scene.add(sign);
      }
      if (s >= 5670 && s <= 6042 && (s - 5850) % 12 === 0) {
        const accent = s === 5850 ? 0xff4d35 : 0x224968;
        block(0, 15, 4.6, 12, 12, 9.2, 0xc3c6c9);
        block(0, 8.94, 2, 11.4, 0.1, 4, 0x20232b);
        block(0, 8.94, 6.9, 11.9, 0.14, 3.15, 0x344c60);
        block(0, 8.5, 4.6, 12, 2, 1, accent);
        block(0, 14, 9.4, 12, 14, 0.4, 0xe3e8ec);
        for (const u of [-4, -2, 0, 2, 4])
          block(u, 8.82, 7, 0.085, 0.12, 3.3, 0xabaeb0);
        if (s === 5850) {
          block(4.4, 5, 0.026, 0.18, 3, 0.012, 0xffcb28);
          block(2, 8.4, 2.2, 0.18, 0.18, 4.4, 0xa7aaad);
          block(2, 6.6, 4, 0.22, 3.6, 0.22, 0xff633c);
          block(2, 5, 3.71, 0.4, 0.7, 0.4, 0x212535);
        }
      }
    }
  }
  // Mesh fences with repeated fine wire and opaque posts.
  const wire = document.createElement("canvas");
  wire.width = wire.height = 64;
  const ctx = wire.getContext("2d")!;
  ctx.strokeStyle = "#a3a6a8";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(64, 64);
  ctx.moveTo(64, 0);
  ctx.lineTo(0, 64);
  ctx.stroke();
  const map = new T.CanvasTexture(wire);
  map.wrapS = map.wrapT = T.RepeatWrapping;
  const fence = new T.MeshBasicMaterial({
    map,
    transparent: true,
    opacity: 0.49,
    side: T.DoubleSide,
    depthWrite: false,
  });
  const fans = [0xf14132, 0xd72723, 0xefe6d0, 0x30394d, 0x186ea3, 0xf28a3c];
  for (const side of [-1, 1]) {
    const pos: number[] = [],
      uv: number[] = [];
    for (let s = Math.max(432, road[0][0]); s <= road.at(-1)![0] - 4; s += 4) {
      if (lane && side < 0 && s > 5410) continue;
      const { beam, xy, angle } = station(s, side);
      beam(0, 6.53, 2.1, 0.094, 0.094, 2.8, 0x515a61);
      const a = xy(0, 6.53),
        b = station(s + 4, side).xy(0, 6.53);
      for (const [p, h] of [
        [a, 1],
        [b, 1],
        [a, 3.5],
        [a, 3.5],
        [b, 1],
        [b, 3.5],
      ] as const) {
        pos.push(...p, h);
        uv.push(p === a ? 0 : 20, h * 5);
      }
      if (s % 24 === 0) {
        beam(0, 6.48, 3.45, 0.16, 0.16, 0.32, 0xf4f4eb);
      }
      for (let j = 0; j < 2; j++) {
        const offset = 11 + rand() * 45;
        if (
          side === 1 &&
          offset < 30 &&
          [870, 1015, 2100, 2240].some((center) => Math.abs(s - center) < 44)
        )
          continue;
        const [x, y] = xy(rand() * 4, offset);
        if (
          road.some(
            (r, i) =>
              i % 12 === 0 &&
              (x - (r[1] + r[3]) / 2) ** 2 + (y - (r[2] + r[4]) / 2) ** 2 <
                18 ** 2,
          )
        )
          continue;
        const size = 2.5 + rand() * 3;
        add(solid, x, y, size, 0.42, 0.42, size * 2, angle, 0x574638);
        for (let k = 0; k < 3; k++)
          add(
            crowns,
            x + rand() * 3 - 1.5,
            y + rand() * 3 - 1.5,
            size * (1.6 + k * 0.36),
            size,
            size * 0.92,
            size * (0.98 + rand() * 0.38),
            rand() * 6,
            [0x345535, 0x526e34, 0x2c5038, 0x4e6533][Math.floor(rand() * 4)],
          );
      }
    }
    const g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
    g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
    scene.add(new T.Mesh(g, fence));
  }
  for (const apex of road.at(-1)![0] > 6000
    ? [930, 2147.5, 2602, 2872, 3951.5, 5136]
    : road.at(-1)![0] > 3000
      ? [930, 2147.5, 2602, 2872]
      : [930, 2147.5]) {
    for (const d of [200, 150, 100, 50]) {
      const { beam, sign } = station(apex - d, apex === 2147.5 ? -1 : 1);
      beam(0, 4.9, 1.23, 0.1, 0.1, 2.5, 0x555759);
      sign(String(d), 4.9, 2.53, 1.5, 1.38, true);
    }
    if (apex > 2400) continue;
    const { beam, width } = station(apex - 232, 1);
    for (const v of [5, -width - 5]) beam(0, v, 3.5, 0.48, 0.48, 7, 0x303944);
    beam(0, -width / 2, 6.68, 0.42, width + 10, 1.87, 0x111d2f);
    station(apex - 232.28, 1).sign(
      "APEXIQ   /   MONZA",
      -width / 2,
      6.68,
      12,
      1.86,
      true,
    );
  }
  // Grandstands face the road. Local coordinates are graphics only.
  for (const s of [870, 1015, 2100, 2240]) {
    const { beam, angle, xy } = station(s, 1);
    for (let i = 0; i < 10; i++) {
      beam(0, 12 + i, 1.18 + i * 0.54, 46, 1.03, 0.54, 0x989e9e);
      for (let j = 0; j < 84; j++) {
        if (rand() < 0.17) continue;
        const [x, y] = xy(j * 0.54 - 22.5, 12 + i);
        const z = 1.81 + i * 0.54 + rand() * 0.16;
        add(
          crowd,
          x,
          y,
          z,
          0.52,
          0.46,
          0.94,
          angle,
          fans[Math.floor(rand() * fans.length)],
        );
        add(
          crowd,
          x,
          y,
          z + 0.51,
          0.29,
          0.28,
          0.32,
          angle,
          rand() < 0.55 ? 0xd09f79 : 0x332d2a,
        );
      }
    }
    beam(0, 12, 0.49, 46, 1, 1.12, 0x424954);
    for (let tier = 1; tier < 10; tier++) {
      const height = 0.95 + tier * 0.54;
      beam(
        0,
        12 + tier,
        height * 0.5 - 0.06,
        45.8,
        0.95,
        height + 0.12,
        0x434a57,
      );
    }
    for (let j = -20; j <= 20; j += 8) {
      beam(j, 21.3, 4.7, 0.22, 0.22, 9.6, 0x4e555c);
      beam(j, 16, 9.25, 0.2, 12, 0.32, 0x555a61);
    }
    beam(0, 16, 9.54, 47, 12, 0.21, 0xf0eee4);
    beam(0, 10, 9.36, 47, 0.2, 0.56, 0xac292b);
  }
  for (let s = 480; s < road.at(-1)![0] - 150; s += 80) {
    const side = s % 160 === 0 ? 1 : -1;
    if (lane && side < 0 && s > 5410) continue;
    station(s, side).sign(
      s % 240 ? "MONZA" : "APEXIQ",
      5.87,
      0.54,
      5.8,
      0.88,
      false,
    );
  }
}
