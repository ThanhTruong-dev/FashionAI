import assert from "node:assert/strict";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { test } from "node:test";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { rolldown } from "rolldown";

// Bundle only the shipped geometry exports; no DOM/WebGL or AI requests needed.
const source = resolve(import.meta.dirname, "../src/components/recommendation/tryOn3DArmGeometry.js");
const bundle = await rolldown({
  input: "arm-geometry-entry",
  platform: "node",
  plugins: [{ name: "geometry-entry", resolveId(id) { if (id === "arm-geometry-entry") return id; },
    load(id) { if (id === "arm-geometry-entry") return 'export { buildArmFitData, buildBareArmGeometry, buildMappedTopGeometry } from ' + JSON.stringify(source); } }],
  transform: { jsx: "react", define: { "import.meta.env": "{}" } },
  onwarn(warning, warn) { if (warning.code !== "MODULE_LEVEL_DIRECTIVE") warn(warning); },
});
const { output } = await bundle.generate({ format: "esm" });
await bundle.close();
const bundleDir = resolve(import.meta.dirname, "../../artifacts/local-test/tryon-generative-upgrade");
await mkdir(bundleDir, {recursive:true});
const bundleFile = resolve(bundleDir, "geometry-test-bundle.mjs");
await writeFile(bundleFile, output[0].code);
const { buildArmFitData, buildBareArmGeometry, buildMappedTopGeometry } = await import(pathToFileURL(bundleFile).href);


// Keep the actual rig, inverse bind matrices, geometry and skin weights. Images
// are irrelevant to the topology tests and would require a browser Image loader.
globalThis.ProgressEvent ??= class ProgressEvent {};
const bytes = await readFile(resolve(import.meta.dirname, "../public/models/stylized_female_avatar.glb"));
const jsonLength = bytes.readUInt32LE(12);
const gltf = JSON.parse(bytes.subarray(20, 20 + jsonLength));
gltf.images = [];
gltf.textures = [];
gltf.materials = [];
for (const mesh of gltf.meshes) for (const primitive of mesh.primitives) delete primitive.material;
gltf.buffers[0].uri = 'data:application/octet-stream;base64,' + bytes.subarray(28 + jsonLength).toString('base64');
const { scene } = await new GLTFLoader().parseAsync(JSON.stringify(gltf), "");
const top = scene.getObjectByName("Wolf3D_Outfit_Top");
const body = scene.getObjectByName("Wolf3D_Body");
const fits = buildArmFitData(top, body);
const boneIdxMap = Object.fromEntries(top.skeleton.bones.map((bone, index) => [bone.name, index]));
const layout = { front: [0, 0, .5, .5], back: [.5, 0, 1, .5], sleeve: [0, .5, .5, 1], complement: [.5, .5, 1, 1] };
const mappedTop = (ratio, slot = "upper", params = {}) => buildMappedTopGeometry({
  origTopGeo: top.geometry, boneIdxMap, armFits: fits, slot,
  structuralParams: { sleeve_type: ratio < .95 ? "short" : "long", sleeve_length_ratio: ratio, ...params },
  uvLayout: layout, yHemUpper: .92,
});
const vector = (attribute, index) => new THREE.Vector3().fromBufferAttribute(attribute, index);

function skinPoint(point, skin) {
  const result = new THREE.Vector3();
  for (const [index, weight] of skin) {
    if (weight) result.addScaledVector(point.clone().applyMatrix4(top.bindMatrix)
      .applyMatrix4(top.skeleton.boneInverses[index]).applyMatrix4(top.skeleton.bones[index].matrixWorld), weight);
  }
  return result.applyMatrix4(top.bindMatrixInverse);
}

test("arm paths use the GLB elbow and original open wrist loops", () => {
  assert.equal(fits.length, 2);
  for (const fit of fits) {
    assert.equal(fit.seam.length, 9);
    assert.ok(fit.elbow.z < -.03, "the original elbow is behind the torso plane");
    assert.ok(fit.wrist.z > .075, "the wrist bends forward from the elbow");
    assert.ok(fit.seamRatio > .9 && fit.seamRatio < .95);
    const bind = new THREE.Matrix4().copy(top.skeleton.boneInverses[fit.foreIndex]).invert();
    assert.ok(fit.elbow.distanceTo(new THREE.Vector3().setFromMatrixPosition(bind)) < 1e-6);
  }
});

test("bare arms have nondegenerate outward faces and normalized weights for every sleeve length", () => {
  for (const ratio of [.04, .3, .34, .68, .88]) {
    const geo = buildBareArmGeometry(fits, ratio);
    const p = geo.attributes.position, n = geo.attributes.normal, weights = geo.attributes.skinWeight;
    assert.ok(p.count > 1000);
    for (let i = 0; i < p.count; i++) {
      assert.ok(Math.abs(vector(n, i).length() - 1) < 1e-5);
      assert.ok(Math.abs([0, 1, 2, 3].reduce((s, j) => s + weights.getComponent(i, j), 0) - 1) < 1e-6);
    }
    for (let i = 0; i < geo.index.count; i += 3) {
      const a = geo.index.getX(i), b = geo.index.getX(i + 1), c = geo.index.getX(i + 2);
      const face = vector(p, b).sub(vector(p, a)).cross(vector(p, c).sub(vector(p, a)));
      assert.ok(face.length() > 1e-8, 'zero-area face at ratio ' + ratio);
      assert.ok(face.dot(vector(n, a)) > 0, 'inside-out triangle at ratio ' + ratio);
    }
  }
  assert.equal(buildBareArmGeometry(fits, 1).attributes.position.count, 0);
});

