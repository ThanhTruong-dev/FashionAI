import * as THREE from "three";
import { smoothCoincidentNormals } from "../tryOn3DArmGeometry";

export const CATEGORY_OPTIONS = [
  { value: "auto", label: "Tự động theo sản phẩm" },
  { value: "upper", label: "Áo (Phối kèm quần jeans 3D)" },
  { value: "dress", label: "Đầm liền / Váy dài toàn thân" },
  { value: "lower", label: "Quần / Chân váy (Phối áo trắng)" },
];

export const BODY_SHAPE_OPTIONS = [
  { value: "hourglass", label: "Đồng hồ cát", scales: { shoulder_x: 1.02, bust_z: 1.05, waist_xz: 0.91, hip_x: 1.05, hip_z: 1.04 } },
  { value: "rectangle", label: "Chữ nhật", scales: { shoulder_x: 1.0, bust_z: 0.97, waist_xz: 1.02, hip_x: 0.98, hip_z: 0.98 } },
  { value: "pear", label: "Quả lê", scales: { shoulder_x: 0.95, bust_z: 0.96, waist_xz: 0.94, hip_x: 1.1, hip_z: 1.07 } },
  { value: "apple", label: "Quả táo", scales: { shoulder_x: 1.03, bust_z: 1.07, waist_xz: 1.09, hip_x: 1.01, hip_z: 1.02 } },
  { value: "inverted_triangle", label: "Tam giác ngược", scales: { shoulder_x: 1.09, bust_z: 1.03, waist_xz: 0.97, hip_x: 0.94, hip_z: 0.95 } },
];

export const CAMERA_ANGLES = [
  { deg: 0, label: "Mặt trước (0°)" },
  { deg: 45, label: "Góc nghiêng (45°)" },
  { deg: 90, label: "Mặt bên (90°)" },
  { deg: 180, label: "Mặt sau (180°)" },
];

export const SLOT_LABELS = {
  upper: "Áo 3D · Phối Jeans xanh",
  lower: "Quần/Chân váy 3D",
  dress: "Đầm liền 3D 360°",
};

export const DEFAULT_UV_LAYOUT = {
  front: [0.02344, 0.02344, 0.47656, 0.47656],
  back: [0.52344, 0.02344, 0.97656, 0.47656],
  sleeve: [0.02344, 0.52344, 0.47656, 0.97656],
  complement: [0.52344, 0.52344, 0.97656, 0.97656],
};

export const tryOn3DSessionCache = new Map();
const garmentBlobIds = new WeakMap();
let nextGarmentBlobId = 1;

function garmentSourceKey(source) {
  if (!(source instanceof Blob)) return String(source || "");
  if (!garmentBlobIds.has(source)) garmentBlobIds.set(source, nextGarmentBlobId++);
  return `blob:${garmentBlobIds.get(source)}`;
}

export function tryOn3DCacheKey(source, category, bodyShape, garmentName) {
  return JSON.stringify(["sleeve-fit-v2", garmentSourceKey(source), category, bodyShape, garmentName]);
}

export function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

export function mapIntoBox(box, uLocal, vLocal) {
  const [u0, v0, u1, v1] = box;
  return [
    u0 + clamp01(uLocal) * (u1 - u0),
    v0 + clamp01(vLocal) * (v1 - v0),
  ];
}

export function loadBase64Texture(base64Png, isColor = true) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const tex = new THREE.Texture(img);
      tex.flipY = false;
      tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      tex.wrapS = THREE.ClampToEdgeWrapping;
      tex.wrapT = THREE.ClampToEdgeWrapping;
      tex.anisotropy = 8;
      tex.needsUpdate = true;
      resolve(tex);
    };
    img.onerror = (err) => reject(err);
    img.src = `data:image/png;base64,${base64Png}`;
  });
}

/**
 * Tái tạo giày sneaker trắng kem hiện đại từ texture gốc của Wolf3D_Outfit_Footwear,
 * giữ nguyên Ambient Occlusion & nếp gấp 3D gốc của Ready Player Me.
 */
export function buildWhiteSneakerMaterial(origMat) {
  const mat = origMat.clone();
  const srcImg = origMat.map?.image;
  if (srcImg && srcImg.width > 4) {
    const canvas = document.createElement("canvas");
    canvas.width = srcImg.width;
    canvas.height = srcImg.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(srcImg, 0, 0);
    const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const d = imgData.data;
    for (let i = 0; i < d.length; i += 4) {
      const luma = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
      const bright = Math.min(250, Math.round(206 + luma * 0.95));
      d[i] = bright;
      d[i + 1] = Math.max(0, bright - 2);
      d[i + 2] = Math.max(0, bright - 5);
    }
    ctx.putImageData(imgData, 0, 0);
    const sneakerTex = new THREE.CanvasTexture(canvas);
    sneakerTex.flipY = origMat.map.flipY;
    sneakerTex.colorSpace = THREE.SRGBColorSpace;
    sneakerTex.needsUpdate = true;
    mat.map = sneakerTex;
  } else {
    mat.color = new THREE.Color("#f3f2ef");
  }
  mat.roughness = 0.58;
  mat.metalness = 0.04;
  mat.needsUpdate = true;
  return mat;
}

