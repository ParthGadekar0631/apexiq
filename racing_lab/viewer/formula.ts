import { detailed } from "./monza";
import * as T from "three";

export function formula(
  scene: T.Scene,
  paint: number,
  ghost: boolean,
  start: number,
  compounds = false,
) {
  let stripe: T.MeshPhysicalMaterial | undefined;
  const group = new T.Group(),
    wheels: T.InstancedMesh[] = [];
  scene.add(group);
  const colors: Record<string, number> = {
    paint,
    trim: 0x11192a,
    gold: 0xffbf34,
    tyre: 0x191a1e,
    carbon: 0x181d26,
    metal: 0x9da8b7,
    lamp: 0xff3322,
    white: 0xffffff,
    visor: 0x155192,
  };
  const model: Record<string, number[]> = JSON.parse(
    document.getElementById("formula")!.textContent!,
  );
  for (const [key, values] of Object.entries(model)) {
    const [kind, id] = key.split("_");
    const g = new T.BufferGeometry();
    const buf = new T.InterleavedBuffer(new Float32Array(values), 6);
    g.setAttribute("position", new T.InterleavedBufferAttribute(buf, 3, 0));
    g.setAttribute("normal", new T.InterleavedBufferAttribute(buf, 3, 3));
    const mat = new T.MeshPhysicalMaterial({
      color: colors[id],
      metalness: id === "metal" ? 0.84 : id === "paint" ? 0.36 : 0.08,
      roughness: id === "tyre" ? 0.78 : id === "carbon" ? 0.44 : 0.24,
      clearcoat: id === "paint" ? 1 : 0,
      emissive: id === "lamp" ? 0xff1700 : 0,
      transparent: ghost,
      opacity: ghost ? 0.32 : 1,
      depthWrite: !ghost,
    });
    const mesh =
      kind === "wheel" ? new T.InstancedMesh(g, mat, 4) : new T.Mesh(g, mat);
    if (mesh instanceof T.InstancedMesh) {
      if (compounds && id === "gold") stripe = mat;
      wheels.push(mesh);
      mesh.frustumCulled = false;
    }
    mesh.castShadow = !ghost;
    mesh.receiveShadow = true;
    group.add(mesh);
  }
  if (detailed && !ghost) {
    const badge = document.createElement("canvas");
    badge.width = 512;
    badge.height = 96;
    const ctx = badge.getContext("2d")!;
    ctx.fillStyle = "#121825";
    ctx.fillRect(0, 0, 512, 96);
    ctx.fillStyle = "#f3f5ff";
    ctx.font = "italic 900 76px Arial";
    ctx.textAlign = "center";
    ctx.fillText("APEXIQ", 256, 76);
    const map = new T.CanvasTexture(badge);
    map.colorSpace = T.SRGBColorSpace;
    const panel = new T.Mesh(
      new T.PlaneGeometry(1.18, 0.21),
      new T.MeshStandardMaterial({ map }),
    );
    panel.rotation.set(Math.PI / 2, 0, -Math.PI / 2, "ZXY");
    panel.position.set(-0.918, 0, 1.003);
    group.add(panel);
    const shade = document.createElement("canvas");
    shade.width = shade.height = 128;
    const brush = shade.getContext("2d")!,
      gradient = brush.createRadialGradient(64, 64, 15, 64, 64, 64);
    gradient.addColorStop(0, "#050505d0");
    gradient.addColorStop(1, "#05050500");
    brush.fillStyle = gradient;
    brush.fillRect(0, 0, 128, 128);
    const contact = new T.Mesh(
      new T.PlaneGeometry(6.1, 2.8),
      new T.MeshBasicMaterial({
        map: new T.CanvasTexture(shade),
        transparent: true,
        depthWrite: false,
      }),
    );
    contact.position.set(1.78, 0, -0.006);
    group.add(contact);
  }
  const hub = new T.Object3D();
  return (row: number[], show: boolean) => {
    group.visible = show;
    stripe?.color.setHex([0xff2836, 0xffd32d, 0xffffff][row[11]]);
    group.position.set(row[2], row[3], detailed ? 0.012 : 0.028);
    group.rotation.z = row[4];
    for (let i = 0; i < 4; i++) {
      hub.position.set(i < 2 ? 0 : 3.6, i % 2 ? 0.79 : -0.79, 0.36);
      hub.rotation.set(0, (row[1] - start) / 0.36, i < 2 ? 0 : row[6], "ZYX");
      hub.updateMatrix();
      for (const w of wheels) w.setMatrixAt(i, hub.matrix);
    }
    for (const w of wheels) w.instanceMatrix.needsUpdate = true;
  };
}

export function asphalt(g: T.BufferGeometry) {
  const pos = g.getAttribute("position"),
    uv = [];
  for (let i = 0; i < pos.count; i++)
    uv.push(pos.getX(i) * 0.24, pos.getY(i) * 0.24);
  g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  g.computeVertexNormals();
  const data = new Uint8Array(128 * 128 * 4);
  for (let i = 0; i < data.length; i += 4) {
    const noise = (n: number) => ((Math.sin(n * 42.1) * 53431) % 1) * 48 + 128;
    data.set([noise(i + 1), noise(i + 2), 248, 255], i);
  }
  const normalMap = new T.DataTexture(data, 128, 128);
  normalMap.wrapS = normalMap.wrapT = T.RepeatWrapping;
  normalMap.magFilter = T.LinearFilter;
  normalMap.minFilter = T.LinearMipmapLinearFilter;
  normalMap.generateMipmaps = true;
  normalMap.needsUpdate = true;
  return new T.MeshStandardMaterial({
    normalMap,
    normalScale: new T.Vector2(0.45, 0.45),
    roughness: 0.59,
    vertexColors: true,
    side: T.DoubleSide,
  });
}
