import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Box,
  Camera,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Shirt,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { buildArmFitData, buildBareArmGeometry, buildMappedTopGeometry, sleeveLengthRatio, smoothCoincidentNormals } from "./tryOn3DArmGeometry";
import Badge from "../common/Badge";
import Button from "../common/Button";
import { generateTryOn3D } from "../../services/tryOn3DService";

const CATEGORY_OPTIONS = [
  { value: "auto", label: "Tự động theo sản phẩm" },
  { value: "upper", label: "Áo (Phối kèm quần jeans 3D)" },
  { value: "dress", label: "Đầm liền / Váy dài toàn thân" },
  { value: "lower", label: "Quần / Chân váy (Phối áo trắng)" },
];

const BODY_SHAPE_OPTIONS = [
  { value: "hourglass", label: "Đồng hồ cát", scales: { shoulder_x: 1.02, bust_z: 1.05, waist_xz: 0.91, hip_x: 1.05, hip_z: 1.04 } },
  { value: "rectangle", label: "Chữ nhật", scales: { shoulder_x: 1.0, bust_z: 0.97, waist_xz: 1.02, hip_x: 0.98, hip_z: 0.98 } },
  { value: "pear", label: "Quả lê", scales: { shoulder_x: 0.95, bust_z: 0.96, waist_xz: 0.94, hip_x: 1.1, hip_z: 1.07 } },
  { value: "apple", label: "Quả táo", scales: { shoulder_x: 1.03, bust_z: 1.07, waist_xz: 1.09, hip_x: 1.01, hip_z: 1.02 } },
  { value: "inverted_triangle", label: "Tam giác ngược", scales: { shoulder_x: 1.09, bust_z: 1.03, waist_xz: 0.97, hip_x: 0.94, hip_z: 0.95 } },
];

const CAMERA_ANGLES = [
  { deg: 0, label: "Mặt trước (0°)" },
  { deg: 45, label: "Góc nghiêng (45°)" },
  { deg: 90, label: "Mặt bên (90°)" },
  { deg: 180, label: "Mặt sau (180°)" },
];

const SLOT_LABELS = {
  upper: "Áo 3D · Phối Jeans xanh",
  lower: "Quần/Chân váy 3D",
  dress: "Đầm liền 3D 360°",
};

const DEFAULT_UV_LAYOUT = {
  front: [0.02344, 0.02344, 0.47656, 0.47656],
  back: [0.52344, 0.02344, 0.97656, 0.47656],
  sleeve: [0.02344, 0.52344, 0.47656, 0.97656],
  complement: [0.52344, 0.52344, 0.97656, 0.97656],
};

const tryOn3DSessionCache = new Map();
const garmentBlobIds = new WeakMap();
let nextGarmentBlobId = 1;

function garmentSourceKey(source) {
  if (!(source instanceof Blob)) return String(source || "");
  if (!garmentBlobIds.has(source)) garmentBlobIds.set(source, nextGarmentBlobId++);
  return `blob:${garmentBlobIds.get(source)}`;
}

function tryOn3DCacheKey(source, category, bodyShape, garmentName) {
  return JSON.stringify(["sleeve-fit-v2", garmentSourceKey(source), category, bodyShape, garmentName]);
}


function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function mapIntoBox(box, uLocal, vLocal) {
  const [u0, v0, u1, v1] = box;
  return [
    u0 + clamp01(uLocal) * (u1 - u0),
    v0 + clamp01(vLocal) * (v1 - v0),
  ];
}