/**
 * Đo biên dạng 3D thực tế (r(theta, y)) nối liền từ eo thân áo Wolf3D_Outfit_Top (y=1.165)
 * xuống hông/đùi Wolf3D_Outfit_Bottom (y=1.06..0.90) để tà áo peplum & chân váy đầm liền mạch 100%.
 */
export function measureBodyEnvelope(topGeo, bottomGeo) {
  const BINS = 48;
  const Y_SLICES = [1.165, 1.09, 1.02, 0.96, 0.90];
  const table = Y_SLICES.map(() => new Float32Array(BINS).fill(0.088));
  const cz = 0.036;

  const topPos = topGeo.attributes.position;
  for (let i = 0; i < topPos.count; i++) {
    const x = topPos.getX(i);
    const y = topPos.getY(i);
    const z = topPos.getZ(i);
    if (Math.abs(x) > 0.148 || Math.abs(y - 1.165) > 0.032) continue;
    const dx = x;
    const dz = z - cz;
    const r = Math.sqrt(dx * dx + dz * dz);
    let ang = Math.atan2(dz, dx);
    if (ang < 0) ang += Math.PI * 2;
    const bin = Math.min(BINS - 1, Math.floor((ang / (Math.PI * 2)) * BINS));
    if (r > table[0][bin]) table[0][bin] = r;
  }

  const botPos = bottomGeo.attributes.position;
  for (let i = 0; i < botPos.count; i++) {
    const x = botPos.getX(i);
    const y = botPos.getY(i);
    const z = botPos.getZ(i);
    if (y < 0.86 || y > 1.13) continue;
    const dx = x;
    const dz = z - cz;
    const r = Math.sqrt(dx * dx + dz * dz);
    let ang = Math.atan2(dz, dx);
    if (ang < 0) ang += Math.PI * 2;
    const bin = Math.min(BINS - 1, Math.floor((ang / (Math.PI * 2)) * BINS));

    for (let si = 1; si < Y_SLICES.length; si++) {
      if (Math.abs(y - Y_SLICES[si]) < 0.042) {
        if (r > table[si][bin]) table[si][bin] = r;
      }
    }
  }

  return {
    cz,
    slices: Y_SLICES,
    radii: table.map((arr) => {
      const smoothed = new Float32Array(BINS);
      for (let b = 0; b < BINS; b++) {
        let sum = 0;
        for (let k = -2; k <= 2; k++) {
          sum += arr[(b + k + BINS) % BINS];
        }
        smoothed[b] = sum / 5;
      }
      return smoothed;
    }),
  };
}

export function sampleEnvelopeRadius(env, y, theta) {
  const { slices, radii } = env;
  let ang = theta % (Math.PI * 2);
  if (ang < 0) ang += Math.PI * 2;
  const BINS = radii[0].length;
  const fBin = (ang / (Math.PI * 2)) * BINS;
  const b0 = Math.floor(fBin) % BINS;
  const b1 = (b0 + 1) % BINS;
  const tb = fBin - Math.floor(fBin);

  const sampleSlice = (si) => radii[si][b0] * (1 - tb) + radii[si][b1] * tb;

  if (y >= slices[0]) return sampleSlice(0);
  if (y <= slices[slices.length - 1]) return sampleSlice(slices.length - 1);
  for (let si = 0; si < slices.length - 1; si++) {
    const yHi = slices[si];
    const yLo = slices[si + 1];
    if (y <= yHi && y >= yLo) {
      const ty = (yHi - y) / (yHi - yLo);
      return sampleSlice(si) * (1 - ty) + sampleSlice(si + 1) * ty;
    }
  }
  return sampleSlice(slices.length - 1);
}

/**
 * Dựng hình học tà áo peplum / chân váy xếp ly 3D gắn trực tiếp xương Rigged Skeleton
 * (Spine, Hips, LeftUpLeg, RightUpLeg, LeftLeg, RightLeg) khớp từng milimet vào eo Wolf3D_Outfit_Top.
 */
