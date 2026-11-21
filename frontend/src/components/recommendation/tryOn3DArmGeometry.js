import * as THREE from "three";

export function sleeveLengthRatio(params) {
  const fallback = { sleeveless: 0.04, short: 0.3, three_quarter: 0.68, long: 1.0 }[params?.sleeve_type] ?? 1.0;
  const ratio = params?.sleeve_length_ratio == null ? fallback : Number(params.sleeve_length_ratio);
  return Number.isFinite(ratio) ? clamp01(ratio) : fallback;
}

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function mapIntoBox([u0,v0,u1,v1],u,v) { return [u0+clamp01(u)*(u1-u0),v0+clamp01(v)*(v1-v0)]; }

// All arm coordinates are in the top mesh's bind space. Reading inverse bind
// matrices keeps the reconstruction independent of the current breathing pose
// and body-shape scales.
export function buildArmFitData(topMesh, bodyMesh) {
  const boneIdxMap = Object.fromEntries(topMesh.skeleton.bones.map((bone, i) => [bone.name, i]));
  const bindPoint = (name) => new THREE.Vector3().setFromMatrixPosition(
    topMesh.skeleton.boneInverses[boneIdxMap[name]].clone().invert(),
  ).applyMatrix4(topMesh.bindMatrixInverse);
  const bodyToTop = topMesh.bindMatrixInverse.clone().multiply(bodyMesh.bindMatrix);
  const normalMatrix = new THREE.Matrix3().getNormalMatrix(bodyToTop);
  const geo = bodyMesh.geometry;
  const pos = geo.attributes.position;
  const indices = geo.index;
  const welded = [];
  const unique = new Map();
  const edges = new Map();
  for (let i = 0; i < pos.count; i++) {
    const key = [pos.getX(i), pos.getY(i), pos.getZ(i)].map((v) => Math.round(v * 1e6)).join(",");
    if (!unique.has(key)) unique.set(key, i);
    welded[i] = unique.get(key);
  }
  for (let i = 0; i < (indices?.count ?? pos.count); i += 3) {
    const tri = [0, 1, 2].map((j) => welded[indices ? indices.getX(i + j) : i + j]);
    for (let j = 0; j < 3; j++) {
      const a = tri[j];
      const b = tri[(j + 1) % 3];
      const key = `${Math.min(a, b)},${Math.max(a, b)}`;
      if (!edges.has(key)) edges.set(key, { a, b, count: 0 });
      edges.get(key).count += 1;
    }
  }
  const readVertex = (i) => ({
    position: new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(bodyToTop),
    normal: new THREE.Vector3().fromBufferAttribute(geo.attributes.normal, i).applyMatrix3(normalMatrix).normalize(),
    uv: new THREE.Vector2().fromBufferAttribute(geo.attributes.uv, i),
    skin: [0, 1, 2, 3].map((j) => [
      boneIdxMap[bodyMesh.skeleton.bones[geo.attributes.skinIndex.getComponent(i, j)].name],
      geo.attributes.skinWeight.getComponent(i, j),
    ]),
  });
  return ["Left", "Right"].map((side) => {
    const shoulder = bindPoint(`${side}Arm`);
    const elbow = bindPoint(`${side}ForeArm`);
    const wrist = bindPoint(`${side}Hand`);
    const upperLength = shoulder.distanceTo(elbow);
    const lowerLength = elbow.distanceTo(wrist);
    const length = upperLength + lowerLength;
    const upperDirection = elbow.clone().sub(shoulder).normalize();
    const lowerDirection = wrist.clone().sub(elbow).normalize();
    const arm = {
      side, shoulder, elbow, wrist, upperLength, lowerLength, length,
      upperDirection, lowerDirection, elbowRatio: upperLength / length,
      upperIndex: boneIdxMap[`${side}Arm`], foreIndex: boneIdxMap[`${side}ForeArm`],
    };
    // Only the open boundary beside this wrist belongs to the missing arm.
    // Weld UV duplicates before extracting it, so UV seams never become holes.
    const boundary = [...edges.values()].filter((edge) => edge.count === 1 &&
      readVertex(edge.a).position.distanceTo(wrist) < lowerLength * 0.27 &&
      readVertex(edge.b).position.distanceTo(wrist) < lowerLength * 0.27);
    if (!boundary.length) return { ...arm, seam: [] }; // A complete body needs no replacement arm.
    const neighbors = new Map();
    for (const { a, b } of boundary) {
      if (!neighbors.has(a)) neighbors.set(a, []);
      if (!neighbors.has(b)) neighbors.set(b, []);
      neighbors.get(a).push(b);
      neighbors.get(b).push(a);
    }
    const loop = [boundary[0].a];
    let previous = -1;
    let current = loop[0];
    while (loop.length <= neighbors.size) {
      const next = neighbors.get(current)?.find((v) => v !== previous);
      if (next === undefined || next === loop[0]) break;
      loop.push(next);
      previous = current;
      current = next;
    }
    const seam = loop.map(readVertex);
    const seamCenter = seam.reduce((sum, v) => sum.add(v.position), new THREE.Vector3()).divideScalar(seam.length);
    const seamRatio = (upperLength + seamCenter.clone().sub(elbow).dot(lowerDirection)) / length;
    const frameU = new THREE.Vector3(0, 0, 1).addScaledVector(lowerDirection, -lowerDirection.z).normalize();
    const frameV = lowerDirection.clone().cross(frameU).normalize();
    let signedArea = 0;
    for (let i = 0; i < seam.length; i++) {
      const a = seam[i].position.clone().sub(seamCenter);
      const b = seam[(i + 1) % seam.length].position.clone().sub(seamCenter);
      signedArea += a.dot(frameU) * b.dot(frameV) - b.dot(frameU) * a.dot(frameV);
    }
    if (signedArea < 0) seam.reverse();
    const wristRadius = seam.reduce((sum, v) => sum + v.position.distanceTo(seamCenter), 0) / seam.length;
    return { ...arm, seam, seamCenter, seamRatio, frameU, frameV, wristRadius, garmentGeometry: topMesh.geometry };
  });
}