function loadBase64Texture(base64Png, isColor = true) {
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
function buildWhiteSneakerMaterial(origMat) {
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
function measureBodyEnvelope(topGeo, bottomGeo) {
  const BINS = 48;
  const Y_SLICES = [1.165, 1.09, 1.02, 0.96, 0.90];
  const table = Y_SLICES.map(() => new Float32Array(BINS).fill(0.088));
  const cz = 0.036;

  // Lát cắt đầu tiên (y=1.165) đo trực tiếp từ thân áo Wolf3D_Outfit_Top (loại bỏ đỉnh tay áo |x|>0.15)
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

  // Các lát cắt hông & đùi trên (y=1.09..0.90) đo từ Wolf3D_Outfit_Bottom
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

function sampleEnvelopeRadius(env, y, theta) {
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
function buildRiggedDrapeGeometry({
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

    // Độ xòe chữ A mềm mại + xếp tầng nhẹ cho đầm midi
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

      // Thu nhẹ chiều trước-sau (Z) ở phần tà dưới để tà váy có dáng oval thanh thoát thay vì ống tròn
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
      // Khớp 100% trọng số xương Spine tại eo (y=1.165 -> wSpine=1.0) để không bao giờ gãy bậc eo khi morph dáng!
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

  // Xuất tam giác non-indexed để mỗi mặt nằm gọn 100% trong Q0 (Front) hoặc Q1 (Back) — không bao giờ rách UV!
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
 * Ánh xạ UV lên Wolf3D_Outfit_Bottom:
 * - Khi mặc Áo ("upper"): biến thành Quần Jeans xanh 3D (Q3) từ eo xuống cổ chân.
 * - Khi mặc Đầm ("dress") hoặc Chân váy: chỉ giữ phần bắp chân & cổ chân dưới gấu váy,
 *   làm thon bắp chân tự nhiên và ánh xạ màu da chân + tất cổ thấp (Q3).
 * - Khi mặc Quần ("lower"): ánh xạ trực tiếp mặt trước (Q0) & mặt sau (Q1) của quần sản phẩm.
 */
function buildMappedBottomGeometry({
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
  // Khi mặc áo thả ngoài (Daniela / Kiara top), ẩn phần cạp quần nằm khuất bên dưới thân áo để không bao giờ lộ viền xanh!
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
        // Làm thon ống quần thành bắp chân & cổ chân thanh mảnh tự nhiên
        const legCx = x >= 0 ? 0.145 : -0.145;
        const legCz = -0.012;
        x = legCx + (x - legCx) * 0.76;
        z = legCz + (z - legCz) * 0.76;
      } else if (slot === "upper" && untuckedUpper && y > yHemUpper - 0.025) {
        // Thu nhẹ mép trên của quần jeans nằm dưới gấu áo thả ngoài để ôm gọn vào trong tà áo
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
        // Mỗi ống quần jeans lấy nửa dải denim để vân chỉ sườn & wash đùi cân xứng hai chân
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

export default function TryOn3DModal({
  isOpen,
  onClose,
  outfit,
  initialBodyShape = "hourglass",
}) {
  const normalizedInitShape = useMemo(() => {
    const key = (initialBodyShape || "hourglass").toLowerCase().trim();
    return BODY_SHAPE_OPTIONS.some((o) => o.value === key) ? key : "hourglass";
  }, [initialBodyShape]);

  const [customGarmentFile, setCustomGarmentFile] = useState(null);
  const [category, setCategory] = useState("auto");
  const [bodyShape, setBodyShape] = useState(normalizedInitShape);
  const [autoRotate, setAutoRotate] = useState(false);
  const [activeAngle, setActiveAngle] = useState(0);
  const [loadingAi, setLoadingAi] = useState(false);
  const [loadingGlb, setLoadingGlb] = useState(false);
  const [error, setError] = useState("");
  const [tryOn3DData, setTryOn3DData] = useState(null);

  const canvasWrapRef = useRef(null);
  const garmentInputRef = useRef(null);
  const threeStateRef = useRef(null);
  const autoRotateRef = useRef(autoRotate);
  const requestControllerRef = useRef(null);
  const requestIdRef = useRef(0);

  const invalidateRequest = useCallback(() => {
    requestIdRef.current += 1;
    requestControllerRef.current?.abort();
    requestControllerRef.current = null;
  }, []);

  useEffect(() => () => invalidateRequest(), [invalidateRequest]);

  useEffect(() => {
    autoRotateRef.current = autoRotate;
    if (threeStateRef.current?.controls) {
      threeStateRef.current.controls.autoRotate = autoRotate;
    }
  }, [autoRotate]);

  useEffect(() => {
    setBodyShape(normalizedInitShape);
  }, [normalizedInitShape]);

  const customGarmentPreviewUrl = useMemo(() => {
    if (!(customGarmentFile instanceof Blob)) return null;
    return URL.createObjectURL(customGarmentFile);
  }, [customGarmentFile]);

  useEffect(() => {
    return () => {
      if (customGarmentPreviewUrl) URL.revokeObjectURL(customGarmentPreviewUrl);
    };
  }, [customGarmentPreviewUrl]);

  const garmentSourceUrl =
    outfit?.image ||
    outfit?.image_url ||
    outfit?.items?.[0]?.imageUrl ||
    outfit?.items?.[0]?.image_url ||
    null;

  const garmentDisplayUrl = customGarmentPreviewUrl || garmentSourceUrl;

  const garmentHintName = [
    outfit?.title,
    outfit?.category,
    outfit?.items?.[0]?.name,
    outfit?.items?.[0]?.category,
  ]
    .filter(Boolean)
    .join(" ");

  const applyBodyShapeMorphToRig = useCallback((shapeKey) => {
    const st = threeStateRef.current;
    if (!st?.bones) return;
    const found =
      BODY_SHAPE_OPTIONS.find((o) => o.value === shapeKey) || BODY_SHAPE_OPTIONS[0];
    const sc = found.scales;
    const { bones, baseScales } = st;

    const setScale = (name, sx, sy, sz) => {
      const b = bones[name];
      const base = baseScales[name];
      if (!b || !base) return;
      b.scale.set(base.x * sx, base.y * sy, base.z * sz);
    };

    // Tinh chỉnh tỷ lệ xương sống & hông nhẹ nhàng, giữ nguyên kích thước đầu/bàn tay
    setScale("Spine", sc.waist_xz, 1.0, sc.waist_xz);
    setScale("Spine1", (sc.waist_xz + 1.0) * 0.5, 1.0, sc.bust_z);
    setScale("Spine2", sc.shoulder_x, 1.0, sc.bust_z);
    if (bones.Head && baseScales.Head) {
      bones.Head.scale.set(
        baseScales.Head.x / sc.shoulder_x,
        baseScales.Head.y,
        baseScales.Head.z / sc.bust_z,
      );
    }
    setScale("LeftUpLeg", sc.hip_x, 1.0, sc.hip_z);
    setScale("RightUpLeg", sc.hip_x, 1.0, sc.hip_z);
  }, []);

  useEffect(() => {
    applyBodyShapeMorphToRig(bodyShape);
  }, [bodyShape, applyBodyShapeMorphToRig]);

  const snapCameraToAngle = useCallback((deg) => {
    const st = threeStateRef.current;
    if (!st?.camera || !st?.controls) return;
    setAutoRotate(false);
    setActiveAngle(deg);
    const rad = (deg * Math.PI) / 180;
    const radius = 3.18;
    const targetY = 0.91;
    const camY = 1.00;
    st.controls.autoRotate = false;
    st.controls.target.set(0, targetY, 0);
    st.camera.position.set(
      Math.sin(rad) * radius,
      camY,
      Math.cos(rad) * radius,
    );
    st.camera.lookAt(0, targetY, 0);
    st.controls.update();
    if (st.renderer && st.scene) {
      st.renderer.render(st.scene, st.camera);
    }
  }, []);

  // Dựng cảnh Studio 3D WebGL + tải nhân vật hoạt hình Ready Player Me có sẵn
  useEffect(() => {
    if (!isOpen) return undefined;
    const container = canvasWrapRef.current;
    if (!container) return undefined;

    let disposed = false;
    let animFrameId = 0;

    const width = Math.max(320, container.clientWidth || 560);
    const height = Math.max(420, container.clientHeight || 540);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#f6f4f7");

    const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 30);
    camera.position.set(0, 1.00, 3.18);

    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      preserveDrawingBuffer: true,
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;

    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 0.91, 0);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.enablePan = false;
    controls.minDistance = 1.65;
    controls.maxDistance = 4.2;
    controls.minPolarAngle = Math.PI * 0.18;
    controls.maxPolarAngle = Math.PI * 0.56;
    controls.autoRotate = autoRotateRef.current;
    controls.autoRotateSpeed = 2.2;
    controls.update();

    // Hệ thống ánh sáng Studio thời trang 4 điểm (sáng rõ cả mặt trước 0°, mặt bên 90° & mặt sau 180°)
    const hemiLight = new THREE.HemisphereLight(0xffffff, 0xede6ec, 1.35);
    hemiLight.position.set(0, 3.2, 0);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfffbf7, 1.45);
    keyLight.position.set(1.7, 2.7, 2.5);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 0.5;
    keyLight.shadow.camera.far = 8.0;
    keyLight.shadow.bias = -0.0005;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xf0f5ff, 0.92);
    fillLight.position.set(-2.1, 1.9, 1.5);
    scene.add(fillLight);

    const backLight = new THREE.DirectionalLight(0xfff4f8, 1.18);
    backLight.position.set(0.15, 2.3, -2.6);
    scene.add(backLight);

    // Bục đứng Studio thời trang (Pedestal tròn + viền ánh kim nhẹ)
    const pedestalGroup = new THREE.Group();
    const topDisc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.56, 0.6, 0.036, 64),
      new THREE.MeshStandardMaterial({
        color: "#ffffff",
        roughness: 0.45,
        metalness: 0.05,
      }),
    );
    topDisc.position.y = -0.018;
    topDisc.receiveShadow = true;
    pedestalGroup.add(topDisc);

    const rimRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.58, 0.007, 16, 72),
      new THREE.MeshStandardMaterial({
        color: "#d9b8c8",
        roughness: 0.35,
        metalness: 0.45,
      }),
    );
    rimRing.rotation.x = Math.PI / 2;
    rimRing.position.y = -0.002;
    pedestalGroup.add(rimRing);
    scene.add(pedestalGroup);

    const stateObj = {
      scene,
      camera,
      renderer,
      controls,
      avatarRoot: null,
      topMesh: null,
      bottomMesh: null,
      drapeMesh: null,
      bareArmMesh: null,
      armFits: [],
      origTopGeo: null,
      origBottomGeo: null,
      bodyEnvelope: null,
      boneIdxMap: {},
      bones: {},
      baseScales: {},
      baseArmRot: {},
      activeTextures: [],
      ready: false,
    };
    threeStateRef.current = stateObj;

    setLoadingGlb(true);
    const loader = new GLTFLoader();
    loader.load(
      "/models/stylized_female_avatar.glb",
      (gltf) => {
        if (disposed) return;
        const root = gltf.scene;
        root.position.set(0, 0, 0);

        let topMesh = null;
        let bottomMesh = null;
        let bodyMesh = null;

        root.traverse((obj) => {
          if (obj.isBone) {
            stateObj.bones[obj.name] = obj;
            stateObj.baseScales[obj.name] = obj.scale.clone();
          }
          if (obj.isMesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            obj.frustumCulled = false;
            if (obj.name === "Wolf3D_Outfit_Top") {
              topMesh = obj;
            } else if (obj.name === "Wolf3D_Body") {
              bodyMesh = obj;
            } else if (obj.name === "Wolf3D_Outfit_Bottom") {
              bottomMesh = obj;
            } else if (obj.name === "Wolf3D_Outfit_Footwear") {
              obj.material = buildWhiteSneakerMaterial(obj.material);
            } else if (obj.name === "Wolf3D_Hair" && obj.material) {
              obj.material = obj.material.clone();
              obj.material.roughness = 0.62;
            }
          }
        });

        // Giữ nguyên tư thế đứng cân đối nguyên bản của khung xương Ready Player Me
        for (const bName of ["LeftArm", "RightArm", "LeftForeArm", "RightForeArm"]) {
          const b = stateObj.bones[bName];
          if (b) {
            stateObj.baseArmRot[bName] = b.rotation.clone();
          }
        }

        if (topMesh && bottomMesh) {
          stateObj.topMesh = topMesh;
          stateObj.bottomMesh = bottomMesh;
          stateObj.origTopGeo = topMesh.geometry.clone();
          stateObj.origBottomGeo = bottomMesh.geometry.clone();
          stateObj.bodyEnvelope = measureBodyEnvelope(
            stateObj.origTopGeo,
            stateObj.origBottomGeo,
          );

          if (topMesh.skeleton?.bones) {
            topMesh.skeleton.bones.forEach((b, idx) => {
              stateObj.boneIdxMap[b.name] = idx;
            });
          }

          if (bodyMesh) {
            stateObj.armFits = buildArmFitData(topMesh, bodyMesh);
            const armMaterial = bodyMesh.material.clone();
            const bareArmMesh = new THREE.SkinnedMesh(new THREE.BufferGeometry(), armMaterial);
            bareArmMesh.name = "FashionAI_Bare_Arms";
            bareArmMesh.castShadow = true;
            bareArmMesh.receiveShadow = true;
            bareArmMesh.frustumCulled = false;
            bareArmMesh.visible = false;
            bareArmMesh.position.copy(topMesh.position);
            bareArmMesh.quaternion.copy(topMesh.quaternion);
            bareArmMesh.scale.copy(topMesh.scale);
            topMesh.parent.add(bareArmMesh);
            bareArmMesh.bind(topMesh.skeleton, topMesh.bindMatrix);
            stateObj.bareArmMesh = bareArmMesh;
          }

          // Tạo sẵn SkinnedMesh tà áo peplum / chân váy đầm gắn chung bộ xương chính của nhân vật
          const emptyGeo = new THREE.BufferGeometry();
          const drapeMesh = new THREE.SkinnedMesh(
            emptyGeo,
            topMesh.material.clone(),
          );
          drapeMesh.name = "FashionAI_Rigged_Drape";
          drapeMesh.castShadow = true;
          drapeMesh.receiveShadow = true;
          drapeMesh.frustumCulled = false;
          drapeMesh.visible = false;
          topMesh.parent.add(drapeMesh);
          drapeMesh.bind(topMesh.skeleton, topMesh.bindMatrix);
          stateObj.drapeMesh = drapeMesh;
        }

        scene.add(root);
        stateObj.avatarRoot = root;
        stateObj.ready = true;
        setLoadingGlb(false);
        applyBodyShapeMorphToRig(bodyShape);
      },
      undefined,
      (err) => {
        if (!disposed) {
          setLoadingGlb(false);
          setError(`Không thể tải mô hình nhân vật 3D: ${err?.message || "Lỗi GLB"}`);
        }
      },
    );

    // Cho phép kiểm thử tự động xoay góc chính xác qua hook window.__tryOn3DViewer
    window.__tryOn3DViewer = {
      setAngle: (deg) => snapCameraToAngle(deg),
      isReady: () => Boolean(stateObj.ready && stateObj.drapeMesh),
      getAppliedCount: () => stateObj.appliedCount || 0,
      getLastSlot: () => stateObj.lastAppliedSlot || "",
      getStructuralParams: () => stateObj.lastStructuralParams || null,
    };

    const startMs = performance.now();
    const animate = () => {
      if (disposed) return;
      animFrameId = requestAnimationFrame(animate);
      const t = (performance.now() - startMs) * 0.001;

      // Chuyển động nhịp thở nhẹ nhàng để nhân vật hoạt hình sống động
      if (stateObj.bones.Spine1 && stateObj.bones.Head) {
        stateObj.bones.Spine1.rotation.x = Math.sin(t * 1.7) * 0.012;
        stateObj.bones.Head.rotation.y = Math.sin(t * 0.85) * 0.025;
      }

      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    const handleResize = () => {
      if (!container || disposed) return;
      const nw = Math.max(300, container.clientWidth);
      const nh = Math.max(380, container.clientHeight);
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      disposed = true;
      cancelAnimationFrame(animFrameId);
      window.removeEventListener("resize", handleResize);
      if (window.__tryOn3DViewer) {
        delete window.__tryOn3DViewer;
      }
      stateObj.activeTextures.forEach((tex) => tex.dispose());
      controls.dispose();
      renderer.dispose();
      threeStateRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  // Áp dụng bản đồ chất liệu PBR 360° + Normal Map 3D lên nhân vật ngay khi cả GLB & AI đều sẵn sàng
  useEffect(() => {
    let cancelled = false;
    async function applyGarmentToAvatar() {
      const st = threeStateRef.current;
      if (!st?.ready || !tryOn3DData?.texture_atlas_base64) return;

      try {
        const [colorTex, normalTex] = await Promise.all([
          loadBase64Texture(tryOn3DData.texture_atlas_base64, true),
          loadBase64Texture(tryOn3DData.normal_map_base64, false),
        ]);
        if (cancelled) {
          colorTex.dispose();
          normalTex.dispose();
          return;
        }

        st.activeTextures.forEach((old) => old.dispose());
        st.activeTextures = [colorTex, normalTex];

        const slot = tryOn3DData.category_used || "upper";
        const params = tryOn3DData.structural_params || {};
        const uvLayout = tryOn3DData.uv_layout || DEFAULT_UV_LAYOUT;
        const roughness = Number(params.fabric_roughness ?? 0.7);
        const normalScaleVal = Number(params.normal_strength ?? 1.0) * 0.72;
        const lowerIsSkirt = Boolean(params.lower_is_skirt);

        const garmentMat = new THREE.MeshStandardMaterial({
          map: colorTex,
          normalMap: normalTex,
          normalScale: new THREE.Vector2(normalScaleVal, normalScaleVal),
          roughness,
          metalness: 0.03,
          side: THREE.DoubleSide,
        });

        const lengthRatio = Number(params.length_ratio ?? 0.56);
        const yHemUpper =
          params.hem_style === "cropped_top"
            ? 1.05
            : params.hem_style === "waist_ruffle"
              ? 1.00
              : 0.92;
        const dressHemY =
          slot === "dress"
            ? lengthRatio >= 0.85
              ? 0.21
              : lengthRatio <= 0.62
                ? 0.52
                : 0.30
            : lowerIsSkirt
              ? lengthRatio >= 0.68
                ? 0.34
                : 0.54
              : 0.30;

        // 1. Cập nhật áo thân trên + tay áo (Wolf3D_Outfit_Top)
        const mappedTopGeo = buildMappedTopGeometry({
          origTopGeo: st.origTopGeo,
          boneIdxMap: st.boneIdxMap,
          armFits: st.armFits,
          slot,
          structuralParams: params,
          uvLayout,
          yHemUpper,
        });
        st.topMesh.geometry.dispose();
        st.topMesh.geometry = mappedTopGeo;
        st.topMesh.material = garmentMat;
        if (st.bareArmMesh) {
          st.bareArmMesh.geometry.dispose();
          st.bareArmMesh.geometry = buildBareArmGeometry(st.armFits, sleeveLengthRatio(params));
          st.bareArmMesh.visible = slot !== "lower" && sleeveLengthRatio(params) < 0.95;
        }

        // 2. Cập nhật tà áo thả ngoài (Peplum/Waist Ruffle) hoặc chân váy Đầm 3D xếp ly (Rigged Drape)
        const untuckedUpper = slot === "upper" && params.hem_style !== "cropped_top";
        if (slot === "dress") {
          const vSplitDress = clamp01(Number(params.waist_v ?? 0.38));
          const skirtGeo = buildRiggedDrapeGeometry({
            env: st.bodyEnvelope,
            boneIdxMap: st.boneIdxMap,
            yTop: 1.165,
            yHem: dressHemY,
            vTopFrac: vSplitDress,
            vBotFrac: 0.992,
            flareAmount: 0.108,
            pleatDepth: 0.0055,
            pleatCount: 16,
            uvLayout,
          });
          st.drapeMesh.geometry.dispose();
          st.drapeMesh.geometry = skirtGeo;
          st.drapeMesh.material = garmentMat;
          st.drapeMesh.visible = true;
        } else if (untuckedUpper) {
          const vSplit = clamp01((1.518 - 1.165) / (1.518 - yHemUpper));
          const peplumGeo = buildRiggedDrapeGeometry({
            env: st.bodyEnvelope,
            boneIdxMap: st.boneIdxMap,
            yTop: 1.165,
            yHem: yHemUpper,
            vTopFrac: vSplit,
            vBotFrac: 0.992,
            flareAmount: params.hem_style === "peplum_blouse" ? 0.036 : 0.022,
            pleatDepth: params.hem_style === "peplum_blouse" ? 0.0032 : 0.0018,
            pleatCount: 14,
            uvLayout,
          });
          st.drapeMesh.geometry.dispose();
          st.drapeMesh.geometry = peplumGeo;
          st.drapeMesh.material = garmentMat;
          st.drapeMesh.visible = true;
        } else if (slot === "lower" && lowerIsSkirt) {
          const lowerSkirtGeo = buildRiggedDrapeGeometry({
            env: st.bodyEnvelope,
            boneIdxMap: st.boneIdxMap,
            yTop: 1.162,
            yHem: dressHemY,
            vTopFrac: 0.02,
            vBotFrac: 0.99,
            flareAmount: 0.098,
            pleatDepth: 0.005,
            pleatCount: 16,
            uvLayout,
          });
          st.drapeMesh.geometry.dispose();
          st.drapeMesh.geometry = lowerSkirtGeo;
          st.drapeMesh.material = garmentMat;
          st.drapeMesh.visible = true;
        } else {
          st.drapeMesh.visible = false;
        }

        // 3. Cập nhật thân dưới (Quần Jeans xanh 3D cho "upper", Bắp chân trần + tất cho "dress", hoặc Quần sản phẩm cho "lower")
        const mappedBotGeo = buildMappedBottomGeometry({
          origBottomGeo: st.origBottomGeo,
          slot,
          lowerIsSkirt,
          dressHemY,
          yHemUpper,
          untuckedUpper,
          uvLayout,
        });
        st.bottomMesh.geometry.dispose();
        st.bottomMesh.geometry = mappedBotGeo;
        st.bottomMesh.material = garmentMat.clone();
        if (slot === "dress" || (slot === "lower" && lowerIsSkirt)) {
          st.bottomMesh.material.roughness = 0.62;
          st.bottomMesh.material.normalScale = new THREE.Vector2(0.18, 0.18);
        }

        applyBodyShapeMorphToRig(bodyShape);
        st.lastAppliedSlot = slot;
        st.lastStructuralParams = { ...params, sleeve_length_ratio: sleeveLengthRatio(params) };
        st.appliedCount = (st.appliedCount || 0) + 1;
        st.renderer.render(st.scene, st.camera);
      } catch (texErr) {
        if (!cancelled) {
          setError(`Lỗi ánh xạ chất liệu 3D: ${texErr?.message || "Không xác định"}`);
        }
      }
    }

    applyGarmentToAvatar();
    return () => {
      cancelled = true;
    };
  }, [tryOn3DData, loadingGlb, bodyShape, applyBodyShapeMorphToRig]);

  const runTryOn3D = useCallback(
    async (selectedGarment = customGarmentFile, selectedCat = category, selectedShape = bodyShape) => {
      if (!(selectedGarment instanceof Blob) && !garmentSourceUrl) {
        setError("Sản phẩm chưa có ảnh catalog. Bạn hãy tải ảnh trang phục lên để mặc thử 3D.");
        return;
      }

      setLoadingAi(true);
      setError("");
      invalidateRequest();
      const requestId = requestIdRef.current;
      const controller = new AbortController();
      requestControllerRef.current = controller;
      try {
        const res = await generateTryOn3D({
          garmentImage: selectedGarment,
          garmentImageUrl: selectedGarment ? null : garmentSourceUrl,
          category: selectedCat,
          garmentName: garmentHintName,
          bodyShape: selectedShape,
          signal: controller.signal,
        });
        if (controller.signal.aborted || requestId !== requestIdRef.current) return;
        setTryOn3DData(res);
        tryOn3DSessionCache.set(tryOn3DCacheKey(selectedGarment || garmentSourceUrl, selectedCat, selectedShape, garmentHintName), res);
        while (tryOn3DSessionCache.size > 8) tryOn3DSessionCache.delete(tryOn3DSessionCache.keys().next().value);
      } catch (err) {
        if (controller.signal.aborted || requestId !== requestIdRef.current) return;
        setError(err.message || "Không thể tạo mô hình mặc thử 3D 360°.");
      } finally {
        if (requestId === requestIdRef.current) {
          requestControllerRef.current = null;
          setLoadingAi(false);
        }
      }
    },
    [bodyShape, category, customGarmentFile, garmentHintName, garmentSourceUrl, invalidateRequest],
  );

  useEffect(() => {
    if (!isOpen) {
      invalidateRequest();
      setError("");
      setLoadingAi(false);
      setTryOn3DData(null);
      setCustomGarmentFile(null);
      setCategory("auto");
      setActiveAngle(0);
      setAutoRotate(false);
    }
  }, [isOpen, invalidateRequest]);

  useEffect(() => {
    invalidateRequest();
    setTryOn3DData(null);
    setLoadingAi(false);
    setError("");
    if (!isOpen || (!customGarmentFile && !garmentSourceUrl)) return;
    const cacheKey = tryOn3DCacheKey(customGarmentFile || garmentSourceUrl, category, bodyShape, garmentHintName);
    const cached = tryOn3DSessionCache.get(cacheKey);
    if (cached) {
      setTryOn3DData(cached);
    } else {
      runTryOn3D(customGarmentFile, category, bodyShape);
    }
    return () => invalidateRequest();
  }, [isOpen, customGarmentFile, garmentSourceUrl, category, bodyShape, garmentHintName, runTryOn3D, invalidateRequest]);

  if (!isOpen || !outfit) return null;

  function handleGarmentUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    invalidateRequest();
    setCustomGarmentFile(file);
    setTryOn3DData(null);
    e.target.value = "";
  }

  function handleDownloadSnapshot() {
    const renderer = threeStateRef.current?.renderer;
    if (!renderer) return;
    const st = threeStateRef.current;
    st.renderer.render(st.scene, st.camera);
    const dataUrl = renderer.domElement.toDataURL("image/png");
    const link = document.createElement("a");
    link.href = dataUrl;
    link.download = `fashionai-tryon-3d-${outfit.rank || 1}-${activeAngle}deg.png`;
    link.click();
  }

  const isBusy = loadingAi || loadingGlb;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 backdrop-blur-xs sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tryon-3d-title"
    >
      <div className="max-h-[94vh] w-full max-w-6xl overflow-y-auto rounded-2xl border border-line bg-white p-4 shadow-xl sm:p-6">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line pb-3.5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="primary" className="bg-primary/10 text-primary">
                <Box size={13} className="mr-1 inline" />
                Mặc thử 3D Nhân vật Hoạt hình · Xoay 360°
              </Badge>
              {tryOn3DData?.category_used && (
                <Badge className="border-emerald-200 bg-emerald-50 text-xs text-emerald-700">
                  {SLOT_LABELS[tryOn3DData.category_used] || tryOn3DData.category_used}
                </Badge>
              )}
              {tryOn3DData?.inference_ms != null && (
                <span className="text-xs text-muted">
                  ⚡ {(tryOn3DData.inference_ms / 1000).toFixed(2)}s · {tryOn3DData.model_version}
                </span>
              )}
            </div>
            <h2 id="tryon-3d-title" className="mt-1.5 text-xl font-bold text-ink">
              Phòng thử đồ 3D 360°: {outfit.title}
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => { invalidateRequest(); onClose(); }}
              className="rounded-lg p-1.5 text-muted transition hover:bg-neutral-100 hover:text-ink"
              aria-label="Đóng phòng thử đồ 3D"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Thanh công cụ Loại trang phục & Dáng người 3D */}
        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-neutral-50 p-3">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5">
              <label htmlFor="tryon-3d-cat" className="text-xs font-semibold text-ink">
                Kiểu đồ:
              </label>
              <select
                id="tryon-3d-cat"
                value={category}
                onChange={(e) => {
                  const next = e.target.value;
                  invalidateRequest();
                  setCategory(next);
                }}
                disabled={isBusy}
                className="rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink focus:border-primary focus:outline-none"
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-wrap items-center gap-1">
              <span className="mr-1 text-xs font-semibold text-ink">Dáng nhân vật:</span>
              {BODY_SHAPE_OPTIONS.map((sh) => (
                <button
                  key={sh.value}
                  type="button"
                  onClick={() => { if (sh.value !== bodyShape) { invalidateRequest(); setBodyShape(sh.value); } }}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition ${
                    bodyShape === sh.value
                      ? "bg-primary text-white shadow-xs"
                      : "border border-line bg-white text-muted hover:border-primary hover:text-ink"
                  }`}
                >
                  {sh.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={garmentInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={handleGarmentUpload}
            />
            <Button
              variant="outline"
              size="sm"
              icon={<Upload size={14} />}
              onClick={() => garmentInputRef.current?.click()}
              disabled={isBusy}
            >
              Đổi ảnh trang phục
            </Button>
            <Button
              size="sm"
              icon={<RefreshCw size={14} />}
              loading={loadingAi}
              onClick={() => runTryOn3D(customGarmentFile, category, bodyShape)}
            >
              Ánh xạ 3D lại
            </Button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800"
          >
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        {/* Bố cục chính: Cột trái Sản phẩm & Thông số AI -> Cột phải Sân khấu 3D WebGL xoay 360° */}
        <div className="mt-4 grid gap-4 lg:grid-cols-[290px_1fr]">
          {/* Cột trái: Ảnh sản phẩm & Phân tích cấu trúc 3D */}
          <div className="flex flex-col justify-between rounded-xl border border-line bg-neutral-50/70 p-3.5">
            <div>
              <span className="mb-2 block text-xs font-semibold text-muted">
                Trang phục gốc từ Catalog
              </span>
              {garmentDisplayUrl ? (
                <img
                  src={garmentDisplayUrl}
                  alt={outfit.title}
                  className="aspect-3/4 w-full rounded-lg border border-line bg-white object-contain p-1"
                />
              ) : (
                <button
                  type="button"
                  onClick={() => garmentInputRef.current?.click()}
                  className="grid aspect-3/4 w-full place-items-center rounded-lg border-2 border-dashed border-line bg-white p-4 text-center text-xs text-muted hover:border-primary"
                >
                  <div>
                    <Shirt size={28} className="mx-auto mb-2 text-muted" />
                    <p>Chưa có ảnh sản phẩm. Bấm để tải ảnh áo/đầm.</p>
                  </div>
                </button>
              )}

              {tryOn3DData?.structural_params && (
                <div className="mt-3 space-y-1.5 rounded-lg border border-line bg-white p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-primary">
                    <Sparkles size={13} />
                    <span>Thông số khớp 3D tự động</span>
                  </div>
                  <div className="flex justify-between text-muted">
                    <span>Cổ áo:</span>
                    <strong className="text-ink">
                      {tryOn3DData.structural_params.neckline_type === "v_neck"
                        ? "Cổ chữ V (V-Neck)"
                        : tryOn3DData.structural_params.neckline_type === "high"
                          ? "Cổ cao / Cổ thắt nơ"
                          : "Cổ tròn (Round)"}
                    </strong>
                  </div>
                  <div className="flex justify-between text-muted">
                    <span>Tay áo:</span>
                    <strong className="text-ink">
                      {tryOn3DData.structural_params.sleeve_type === "long"
                        ? "Tay dài (Long sleeve)"
                        : tryOn3DData.structural_params.sleeve_type === "three_quarter"
                          ? "Tay lỡ (3/4)"
                          : tryOn3DData.structural_params.sleeve_type === "short"
                            ? "Tay ngắn"
                            : "Sát nách"}
                    </strong>
                  </div>
                  {tryOn3DData.fashionnet_attributes?.pattern && (
                    <div className="flex justify-between text-muted">
                      <span>Họa tiết AI:</span>
                      <strong className="text-ink">
                        {tryOn3DData.fashionnet_attributes.pattern}
                      </strong>
                    </div>
                  )}
                  <div className="flex items-center justify-between pt-1 text-muted">
                    <span>Bảng màu vải:</span>
                    <span className="inline-flex items-center gap-1.5">
                      <span
                        className="inline-block h-3.5 w-3.5 rounded-full border border-black/15"
                        style={{ backgroundColor: tryOn3DData.dominant_color_hex }}
                        title={tryOn3DData.dominant_color_hex}
                      />
                      <span
                        className="inline-block h-3.5 w-3.5 rounded-full border border-black/15"
                        style={{ backgroundColor: tryOn3DData.secondary_color_hex }}
                        title={tryOn3DData.secondary_color_hex}
                      />
                    </span>
                  </div>
                </div>
              )}
            </div>

            <p className="mt-3 text-[11px] leading-relaxed text-muted">
              💡 Mẹo: Giữ chuột trái kéo ngang trên sân khấu 3D để xoay nhân vật đủ{" "}
              <strong>360°</strong>, lăn chuột để phóng to chi tiết ren &amp; nếp vải.
            </p>
          </div>

          {/* Cột phải: Khung WebGL 3D tương tác 360° */}
          <div className="relative flex flex-col rounded-xl border-2 border-primary/25 bg-[#f6f4f7] p-3">
            {/* Nút chọn nhanh 4 góc nhìn chuẩn + Tự động xoay */}
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {CAMERA_ANGLES.map((ang) => (
                  <button
                    key={ang.deg}
                    type="button"
                    onClick={() => snapCameraToAngle(ang.deg)}
                    className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                      !autoRotate && activeAngle === ang.deg
                        ? "bg-primary text-white shadow-xs"
                        : "border border-line bg-white/90 text-ink hover:border-primary"
                    }`}
                  >
                    {ang.label}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setAutoRotate((prev) => !prev)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                    autoRotate
                      ? "border-emerald-300 bg-emerald-600 text-white"
                      : "border-line bg-white text-ink hover:border-primary"
                  }`}
                >
                  {autoRotate ? <Pause size={13} /> : <Play size={13} />}
                  {autoRotate ? "Đang xoay 360°" : "Tự động xoay 360°"}
                </button>
                <button
                  type="button"
                  onClick={() => snapCameraToAngle(0)}
                  className="rounded-lg border border-line bg-white p-1.5 text-muted hover:border-primary hover:text-ink"
                  title="Đặt lại góc chính diện 0°"
                >
                  <RotateCcw size={14} />
                </button>
                <button
                  type="button"
                  onClick={handleDownloadSnapshot}
                  disabled={isBusy}
                  className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:border-primary"
                  title="Tải ảnh chụp 3D hiện tại"
                >
                  <Camera size={13} />
                  Chụp 3D
                </button>
              </div>
            </div>

            {/* Vùng dựng WebGL */}
            <div className="relative h-[500px] w-full overflow-hidden rounded-xl border border-black/5 bg-gradient-to-b from-[#faf8fb] to-[#ebe7ef] sm:h-[540px]">
              <div
                ref={canvasWrapRef}
                data-testid="tryon-3d-canvas-container"
                className="h-full w-full cursor-grab active:cursor-grabbing"
              />

              {isBusy && (
                <div className="absolute inset-0 flex items-center justify-center bg-white/72 backdrop-blur-[2px]">
                  <div className="rounded-2xl border border-line bg-white px-6 py-4 text-center shadow-md">
                    <div className="mx-auto mb-2.5 h-8 w-8 animate-spin rounded-full border-3 border-primary border-t-transparent" />
                    <p className="text-xs font-semibold text-ink">
                      {loadingGlb
                        ? "Đang tải mô hình nhân vật hoạt hình 3D Ready Player Me..."
                        : "Đang tách nền RMBG-1.4 & tạo chất liệu PBR 360° khớp cơ thể..."}
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