export function buildRiggedDrapeGeometry({
  env,
  boneIdxMap,
  yTop,
  yHem,
  vTopFrac,
  vBotFrac,
  flareAmount,
  pleatDepth,
  pleatCount,
  uvLayout,
  useComplementUv = false,
}) {
  const RADIAL = 72;
  const RINGS = 28;
  const positions = [];
  const uvs = [];
  const skinIndices = [];
  const skinWeights = [];

  const spineIdx = boneIdxMap.Spine ?? 1;
  const hipsIdx = boneIdxMap.Hips ?? 0;
  const lUpLeg = boneIdxMap.LeftUpLeg ?? 57;
  const rUpLeg = boneIdxMap.RightUpLeg ?? 62;
  const lLeg = boneIdxMap.LeftLeg ?? 58;
  const rLeg = boneIdxMap.RightLeg ?? 63;

  const gridPts = [];
  const halfWidths = [];

  for (let ri = 0; ri <= RINGS; ri++) {
    const t = ri / RINGS;
    const y = yTop + (yHem - yTop) * t;
    const ring = [];
    let maxAbsX = 0.12;

    const flare = flareAmount * Math.pow(t, 1.12);
    const tierGather =
      pleatDepth > 0.0025
        ? 0.0035 * Math.sin(t * Math.PI * 3.0) * Math.min(1, t * 3.0)
        : 0;

    for (let si = 0; si < RADIAL; si++) {
      const theta = (si / RADIAL) * Math.PI * 2;
      const baseR = sampleEnvelopeRadius(env, Math.max(0.9, y), theta);
      const clearance = 0.0008 + 0.0075 * Math.min(1, t * 3.2);
      const pleat =
        pleatDepth *
        Math.pow(t, 0.9) *
        (0.7 * Math.sin(theta * pleatCount) + 0.3 * Math.cos(theta * (pleatCount * 0.5)));

      const aspectMod = 1.0 - 0.13 * t * Math.pow(Math.sin(theta), 2);
      const r = (baseR + clearance + flare + tierGather + pleat) * aspectMod;

      const x = r * Math.cos(theta);
      const z = env.cz + r * Math.sin(theta);
      if (Math.abs(x) > maxAbsX) maxAbsX = Math.abs(x);
      ring.push({ x, y, z, theta });
    }
    gridPts.push(ring);
    halfWidths.push(maxAbsX);
  }

  function computeSkinForPoint(x, y) {
    if (y > 1.08) {
      const wSpine = clamp01((y - 1.08) / 0.082);
      return { idx: [spineIdx, hipsIdx, 0, 0], w: [wSpine, 1 - wSpine, 0, 0] };
    }
    if (y > 0.88) {
      const legBias = clamp01((1.08 - y) / 0.22) * 0.68;
      const sideBone = x >= 0 ? lUpLeg : rUpLeg;
      return { idx: [hipsIdx, sideBone, 0, 0], w: [1 - legBias, legBias, 0, 0] };
    }
    const lowProgress = clamp01((0.88 - y) / 0.55);
    const lWeight = clamp01(0.5 + x * 2.1);
    const rWeight = 1 - lWeight;
    const upperShare = 1 - 0.45 * lowProgress;
    const lowerShare = 0.45 * lowProgress;
    const wHips = 0.22 * (1 - lowProgress);
    const rem = 1 - wHips;
    return {
      idx: [hipsIdx, x >= 0 ? lUpLeg : rUpLeg, x >= 0 ? lLeg : rLeg, rWeight > lWeight ? lUpLeg : rUpLeg],
      w: [
        wHips,
        rem * upperShare * Math.max(lWeight, rWeight),
        rem * lowerShare,
        rem * upperShare * Math.min(lWeight, rWeight),
      ],
    };
  }

  for (let ri = 0; ri < RINGS; ri++) {
    const t0 = ri / RINGS;
    const t1 = (ri + 1) / RINGS;
    const v0 = vTopFrac + (vBotFrac - vTopFrac) * t0;
    const v1 = vTopFrac + (vBotFrac - vTopFrac) * t1;
    const hw0 = halfWidths[ri];
    const hw1 = halfWidths[ri + 1];

    for (let si = 0; si < RADIAL; si++) {
      const sj = (si + 1) % RADIAL;
      const p00 = gridPts[ri][si];
      const p10 = gridPts[ri][sj];
      const p01 = gridPts[ri + 1][si];
      const p11 = gridPts[ri + 1][sj];

      const midZ = 0.25 * (p00.z + p10.z + p01.z + p11.z) - env.cz;
      const box = useComplementUv
        ? uvLayout.complement
        : midZ >= 0
          ? uvLayout.front
          : uvLayout.back;

      const emitTri = (a, hwA, vA, b, hwB, vB, c, hwC, vC) => {
        for (const [pt, hw, vLoc] of [
          [a, hwA, vA],
          [b, hwB, vB],
          [c, hwC, vC],
        ]) {
          positions.push(pt.x, pt.y, pt.z);
          const uLoc = clamp01(0.5 + pt.x / (2.02 * hw));
          const [uAtlas, vAtlas] = mapIntoBox(box, uLoc, vLoc);
          uvs.push(uAtlas, vAtlas);
          const sk = computeSkinForPoint(pt.x, pt.y);
          skinIndices.push(...sk.idx);
          skinWeights.push(...sk.w);
        }
      };

      emitTri(p00, hw0, v0, p01, hw1, v1, p10, hw0, v0);
      emitTri(p10, hw0, v0, p01, hw1, v1, p11, hw1, v1);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geo.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(skinIndices, 4));
  geo.setAttribute("skinWeight", new THREE.Float32BufferAttribute(skinWeights, 4));
  geo.computeVertexNormals();
  return smoothCoincidentNormals(geo);
}

/**
 * Ánh xạ UV lên Wolf3D_Outfit_Bottom.
 */
export function buildMappedBottomGeometry({
  origBottomGeo,
  slot,
  lowerIsSkirt,
  dressHemY,
  yHemUpper,
  untuckedUpper,
  uvLayout,
}) {
  const src = origBottomGeo.toNonIndexed();
  const pos = src.attributes.position;
  const nrm = src.attributes.normal;
  const skIdx = src.attributes.skinIndex;
  const skW = src.attributes.skinWeight;

  const isCalfOnly = slot === "dress" || (slot === "lower" && lowerIsSkirt);
  const cutoffY = isCalfOnly
    ? dressHemY + 0.055
    : slot === "upper" && untuckedUpper
      ? yHemUpper + 0.032
      : 99.0;

  const outPos = [];
  const outUv = [];
  const outSkIdx = [];
  const outSkW = [];

  for (let t = 0; t < pos.count; t += 3) {
    const yAvg = (pos.getY(t) + pos.getY(t + 1) + pos.getY(t + 2)) / 3;
    if (yAvg > cutoffY) continue;

    const nzAvg = (nrm.getZ(t) + nrm.getZ(t + 1) + nrm.getZ(t + 2)) / 3;
    let box;
    if (slot === "upper" || isCalfOnly) {
      box = uvLayout.complement;
    } else {
      box = nzAvg >= -0.02 ? uvLayout.front : uvLayout.back;
    }

    for (let k = 0; k < 3; k++) {
      const vi = t + k;
      let x = pos.getX(vi);
      let y = pos.getY(vi);
      let z = pos.getZ(vi);

      if (isCalfOnly) {
        const legCx = x >= 0 ? 0.145 : -0.145;
        const legCz = -0.012;
        x = legCx + (x - legCx) * 0.76;
        z = legCz + (z - legCz) * 0.76;
      } else if (slot === "upper" && untuckedUpper && y > yHemUpper - 0.025) {
        const tuckT = clamp01((y - (yHemUpper - 0.025)) / 0.06);
        const shrink = 1.0 - 0.12 * tuckT;
        x *= shrink;
        z = 0.036 + (z - 0.036) * shrink;
      }

      outPos.push(x, y, z);

      let uLoc;
      let vLoc;
      if (isCalfOnly) {
        const legCx = x >= 0 ? 0.145 : -0.145;
        uLoc = clamp01(0.5 + (x - legCx) / 0.11);
        vLoc = clamp01((cutoffY - y) / Math.max(0.08, cutoffY - 0.112));
      } else if (slot === "upper") {
        const legCenter = x >= 0 ? 0.11 : -0.11;
        uLoc = clamp01(0.5 + (x - legCenter) / 0.22);
        vLoc = clamp01((1.14 - y) / (1.14 - 0.112));
      } else {
        uLoc = clamp01(0.5 + x / (2 * 0.205));
        vLoc = clamp01((1.155 - y) / (1.155 - 0.112));
      }

      const [uAtlas, vAtlas] = mapIntoBox(box, uLoc, vLoc);
      outUv.push(uAtlas, vAtlas);

      for (let c = 0; c < 4; c++) {
        outSkIdx.push(skIdx.getComponent(vi, c));
        outSkW.push(skW.getComponent(vi, c));
      }
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(outPos, 3));
  geo.setAttribute("uv", new THREE.Float32BufferAttribute(outUv, 2));
  geo.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(outSkIdx, 4));
  geo.setAttribute("skinWeight", new THREE.Float32BufferAttribute(outSkW, 4));
  geo.computeVertexNormals();
  return geo;
}