function armProgress(arm, point) {
  const upper = point.clone().sub(arm.shoulder).dot(arm.upperDirection);
  const lower = point.clone().sub(arm.elbow).dot(arm.lowerDirection);
  const upperPoint = arm.shoulder.clone().addScaledVector(arm.upperDirection, THREE.MathUtils.clamp(upper, 0, arm.upperLength));
  const lowerPoint = arm.elbow.clone().addScaledVector(arm.lowerDirection, THREE.MathUtils.clamp(lower, 0, arm.lowerLength));
  return point.distanceToSquared(upperPoint) < point.distanceToSquared(lowerPoint)
    ? upper / arm.length
    : (arm.upperLength + lower) / arm.length;
}

function armCenter(arm, ratio) {
  const end = arm.seamCenter ?? arm.wrist;
  const endRatio = arm.seamRatio ?? 1;
  const beforeElbow = ratio <= arm.elbowRatio;
  const start = beforeElbow ? arm.shoulder : arm.elbow;
  const finish = beforeElbow ? arm.elbow : end;
  const span = beforeElbow ? arm.elbowRatio : endRatio - arm.elbowRatio;
  const t = clamp01((ratio - (beforeElbow ? 0 : arm.elbowRatio)) / span);
  const middleTangent = arm.upperDirection.clone().add(arm.lowerDirection).normalize();
  const m0 = (beforeElbow ? arm.upperDirection : middleTangent).clone().multiplyScalar(span * arm.length);
  const m1 = (beforeElbow ? middleTangent : arm.lowerDirection).clone().multiplyScalar(span * arm.length);
  const t2 = t * t;
  const t3 = t2 * t;
  return start.clone().multiplyScalar(2 * t3 - 3 * t2 + 1)
    .addScaledVector(m0, t3 - 2 * t2 + t)
    .addScaledVector(finish, -2 * t3 + 3 * t2)
    .addScaledVector(m1, t3 - t2);
}

function armTangent(arm, ratio) {
  return armCenter(arm, ratio + 0.001).sub(armCenter(arm, ratio - 0.001)).normalize();
}

function blendSkin(a, b, t) {
  const weights = new Map();
  for (const [index, weight] of a) weights.set(index, (weights.get(index) || 0) + weight * (1 - t));
  for (const [index, weight] of b) weights.set(index, (weights.get(index) || 0) + weight * t);
  const skin = [...weights].filter(([, w]) => w > 0).sort((x, y) => y[1] - x[1]).slice(0, 4);
  const sum = skin.reduce((total, [, w]) => total + w, 0);
  while (skin.length < 4) skin.push([0, 0]);
  return skin.map(([i, w]) => [i, w / sum]);
}