test("arm joins match hand positions, weights, and normals through all five body morphs and elbow poses", () => {
  const geo = buildBareArmGeometry(fits, .3);
  const bones = Object.fromEntries(top.skeleton.bones.map((bone) => [bone.name, bone]));
  const original = top.skeleton.bones.map((bone) => ({ scale: bone.scale.clone(), quaternion: bone.quaternion.clone() }));
  for (const [shoulder, bust, waist] of [[1.02, 1.05, .91], [1, .97, 1.02], [.95, .96, .94], [1.03, 1.07, 1.09], [1.09, 1.03, .97]]) {
    for (const elbowBend of [0, -.25, .25]) {
      top.skeleton.bones.forEach((bone, index) => { bone.scale.copy(original[index].scale); bone.quaternion.copy(original[index].quaternion); });
      bones.Spine.scale.set(waist, 1, waist);
      bones.Spine1.scale.set((waist + 1) * .5, 1, bust);
      bones.Spine2.scale.set(shoulder, 1, bust);
      bones.Spine1.rotateX(.012);
      bones.LeftForeArm.rotateZ(elbowBend);
      bones.RightForeArm.rotateZ(-elbowBend);
      scene.updateMatrixWorld(true);
      top.skeleton.update();
      for (const seamInfo of geo.userData.wristSeams) {
        const fit = fits.find((f) => f.side === seamInfo.side);
        fit.seam.forEach((sample, index) => {
          const vertex = seamInfo.start + index * 4;
          const p = vector(geo.attributes.position, vertex);
          const skin = [0, 1, 2, 3].map((j) => [geo.attributes.skinIndex.getComponent(vertex, j), geo.attributes.skinWeight.getComponent(vertex, j)]);
          assert.ok(skinPoint(p, skin).distanceTo(skinPoint(sample.position, sample.skin)) < 1e-6, "wrist opens under morph or bend");
          assert.ok(vector(geo.attributes.normal, vertex).distanceTo(sample.normal) < 1e-6, "normal seam at wrist");
        });
      }
      const posedFits = buildArmFitData(top, body);
      posedFits.forEach((fit, index) => assert.ok(fit.elbow.distanceTo(fits[index].elbow) < 1e-9, "must use bind pose, not animated world coordinates"));
    }
  }
  top.skeleton.bones.forEach((bone, index) => { bone.scale.copy(original[index].scale); bone.quaternion.copy(original[index].quaternion); });
});

test("short sleeves remove old cuff geometry while long sleeves retain the original mesh", () => {
  const long = mappedTop(1);
  assert.equal(long.attributes.position.count, top.geometry.index.count);
  const lower = mappedTop(.3, "lower");
  assert.equal(lower.attributes.position.count, top.geometry.index.count);
  for (const ratio of [.04, .3, .34, .68]) {
    const geo = mappedTop(ratio);
    assert.ok(geo.attributes.position.count < long.attributes.position.count);
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const weights = [0, 1, 2, 3].map((j) => [geo.attributes.skinIndex.getComponent(i, j), geo.attributes.skinWeight.getComponent(i, j)]);
      const foreWeight = weights.reduce((sum, [bone, w]) => sum + ([boneIdxMap.LeftForeArm, boneIdxMap.RightForeArm].includes(bone) ? w : 0), 0);
      if (ratio < .4) assert.ok(foreWeight < .6, "an old forearm/cuff triangle remains below a short sleeve");
      assert.ok(Number.isFinite(p.getX(i) + p.getY(i) + p.getZ(i)));
    }
  }
});


test("dress bodice stops at one measured waist UV while long sleeves remain intact", () => {
  for (const waistV of [.2719, .5154]) {
    for (const ratio of [.34, 1]) {
      const geo = mappedTop(ratio, "dress", {waist_v: waistV});
      const p = geo.attributes.position, uv = geo.attributes.uv;
      let seamFront = 0, seamBack = 0;
      for (let i = 0; i < p.count; i++) {
        if (uv.getY(i) >= .5) continue; // Sleeve quadrant has its own axial mapping.
        assert.ok(p.getY(i) >= 1.165 - 1e-6, "bodice overlaps the skirt below their join");
        assert.ok(uv.getY(i) <= waistV * .5 + 1e-6, "bodice repeats source pixels belonging to the skirt");
        if (Math.abs(p.getY(i) - 1.165) < 1e-6) {
          assert.ok(Math.abs(uv.getY(i) - waistV * .5) < 1e-6, "waist edge does not use the measured join row");
          if (uv.getX(i) < .5) seamFront++; else seamBack++;
        }
      }
      assert.ok(seamFront > 10 && seamBack > 10, "both front and back must reach the waist continuously");
    }
  }
  const sleeveVertices = (geo) => Array.from(geo.attributes.uv.array).filter((v, i) => i % 2 === 1 && v > .50001).length;
  assert.equal(sleeveVertices(mappedTop(1, "dress", {waist_v:.2719})), sleeveVertices(mappedTop(1)),
    "clipping the dress bodice must preserve sleeves extending below waist height");
});

