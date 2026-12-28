import * as T from "three";
import { Sky } from "three/examples/jsm/objects/Sky.js";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";

// Bake a volumetric sky and a diffuse/specular trackside bounce probe once per scene.
export function lighting(
  renderer: T.WebGLRenderer,
  scene: T.Scene,
  camera: T.PerspectiveCamera,
  sun: T.DirectionalLight,
  at: number[],
) {
  const sky = new Sky();
  sky.scale.setScalar(4000);
  const u = sky.material.uniforms;
  u.sunPosition.value.set(-30, 60, -40);
  u.mieCoefficient.value *= 2;
  u.rayleigh.value = 1.5;
  u.cloudCoverage.value = 0.44;
  u.cloudDensity.value = 0.64;
  const dome = new T.Scene();
  dome.add(sky);
  const skyMap = new T.WebGLCubeRenderTarget(256, { type: T.HalfFloatType });
  const capture = new T.CubeCamera(0.2, 5000, skyMap);
  capture.update(renderer, dome);
  scene.background = skyMap.texture;
  scene.backgroundIntensity = 0.16;
  scene.backgroundRotation.x = Math.PI / 2;
  sky.dispose();
  const probe = new T.WebGLCubeRenderTarget(128, { type: T.HalfFloatType });
  const bounce = new T.CubeCamera(0.15, 400, probe);
  bounce.position.set((at[1] + at[3]) / 2, (at[2] + at[4]) / 2, 1.7);
  bounce.update(renderer, scene);
  scene.environment = probe.texture;
  scene.environmentIntensity = 0.55;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  sun.castShadow = true;
  sun.shadow.mapSize.set(1536, 1536);
  Object.assign(sun.shadow.camera, {
    left: -28,
    right: 28,
    bottom: -28,
    top: 28,
    near: 1,
    far: 155,
  });
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.normalBias = 0.016;
  sun.shadow.bias = -0.00012;
  scene.add(sun.target);
  // Trace reflected view rays against this frame's depth buffer, restricted to the road plane.
  const rt = new T.WebGLRenderTarget(1, 1, {
    depthTexture: new T.DepthTexture(1, 1),
    type: T.HalfFloatType,
  });
  const material = new T.ShaderMaterial({
    uniforms: {
      beauty: { value: rt.texture },
      depthMap: { value: rt.depthTexture },
      proj: { value: camera.projectionMatrix },
      inv: { value: camera.projectionMatrixInverse },
      world: { value: camera.matrixWorld },
    },
    vertexShader: `varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader: `varying vec2 st;
 uniform sampler2D beauty,depthMap;
 uniform mat4 proj,inv,world;
 vec3 positionAt(vec2 uv){
 vec4 v=inv*vec4(2.*uv-1.,2.*texture2D(depthMap,uv).r-1.,1.);
 return v.xyz/v.w;
 }
 void main(){
 vec3 col=texture2D(beauty,st).rgb;
 vec3 p=positionAt(st);
 vec3 up=vec3(world[0].z,world[1].z,world[2].z);
 vec3 ray=reflect(normalize(p),up);
 float h=(world*vec4(p,1.)).z;
 if(abs(h)<.02 && -p.z<48. && dot(ray,up)>.02){
 float last=0.;
 for(int i=1;i<=32;i++){
 float t=float(i)*(.055+.014*float(i));
 vec3 q=p+t*ray;
 vec4 clip=proj*vec4(q,1.);
 vec2 uv=clip.xy/clip.w*.5+.5;
 if(min(uv.x,uv.y)<0. || max(uv.x,uv.y)>1.)break;
 float gap=positionAt(uv).z-q.z;
 if(gap>0. && gap<.12+.035*float(i) && last<=0.){
 float weight=.24*pow(1.-dot(ray,up),2.)*(1.-t/17.);
 col=mix(col,texture2D(beauty,uv).rgb,weight);
 break;
 }
 last=gap;
 }
 }
 gl_FragColor=vec4(col,1.);
 #include <colorspace_fragment>
 }`,
  });
  const quad = new FullScreenQuad(material);
  return {
    draw(x: number, y: number, w: number, h: number, reflect: boolean) {
      sun.position.set(x - 30, y + 40, 60);
      sun.target.position.set(x, y, 0);
      if (!reflect) {
        renderer.render(scene, camera);
        return;
      }
      rt.setSize(w, h);
      renderer.setRenderTarget(rt);
      renderer.render(scene, camera);
      renderer.setRenderTarget(null);
      quad.render(renderer);
    },
    dispose() {
      rt.dispose();
      quad.dispose();
      material.dispose();
      skyMap.dispose();
      probe.dispose();
      sun.shadow.dispose();
    },
  };
}