function sleeveOpeningRadius(arm, ratio, direction) {
  const geo=arm.garmentGeometry;
  if(!geo) return Infinity;
  const pos=geo.attributes.position, idx=geo.index;
  const center=armCenter(arm,ratio);
  const ray=new THREE.Ray(center,direction.clone().normalize());
  const hit=new THREE.Vector3(); let nearest=Infinity;
  for(let i=0;i<(idx?.count??pos.count);i+=3) {
    const tri=[0,1,2].map(j=>new THREE.Vector3().fromBufferAttribute(pos,idx?idx.getX(i+j):i+j));
    if((tri[0].x>=0)!==(arm.side==="Left")) continue;
    if(ray.intersectTriangle(tri[0],tri[1],tri[2],false,hit)) {
      const radius=center.distanceTo(hit);
      if(radius>.008 && radius<.11) nearest=Math.min(nearest,radius);
    }
  }
  return nearest;
}

export function buildBareArmGeometry(armFits, sleeveRatio) {
  const positions = [], uvs = [], skinIndices = [], skinWeights = [], triangles = [];
  const seamNormals = [];
  const seams = [];
  const RINGS = 32;
  for (const arm of armFits) {
    if (!arm.seam.length || sleeveRatio >= arm.seamRatio) continue;
    // Subdivide the *edges* of the real wrist loop, preserving an exact join.
    // A new circular ring at the wrist would leave gaps beside the hand.
    const ring = [];
    for (let i = 0; i < arm.seam.length; i++) {
      const a = arm.seam[i], b = arm.seam[(i + 1) % arm.seam.length];
      for (let j = 0; j < 4; j++) {
        const t = j / 4;
        const position = a.position.clone().lerp(b.position, t);
        const radial = position.clone().sub(arm.seamCenter);
        ring.push({ position, normal: a.normal.clone().lerp(b.normal, t).normalize(),
          uv: a.uv.clone().lerp(b.uv, t), skin: blendSkin(a.skin, b.skin, t),
          angle: Math.atan2(radial.dot(arm.frameV), radial.dot(arm.frameU)) });
      }
    }
    const cuffTangent = armTangent(arm, sleeveRatio);
    const cuffRotation = new THREE.Quaternion().setFromUnitVectors(arm.lowerDirection, cuffTangent);
    const cuffU = arm.frameU.clone().applyQuaternion(cuffRotation);
    const cuffV = arm.frameV.clone().applyQuaternion(cuffRotation);
    const cuffRadii = ring.map(sample => sleeveOpeningRadius(arm, sleeveRatio,
      cuffU.clone().multiplyScalar(Math.cos(sample.angle)).addScaledVector(cuffV, Math.sin(sample.angle))));
    const offset = positions.length / 3;
    const startRatio = Math.max(0, sleeveRatio - 0.004);
    for (let r = 0; r <= RINGS; r++) {
      const ratio = THREE.MathUtils.lerp(startRatio, arm.seamRatio, r / RINGS);
      const center = armCenter(arm, ratio);
      const tangent = armTangent(arm, ratio);
      const rotation = new THREE.Quaternion().setFromUnitVectors(arm.lowerDirection, tangent);
      const u = arm.frameU.clone().applyQuaternion(rotation);
      const v = arm.frameV.clone().applyQuaternion(rotation);
      const profile = [[0, 2.15], [0.16, 2.12], [0.36, 1.74], [arm.elbowRatio, 1.35],
        [0.64, 1.60], [0.78, 1.34], [arm.seamRatio, 1.0]];
      let radius = arm.wristRadius;
      for (let k = 1; k < profile.length; k++) {
        if (ratio <= profile[k][0]) {
          const t = THREE.MathUtils.smoothstep(ratio, profile[k - 1][0], profile[k][0]);
          radius *= THREE.MathUtils.lerp(profile[k - 1][1], profile[k][1], t);
          break;
        }
      }
      const wristBlend = THREE.MathUtils.smoothstep(ratio, arm.seamRatio - 0.14, arm.seamRatio);
      const foreWeight = THREE.MathUtils.smoothstep(ratio, arm.elbowRatio - 0.10, arm.elbowRatio + 0.10);
      for (let j = 0; j < ring.length; j++) {
        const sample = ring[j];
        // Start inside the actual cuff opening. A long hidden extension used
        // to poke through the back of the sleeve on short-sleeve garments.
        const cuffBlend = 1 - THREE.MathUtils.smoothstep(ratio, sleeveRatio, sleeveRatio + 0.10);
        const cuffLimit = Number.isFinite(cuffRadii[j]) ? cuffRadii[j] * 0.88 : radius;
        const fittedRadius = Math.min(radius, THREE.MathUtils.lerp(radius, cuffLimit, cuffBlend));
        const radial = u.clone().multiplyScalar(Math.cos(sample.angle) * fittedRadius)
          .addScaledVector(v, Math.sin(sample.angle) * fittedRadius * 0.94);
        const wristRadial = sample.position.clone().sub(arm.seamCenter).applyQuaternion(rotation);
        radial.lerp(wristRadial, wristBlend);
        const point = r === RINGS ? sample.position : center.clone().add(radial);
        positions.push(...point.toArray());
        uvs.push(...sample.uv.toArray());
        const skin = blendSkin([[arm.upperIndex, 1 - foreWeight], [arm.foreIndex, foreWeight]], sample.skin, wristBlend);
        skinIndices.push(...skin.map(([i]) => i));
        skinWeights.push(...skin.map(([, w]) => w));
        if (r >= RINGS - 3) seamNormals.push({ index: offset + r * ring.length + j, normal: sample.normal, blend: (r - (RINGS - 3)) / 3 });
      }
    }
    for (let r = 0; r < RINGS; r++) {
      for (let j = 0; j < ring.length; j++) {
        const a = offset + r * ring.length + j;
        const b = offset + r * ring.length + (j + 1) % ring.length;
        const c = a + ring.length;
        const d = b + ring.length;
        triangles.push(a, b, c, b, d, c);
      }
    }
    seams.push({ side: arm.side, start: offset + RINGS * ring.length, count: ring.length });
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geo.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(skinIndices, 4));
  geo.setAttribute("skinWeight", new THREE.Float32BufferAttribute(skinWeights, 4));
  geo.setIndex(triangles);
  geo.computeVertexNormals();
  for (const { index, normal, blend } of seamNormals) {
    const n = new THREE.Vector3().fromBufferAttribute(geo.attributes.normal, index).lerp(normal, blend).normalize();
    geo.attributes.normal.setXYZ(index, n.x, n.y, n.z);
  }
  geo.userData.wristSeams = seams;
  return geo;
}