function boundaryLoops(geometry) {
  const vertices = new Map(), edges = new Map();
  const p = geometry.attributes.position;
  const key = (i) => [p.getX(i), p.getY(i), p.getZ(i)].map(v => Math.round(v * 1e5)).join(",");
  for (let i=0; i<p.count; i+=3) {
    const tri = [i,i+1,i+2].map(j => { const k=key(j); vertices.set(k,vector(p,j)); return k; });
    for (let j=0;j<3;j++) {
      const a=tri[j], b=tri[(j+1)%3], edgeKey=[a,b].sort().join("|");
      const edge=edges.get(edgeKey) ?? {a,b,count:0}; edge.count++; edges.set(edgeKey,edge);
    }
  }
  const neighbors = new Map();
  for (const {a,b,count} of edges.values()) if (count === 1) {
    if (!neighbors.has(a)) neighbors.set(a,[]);
    if (!neighbors.has(b)) neighbors.set(b,[]);
    neighbors.get(a).push(b); neighbors.get(b).push(a);
  }
  const visited = new Set(), loops = [];
  for (const start of neighbors.keys()) {
    if (visited.has(start)) continue;
    const loop = []; let previous, current=start;
    while (current && !visited.has(current)) {
      visited.add(current); loop.push(vertices.get(current));
      const next=neighbors.get(current)?.find(k => k !== previous);
      previous=current; current=next;
    }
    if (current === start && loop.length >= 4) loops.push(loop);
  }
  return loops;
}

function insidePolygon(point, polygon) {
  let inside=false;
  for (let i=0,j=polygon.length-1;i<polygon.length;j=i++) {
    const a=polygon[i], b=polygon[j];
    if ((a.y>point.y)!==(b.y>point.y) && point.x<(b.x-a.x)*(point.y-a.y)/(b.y-a.y)+a.x) inside=!inside;
  }
  return inside;
}

test("the first bare arm ring fits inside the actual clipped cuff opening", () => {
  const protrusions=[];
  for (const ratio of [.30,.34,.68]) {
    const loops=boundaryLoops(mappedTop(ratio));
    const skin=buildBareArmGeometry(fits,ratio);
    let firstRing=0;
    for (const seam of skin.userData.wristSeams) {
      const fit=fits.find(f=>f.side===seam.side);
      const expected=ratio<fit.elbowRatio
        ? fit.shoulder.clone().lerp(fit.elbow,ratio/fit.elbowRatio)
        : fit.elbow.clone().lerp(fit.wrist,(ratio-fit.elbowRatio)/(1-fit.elbowRatio));
      const candidates=loops.map(points=>({points,center:points.reduce((sum,p)=>sum.add(p),new THREE.Vector3()).divideScalar(points.length)}));
      candidates.sort((a,b)=>a.center.distanceTo(expected)-b.center.distanceTo(expected));
      const cuff=candidates[0];
      assert.ok(cuff && cuff.center.distanceTo(expected)<.055,"could not locate the real cuff boundary");
      const normal=new THREE.Vector3();
      for(let i=0;i<cuff.points.length;i++) normal.add(cuff.points[i].clone().sub(cuff.center).cross(cuff.points[(i+1)%cuff.points.length].clone().sub(cuff.center)));
      normal.normalize();
      const u=cuff.points[0].clone().sub(cuff.center).normalize(), v=normal.clone().cross(u).normalize();
      const project=point=>{const delta=point.clone().sub(cuff.center);return new THREE.Vector2(delta.dot(u),delta.dot(v));};
      const polygon=cuff.points.map(project);
      for (let j=0;j<seam.count;j++) {
        const point=vector(skin.attributes.position,firstRing+j);
        assert.ok(Math.abs(point.clone().sub(cuff.center).dot(normal))<.008,"hidden bare arm extends too far behind the cuff");
        const projected=project(point);
        const boundaryDistance=Math.min(...polygon.map((a,i)=>{
          const b=polygon[(i+1)%polygon.length], edge=b.clone().sub(a);
          const t=THREE.MathUtils.clamp(projected.clone().sub(a).dot(edge)/edge.lengthSq(),0,1);
          return projected.distanceTo(a.clone().addScaledVector(edge,t));
        }));
        if (!insidePolygon(projected,polygon) && boundaryDistance>=1e-6) {
          protrusions.push({side:seam.side,ratio,distance:boundaryDistance});
        }
      }
      firstRing=seam.start+seam.count;
    }
  }
  assert.deepEqual(protrusions, [], "first skin ring must fit inside every cuff boundary");
});
