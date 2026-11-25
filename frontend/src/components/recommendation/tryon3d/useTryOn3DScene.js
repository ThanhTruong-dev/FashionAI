import { useCallback, useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import {
  buildArmFitData,
  buildBareArmGeometry,
  buildMappedTopGeometry,
  sleeveLengthRatio,
} from "../tryOn3DArmGeometry";
import {
  BODY_SHAPE_OPTIONS,
  DEFAULT_UV_LAYOUT,
  buildMappedBottomGeometry,
  buildRiggedDrapeGeometry,
  buildWhiteSneakerMaterial,
  clamp01,
  loadBase64Texture,
  measureBodyEnvelope,
} from "./tryOn3DGeometry";

export function useTryOn3DScene({
  isOpen,
  bodyShape,
  autoRotate,
  setAutoRotate,
  setActiveAngle,
  tryOn3DData,
  onError,
}) {
  const [loadingGlb, setLoadingGlb] = useState(false);
  const canvasWrapRef = useRef(null);
  const threeStateRef = useRef(null);
  const autoRotateRef = useRef(autoRotate);
  const bodyShapeRef = useRef(bodyShape);
  const onErrorRef = useRef(onError);

  useEffect(() => {
    onErrorRef.current = onError;
  }, [onError]);

  useEffect(() => {
    bodyShapeRef.current = bodyShape;
  }, [bodyShape]);

  useEffect(() => {
    autoRotateRef.current = autoRotate;
    if (threeStateRef.current?.controls) {
      threeStateRef.current.controls.autoRotate = autoRotate;
    }
  }, [autoRotate]);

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

  const snapCameraToAngle = useCallback(
    (deg) => {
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
      st.camera.position.set(Math.sin(rad) * radius, camY, Math.cos(rad) * radius);
      st.camera.lookAt(0, targetY, 0);
      st.controls.update();
      if (st.renderer && st.scene) {
        st.renderer.render(st.scene, st.camera);
      }
    },
    [setActiveAngle, setAutoRotate],
  );

  // Dựng cảnh Studio 3D WebGL + tải nhân vật hoạt hình Ready Player Me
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

    // oxlint-disable-next-line react/set-state-in-effect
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

          const emptyGeo = new THREE.BufferGeometry();
          const drapeMesh = new THREE.SkinnedMesh(emptyGeo, topMesh.material.clone());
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
        applyBodyShapeMorphToRig(bodyShapeRef.current);
      },
      undefined,
      (err) => {
        if (!disposed) {
          setLoadingGlb(false);
          onErrorRef.current?.(`Không thể tải mô hình nhân vật 3D: ${err?.message || "Lỗi GLB"}`);
        }
      },
    );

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
  }, [isOpen, applyBodyShapeMorphToRig, snapCameraToAngle]);

  // Áp dụng bản đồ chất liệu PBR 360° + Normal Map 3D lên nhân vật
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
          onErrorRef.current?.(`Lỗi ánh xạ chất liệu 3D: ${texErr?.message || "Không xác định"}`);
        }
      }
    }

    applyGarmentToAvatar();
    return () => {
      cancelled = true;
    };
  }, [tryOn3DData, loadingGlb, bodyShape, applyBodyShapeMorphToRig]);

  const captureSnapshot = useCallback((filename) => {
    const st = threeStateRef.current;
    if (!st?.renderer) return;
    st.renderer.render(st.scene, st.camera);
    const dataUrl = st.renderer.domElement.toDataURL("image/png");
    const link = document.createElement("a");
    link.href = dataUrl;
    link.download = filename;
    link.click();
  }, []);

  return {
    canvasWrapRef,
    loadingGlb,
    snapCameraToAngle,
    captureSnapshot,
  };
}