export function buildMappedTopGeometry({ origTopGeo, boneIdxMap, armFits, slot, structuralParams, uvLayout, yHemUpper }) {
  const geo = origTopGeo.index ? origTopGeo.toNonIndexed() : origTopGeo.clone();
  const pos = geo.attributes.position;
  const nrm = geo.attributes.normal;
  const skIdx = geo.attributes.skinIndex;
  const skW = geo.attributes.skinWeight;
  const armBoneSet = new Set(["LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand"].map((name) => boneIdxMap[name]));
  const neckType = structuralParams?.neckline_type || "round";
  const sleeveRatio = sleeveLengthRatio(structuralParams);
  const isLowerMode = slot === "lower";
  const out = { position: [], normal: [], uv: [], skinIndex: [], skinWeight: [] };
  const vertex = (i) => {
    const position = new THREE.Vector3().fromBufferAttribute(pos, i);
    const normal = new THREE.Vector3().fromBufferAttribute(nrm, i);
    const skin = [0, 1, 2, 3].map((j) => [skIdx.getComponent(i, j), skW.getComponent(i, j)]);
    const armWeight = skin.reduce((sum, [idx, w]) => sum + (armBoneSet.has(idx) ? w : 0), 0);
    if (armWeight < 0.25 && position.y > 1.432 && (neckType === "high" || neckType === "round" || isLowerMode)) {
      const radius = Math.hypot(position.x, position.z - 0.014);
      if (radius > 0.068) {
        const scale = (0.068 + (radius - 0.068) * 0.56) / radius;
        position.x *= scale;
        position.z = 0.014 + (position.z - 0.014) * scale;
      }
      if (position.y > 1.505 && (neckType === "round" || isLowerMode)) position.y = 1.505 + (position.y - 1.505) * 0.35;
    }
    if (armWeight < 0.25 && !isLowerMode && neckType === "v_neck" && position.z > 0.05 && position.y > 1.33 && position.y < 1.48) {
      const halfWidth = 0.052 * (1 - clamp01((1.48 - position.y) / 0.15));
      if (Math.abs(position.x) < halfWidth) position.z -= 0.0045 * (1 - Math.abs(position.x) / Math.max(0.005, halfWidth));
    }
    return { position, normal, skin, armWeight };
  };
  for (let t = 0; t < pos.count; t += 3) {
    let polygon = [vertex(t), vertex(t + 1), vertex(t + 2)];
    const isArm = polygon.reduce((sum, v) => sum + v.armWeight, 0) / 3 >= 0.34;
    const arm = armFits.find((fit) => fit.side === (polygon[0].position.x >= 0 ? "Left" : "Right"));
    if (isArm && !isLowerMode && sleeveRatio < 0.95) {
      const center = armCenter(arm, sleeveRatio);
      const tangent = armTangent(arm, sleeveRatio);
      const clipped = [];
      // Clip crossing triangles at the cuff plane, interpolating the original
      // normals and bone weights. No old sleeve/cuff faces survive below it.
      for (let i = 0; i < polygon.length; i++) {
        const a = polygon[i], b = polygon[(i + 1) % polygon.length];
        const da = a.position.clone().sub(center).dot(tangent);
        const db = b.position.clone().sub(center).dot(tangent);
        if (da <= 0) clipped.push(a);
        if ((da <= 0) !== (db <= 0)) {
          const blend = da / (da - db);
          clipped.push({ position: a.position.clone().lerp(b.position, blend), normal: a.normal.clone().lerp(b.normal, blend).normalize(), skin: blendSkin(a.skin, b.skin, blend) });
        }
      }
      polygon = clipped;
    }
    if (slot === "dress" && !isArm) {
      const clipped = [];
      for (let i=0; i<polygon.length; i++) {
        const a=polygon[i], b=polygon[(i+1)%polygon.length];
        const da=1.165-a.position.y, db=1.165-b.position.y;
        if (da<=0) clipped.push(a);
        if((da<=0)!==(db<=0)) { const blend=da/(da-db); clipped.push({position:a.position.clone().lerp(b.position,blend),normal:a.normal.clone().lerp(b.normal,blend).normalize(),skin:blendSkin(a.skin,b.skin,blend)}); }
      }
      polygon=clipped;
    }
    const back = nrm.getZ(t) + nrm.getZ(t + 1) + nrm.getZ(t + 2) < -0.06;
    for (let j = 1; j < polygon.length - 1; j++) {
      for (const point of [polygon[0], polygon[j], polygon[j + 1]]) {
        const p = point.position;
        let uv;
        if (isArm) {
          const progress = clamp01(armProgress(arm, p));
          const center = armCenter(arm, progress);
          const radial = p.clone().sub(center);
          const tangent = armTangent(arm, Math.min(progress, arm.seamRatio ?? 1));
          const u = new THREE.Vector3(0, 0, 1).addScaledVector(tangent, -tangent.z).normalize();
          const v = tangent.clone().cross(u);
          const angle = Math.atan2(radial.dot(v), radial.dot(u));
          uv = mapIntoBox(isLowerMode ? uvLayout.complement : uvLayout.sleeve, Math.abs(angle) / Math.PI,
            isLowerMode ? progress : Math.min(progress, Math.max(0, sleeveRatio - 0.008)));
        } else {
          let vertical = (1.518 - p.y) / (1.518 - (slot === "upper" ? yHemUpper : slot === "dress" ? 1.165 : 1.132));
          if (slot === "dress") vertical *= Number(structuralParams.waist_v ?? 0.38);
          uv = mapIntoBox(isLowerMode ? uvLayout.complement : back ? uvLayout.back : uvLayout.front, 0.5 + p.x / 0.268, vertical);
        }
        out.position.push(...p.toArray());
        out.normal.push(...point.normal.toArray());
        out.uv.push(...uv);
        out.skinIndex.push(...point.skin.map(([i]) => i));
        out.skinWeight.push(...point.skin.map(([, w]) => w));
      }
    }
  }
  geo.dispose();
  const result = new THREE.BufferGeometry();
  for (const [name, size] of [["position", 3], ["normal", 3], ["uv", 2], ["skinWeight", 4]]) result.setAttribute(name, new THREE.Float32BufferAttribute(out[name], size));
  result.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(out.skinIndex, 4));
  return result;
}


/** Smooth shared surface positions without welding distinct atlas UV seams. */
export function smoothCoincidentNormals(geometry) {
  const positions=geometry.attributes.position, normals=geometry.attributes.normal;
  const sums=new Map(), keys=[];
  for(let i=0;i<positions.count;i++) {
    const key=[positions.getX(i),positions.getY(i),positions.getZ(i)].map(v=>Math.round(v*1e6)).join(",");
    keys.push(key);
    if(!sums.has(key)) sums.set(key,new THREE.Vector3());
    sums.get(key).add(new THREE.Vector3().fromBufferAttribute(normals,i));
  }
  for(let i=0;i<positions.count;i++) {
    const n=sums.get(keys[i]).clone().normalize();
    normals.setXYZ(i,n.x,n.y,n.z);
  }
  normals.needsUpdate=true;
  return geometry;
}
