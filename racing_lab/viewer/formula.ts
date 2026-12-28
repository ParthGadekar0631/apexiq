import * as T from "three";

export function formula(
  scene: T.Scene,
  paint: number,
  ghost: boolean,
  start: number,
) {
  const group = new T.Group(),
    wheels: T.InstancedMesh[] = [];
  scene.add(group);
  const colors: Record<string, number> = {
    paint,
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
      wheels.push(mesh);
      mesh.frustumCulled = false;
    }
    mesh.castShadow = !ghost;
    mesh.receiveShadow = true;
    group.add(mesh);
  }
  const hub = new T.Object3D();
  return (row: number[], show: boolean) => {
    group.visible = show;
    group.position.set(row[2], row[3], 0.028);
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
