import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

interface Props {
  className?: string;
}

function makeBrushedSteelTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#4d4d4a";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < canvas.height; y++) {
      const shade = 65 + Math.floor(Math.random() * 65);
      ctx.fillStyle = `rgb(${shade},${shade},${shade})`;
      ctx.fillRect(0, y, canvas.width, 1);
    }
    // Fine horizontal brushed streaks (wrapped seamlessly across width so zero vertical seam shows)
    for (let i = 0; i < 420; i++) {
      const y = Math.random() * canvas.height;
      const x = Math.random() * canvas.width;
      const w = 48 + Math.random() * 190;
      const alpha = 0.035 + Math.random() * 0.065;
      ctx.fillStyle = Math.random() > 0.5 ? `rgba(242,240,236,${alpha})` : `rgba(18,18,16,${alpha})`;
      ctx.fillRect(x, y, w, 1);
      if (x + w > canvas.width) {
        ctx.fillRect(0, y, x + w - canvas.width, 1);
      }
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 1);
  return tex;
}

function makeFoodTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    // Restrained, moody base brightness so the amber PointLight warms the food instead of washing it white
    const grad = ctx.createLinearGradient(0, 220, 512, 290);
    grad.addColorStop(0.0, "#BEB29D"); // muted warm rice ivory
    grad.addColorStop(0.45, "#A99374");
    grad.addColorStop(0.58, "#C27C2A"); // deep amber dal / sambar
    grad.addColorStop(1.0, "#7E4C16");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 512);

    // Subtle matte rice grain speckles on the left half
    for (let i = 0; i < 650; i++) {
      const x = Math.random() * 270;
      const y = Math.random() * 512;
      const r = 1.5 + Math.random() * 2.8;
      ctx.fillStyle =
        Math.random() > 0.4
          ? "rgba(214, 204, 186, 0.28)"
          : "rgba(128, 112, 88, 0.26)";
      ctx.beginPath();
      ctx.ellipse(x, y, r * 1.4, r * 0.7, Math.random() * Math.PI, 0, Math.PI * 2);
      ctx.fill();
    }

    // Subtle organic simmer swirls on the right half (dal/sambar)
    for (let i = 0; i < 180; i++) {
      const x = 230 + Math.random() * 282;
      const y = Math.random() * 512;
      const r = 3 + Math.random() * 14;
      ctx.fillStyle =
        Math.random() > 0.5
          ? "rgba(216, 146, 56, 0.14)"
          : "rgba(96, 52, 16, 0.18)";
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Soft radial recess shadow near bowl rim
    const vig = ctx.createRadialGradient(256, 256, 110, 256, 256, 258);
    vig.addColorStop(0, "rgba(0,0,0,0)");
    vig.addColorStop(1, "rgba(16,12,8,0.58)");
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, 512, 512);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeFabricBumpTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#505050";
    ctx.fillRect(0, 0, 128, 128);
    for (let y = 0; y < 128; y += 4) {
      for (let x = 0; x < 128; x += 4) {
        const bright = ((x + y) / 4) % 2 === 0;
        ctx.fillStyle = bright ? "#6a6a6a" : "#3a3a3a";
        ctx.fillRect(x, y, 2, 2);
      }
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(6, 4);
  return tex;
}

const STEAM_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const STEAM_FRAG = /* glsl */ `
  precision mediump float;
  varying vec2 vUv;
  uniform float uTime;
  uniform float uSeed;
  uniform float uOpacity;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }

  float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(0.80, 0.60, -0.60, 0.80);
    for (int i = 0; i < 4; i++) {
      v += a * noise(p);
      p = rot * p * 2.04;
      a *= 0.5;
    }
    return v;
  }

  void main() {
    vec2 uv = vUv;
    float y = uv.y;

    // Gentle S-curve drift that widens as the wisp rises
    float sCurve = sin(y * 4.6 - uTime * 0.65 + uSeed * 6.2831) * (0.04 + 0.14 * y);
    float x = uv.x - 0.5 + sCurve;

    // Plume width expands softly upward
    float halfWidth = mix(0.18, 0.44, pow(y, 0.75));
    float radialX = abs(x) / halfWidth;
    float xFade = 1.0 - smoothstep(0.18, 1.0, radialX);

    // Smooth vertical fade in at food surface and vanish near top
    float yFade = smoothstep(0.0, 0.24, y) * (1.0 - smoothstep(0.42, 0.98, y));

    // Billowing curl FBM noise rising upward
    vec2 flowUv = vec2(x * 3.1 + uSeed * 4.1, y * 2.7 - uTime * 0.42 + uSeed * 1.7);
    float warp = fbm(flowUv * 0.9 + vec2(0.0, -uTime * 0.18));
    float wisps = fbm(flowUv + vec2((warp - 0.5) * 1.15, (warp - 0.5) * 0.65));

    float density = smoothstep(0.32, 0.84, wisps) * xFade * yFade;

    // Warm amber glow near hot food surface fading into soft chalk-white wisps
    vec3 amber = vec3(0.91, 0.604, 0.235);
    vec3 chalk = vec3(0.949, 0.941, 0.925);
    vec3 col = mix(amber, chalk, smoothstep(0.08, 0.62, y));

    float alpha = density * uOpacity;
    if (alpha < 0.004) discard;
    gl_FragColor = vec4(col, alpha);
  }
`;

function smoothLatheSeamNormals(geo: THREE.LatheGeometry, profileLen: number, radialSegs: number): void {
  geo.computeVertexNormals();
  const nAttr = geo.attributes.normal;
  const cols = radialSegs + 1;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  for (let row = 0; row < profileLen; row++) {
    const i0 = row;
    const i1 = radialSegs * profileLen + row;
    if (i1 < cols * profileLen && i1 < nAttr.count) {
      a.fromBufferAttribute(nAttr, i0);
      b.fromBufferAttribute(nAttr, i1);
      a.add(b).normalize();
      nAttr.setXYZ(i0, a.x, a.y, a.z);
      nAttr.setXYZ(i1, a.x, a.y, a.z);
    }
  }
  nAttr.needsUpdate = true;
}

function makeRoundedRectShape(w: number, d: number, r: number): THREE.Shape {
  const shape = new THREE.Shape();
  const hw = w / 2;
  const hd = d / 2;
  shape.moveTo(-hw + r, -hd);
  shape.lineTo(hw - r, -hd);
  shape.quadraticCurveTo(hw, -hd, hw, -hd + r);
  shape.lineTo(hw, hd - r);
  shape.quadraticCurveTo(hw, hd, hw - r, hd);
  shape.lineTo(-hw + r, hd);
  shape.quadraticCurveTo(-hw, hd, -hw, hd - r);
  shape.lineTo(-hw, -hd + r);
  shape.quadraticCurveTo(-hw, -hd, -hw + r, -hd);
  return shape;
}

export const WelcomeScene3D: React.FC<Props> = ({ className = "" }) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [fallback, setFallback] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "low-power",
      });
    } catch {
      setFallback(true);
      return;
    }

    const geometries: THREE.BufferGeometry[] = [];
    const materials: THREE.Material[] = [];
    const textures: THREE.Texture[] = [];

    const trackGeo = <T extends THREE.BufferGeometry>(g: T): T => {
      geometries.push(g);
      return g;
    };
    const trackMat = <T extends THREE.Material>(m: T): T => {
      materials.push(m);
      return m;
    };
    const trackTex = <T extends THREE.Texture>(t: T): T => {
      textures.push(t);
      return t;
    };

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = null;

    // Soft PBR environment map at restrained intensity so dark brushed steel keeps moody contrast
    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    pmremGenerator.compileEquirectangularShader();
    const roomEnv = new RoomEnvironment();
    const envRT = pmremGenerator.fromScene(roomEnv, 0.04);
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.28;
    roomEnv.dispose();

    const camera = new THREE.PerspectiveCamera(34, 16 / 10, 0.1, 40);
    const baseCamPos = new THREE.Vector3(0.15, 2.35, 5.95);
    const lookTarget = new THREE.Vector3(0.15, 0.52, -0.05);
    camera.position.copy(baseCamPos);
    camera.lookAt(lookTarget);

    // Moody evening lighting: low ambient fill + strong amber rim carved beside/above the bowl lip
    const hemi = new THREE.HemisphereLight("#D8D2C6", "#10100E", 0.24);
    scene.add(hemi);

    const keyLight = new THREE.DirectionalLight("#EDE2D0", 0.85);
    keyLight.position.set(-3.8, 5.0, 4.2);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.camera.near = 1;
    keyLight.shadow.camera.far = 16;
    const sBound = 4.2;
    keyLight.shadow.camera.left = -sBound;
    keyLight.shadow.camera.right = sBound;
    keyLight.shadow.camera.top = sBound;
    keyLight.shadow.camera.bottom = -sBound;
    keyLight.shadow.bias = -0.0005;
    scene.add(keyLight);

    // Strong warm amber PointLight right beside/above the bowl lip carving golden rim light
    const amberGlow = new THREE.PointLight("#E89A3C", 6.2, 7.8, 1.5);
    amberGlow.position.set(0.28, 1.38, 0.35);
    scene.add(amberGlow);

    // Subtle cool-chalk rim light from upper right so dark hex facets read cleanly
    const rimLight = new THREE.DirectionalLight("#E8E4DC", 0.55);
    rimLight.position.set(4.5, 3.6, -2.5);
    scene.add(rimLight);

    // Transparent shadow-catcher floor (zero gray rectangle seam against #111110)
    const floorGeo = trackGeo(new THREE.PlaneGeometry(24, 24));
    const floorMat = trackMat(
      new THREE.ShadowMaterial({
        opacity: 0.45,
      })
    );
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    // 1. Dark Brushed Stainless-Steel South Indian Tiffin Bowl (Foreground Hero, slightly left)
    const steelTex = trackTex(makeBrushedSteelTexture());
    const bowlMat = trackMat(
      new THREE.MeshStandardMaterial({
        color: "#6E685E",
        metalness: 0.92,
        roughness: 0.24,
        envMapIntensity: 0.42,
        roughnessMap: steelTex,
        bumpMap: steelTex,
        bumpScale: 0.014,
        side: THREE.DoubleSide,
      })
    );

    // Slightly flatter vertical sides like a real South Indian stainless-steel tiffin bowl
    const lathePts: THREE.Vector2[] = [
      new THREE.Vector2(0.0, 0.02),
      new THREE.Vector2(0.76, 0.02),
      new THREE.Vector2(0.92, 0.06),
      new THREE.Vector2(1.01, 0.16),
      new THREE.Vector2(1.05, 0.34),
      new THREE.Vector2(1.07, 0.56),
      new THREE.Vector2(1.09, 0.78),
      new THREE.Vector2(1.12, 0.91),
      new THREE.Vector2(1.22, 0.96), // rolled lip outer
      new THREE.Vector2(1.23, 1.00), // rolled rim crest
      new THREE.Vector2(1.17, 1.02), // rolled rim top
      new THREE.Vector2(1.10, 0.95), // inner rim return
    ];
    const bowlRadialSegs = 64;
    const bowlGeo = trackGeo(new THREE.LatheGeometry(lathePts, bowlRadialSegs));
    smoothLatheSeamNormals(bowlGeo, lathePts.length, bowlRadialSegs);
    const bowlGroup = new THREE.Group();
    bowlGroup.position.set(-0.72, 0.0, 0.15);

    const bowlMesh = new THREE.Mesh(bowlGeo, bowlMat);
    bowlMesh.castShadow = true;
    bowlMesh.receiveShadow = true;
    bowlGroup.add(bowlMesh);

    // Food disc (muted rice left + deep amber dal/sambar right, warmed by PointLight)
    const foodTex = trackTex(makeFoodTexture());
    const foodGeo = trackGeo(new THREE.CircleGeometry(1.075, 64));
    const foodMat = trackMat(
      new THREE.MeshStandardMaterial({
        map: foodTex,
        color: "#CFC5B2",
        roughness: 0.92,
        metalness: 0.02,
        envMapIntensity: 0.18,
      })
    );
    const foodMesh = new THREE.Mesh(foodGeo, foodMat);
    foodMesh.rotation.x = -Math.PI / 2;
    foodMesh.position.y = 0.85;
    bowlGroup.add(foodMesh);
    scene.add(bowlGroup);

    // 2. Concentric Ripple Rings centered beneath the bowl
    const rippleRings: Array<{ mesh: THREE.Mesh; mat: THREE.MeshBasicMaterial; phaseOffset: number; baseColor: string }> = [];
    const ringColors = ["#E89A3C", "#F2F0EC", "#E89A3C"];
    for (let i = 0; i < 3; i++) {
      const rGeo = trackGeo(new THREE.RingGeometry(0.95, 0.975, 96));
      const rMat = trackMat(
        new THREE.MeshBasicMaterial({
          color: ringColors[i],
          transparent: true,
          opacity: 0.24,
          depthWrite: false,
          side: THREE.DoubleSide,
        })
      );
      const rMesh = new THREE.Mesh(rGeo, rMat);
      rMesh.rotation.x = -Math.PI / 2;
      rMesh.position.set(bowlGroup.position.x, 0.008 + i * 0.002, bowlGroup.position.z);
      scene.add(rMesh);
      rippleRings.push({ mesh: rMesh, mat: rMat, phaseOffset: i / 3, baseColor: ringColors[i] });
    }

    // 3. Matte Hex Dumbbell + Folded Towel (Right-rear support, clearly visible)
    const supportGroup = new THREE.Group();
    supportGroup.position.set(1.52, 0.0, -0.45);
    supportGroup.rotation.y = -0.52;

    // Folded woven towel slab
    const fabricBump = trackTex(makeFabricBumpTexture());
    const towelShape = makeRoundedRectShape(2.15, 1.12, 0.14);
    const towelGeo = trackGeo(
      new THREE.ExtrudeGeometry(towelShape, {
        depth: 0.09,
        bevelEnabled: true,
        bevelSegments: 4,
        steps: 1,
        bevelSize: 0.03,
        bevelThickness: 0.025,
      })
    );
    towelGeo.rotateX(-Math.PI / 2);
    const towelMat = trackMat(
      new THREE.MeshStandardMaterial({
        color: "#26231F",
        roughness: 0.95,
        metalness: 0.0,
        envMapIntensity: 0.18,
        bumpMap: fabricBump,
        bumpScale: 0.015,
      })
    );
    const towelMesh = new THREE.Mesh(towelGeo, towelMat);
    towelMesh.position.y = 0.025;
    towelMesh.castShadow = true;
    towelMesh.receiveShadow = true;
    supportGroup.add(towelMesh);

    // Hex dumbbell resting flush on the folded towel
    const hexMat = trackMat(
      new THREE.MeshStandardMaterial({
        color: "#22211E",
        roughness: 0.80,
        metalness: 0.16,
        envMapIntensity: 0.25,
      })
    );
    const gripMat = trackMat(
      new THREE.MeshStandardMaterial({
        color: "#3F3D37",
        roughness: 0.44,
        metalness: 0.72,
        envMapIntensity: 0.42,
        bumpMap: steelTex,
        bumpScale: 0.008,
      })
    );

    const dbGroup = new THREE.Group();
    const hexRadius = 0.44;
    const hexY = 0.14 + hexRadius * Math.cos(Math.PI / 6);
    dbGroup.position.set(0, hexY, 0);

    const handleGeo = trackGeo(new THREE.CylinderGeometry(0.115, 0.115, 1.38, 24));
    handleGeo.rotateZ(Math.PI / 2);
    const handleMesh = new THREE.Mesh(handleGeo, gripMat);
    handleMesh.castShadow = true;
    dbGroup.add(handleMesh);

    const hexHeadGeo = trackGeo(new THREE.CylinderGeometry(hexRadius, hexRadius, 0.36, 6));
    hexHeadGeo.rotateZ(Math.PI / 2);
    const hexBevelGeo = trackGeo(new THREE.CylinderGeometry(hexRadius * 0.9, hexRadius, 0.06, 6));
    hexBevelGeo.rotateZ(Math.PI / 2);

    for (const side of [-1, 1]) {
      const head = new THREE.Mesh(hexHeadGeo, hexMat);
      head.position.x = side * 0.72;
      head.rotation.x = Math.PI / 6;
      head.castShadow = true;
      head.receiveShadow = true;
      dbGroup.add(head);

      const bevelOut = new THREE.Mesh(hexBevelGeo, hexMat);
      bevelOut.position.x = side * 0.92;
      bevelOut.rotation.x = Math.PI / 6;
      if (side < 0) bevelOut.rotation.y = Math.PI;
      bevelOut.castShadow = true;
      dbGroup.add(bevelOut);
    }

    supportGroup.add(dbGroup);
    scene.add(supportGroup);

    // 4. Layered Billowing Curl-Smoke Steam (custom GLSL ShaderMaterial on 3 staggered planes)
    const steamLayers: Array<{
      mesh: THREE.Mesh;
      mat: THREE.ShaderMaterial;
    }> = [];
    const steamLayerConfigs: Array<{ x: number; z: number; w: number; h: number; seed: number; opacity: number }> = [
      { x: -0.18, z: 0.08, w: 1.95, h: 1.85, seed: 0.13, opacity: 0.34 },
      { x: 0.08, z: -0.06, w: 2.15, h: 2.05, seed: 0.47, opacity: 0.28 },
      { x: 0.24, z: 0.16, w: 1.8, h: 1.75, seed: 0.81, opacity: 0.24 },
    ];
    for (const cfg of steamLayerConfigs) {
      const sGeo = trackGeo(new THREE.PlaneGeometry(cfg.w, cfg.h));
      const sMat = trackMat(
        new THREE.ShaderMaterial({
          vertexShader: STEAM_VERT,
          fragmentShader: STEAM_FRAG,
          uniforms: {
            uTime: { value: prefersReduced ? 3.2 : 0.0 },
            uSeed: { value: cfg.seed },
            uOpacity: { value: cfg.opacity },
          },
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
        })
      );
      const sMesh = new THREE.Mesh(sGeo, sMat);
      sMesh.position.set(bowlGroup.position.x + cfg.x, 1.72, bowlGroup.position.z + cfg.z);
      scene.add(sMesh);
      steamLayers.push({ mesh: sMesh, mat: sMat });
    }

    // Smooth pointer parallax (±10° subtle drift)
    const targetPtr = { x: 0, y: 0 };
    const currPtr = { x: 0, y: 0 };
    const onPointerMove = (e: PointerEvent) => {
      const nx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
      const ny = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
      targetPtr.x = Math.max(-1, Math.min(1, nx));
      targetPtr.y = Math.max(-1, Math.min(1, ny));
    };
    if (!prefersReduced) {
      window.addEventListener("pointermove", onPointerMove, { passive: true });
    }

    const onContextLost = (e: Event) => {
      e.preventDefault();
      setFallback(true);
    };
    renderer.domElement.addEventListener("webglcontextlost", onContextLost);

    const t0 = performance.now();
    const renderAt = (elapsed: number) => {
      currPtr.x += (targetPtr.x - currPtr.x) * 0.06;
      currPtr.y += (targetPtr.y - currPtr.y) * 0.06;

      // Subtle ±10° orbit parallax
      const yaw = currPtr.x * 0.17 + (prefersReduced ? 0 : Math.sin(elapsed * 0.25) * 0.05);
      const pitch = currPtr.y * 0.11;
      const radius = 5.95;
      camera.position.set(
        lookTarget.x + Math.sin(yaw) * radius,
        baseCamPos.y - pitch * 1.1,
        lookTarget.z + Math.cos(yaw) * radius
      );
      camera.lookAt(lookTarget);

      // Slow pulsing concentric ripple rings beneath the bowl
      for (const ring of rippleRings) {
        const p = prefersReduced ? ring.phaseOffset : (elapsed * 0.2 + ring.phaseOffset) % 1;
        const sc = 0.85 + p * 1.35;
        ring.mesh.scale.set(sc, sc, 1);
        ring.mat.opacity = Math.max(0, (1 - p) ** 1.6) * 0.34;
      }

      // Billowing curl-smoke shader planes always facing camera (frozen under reduced motion)
      for (const layer of steamLayers) {
        layer.mat.uniforms.uTime.value = prefersReduced ? 3.2 : elapsed + 1.5;
        layer.mesh.lookAt(camera.position);
      }

      renderer.render(scene, camera);
    };

    const resize = () => {
      const rect = host.getBoundingClientRect();
      const w = Math.max(220, Math.floor(rect.width));
      const h = Math.max(180, Math.floor(rect.height));
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      if (prefersReduced) {
        renderAt(0);
      }
    };
    resize();
    window.addEventListener("resize", resize);

    let rafId = 0;
    let readyRafId = 0;
    if (!prefersReduced) {
      renderAt(0);
    }
    if (prefersReduced) {
      setReady(true);
    } else {
      // Reveal only after the first WebGL frame has been submitted so it never fades in blank
      readyRafId = requestAnimationFrame(() => setReady(true));
      const loop = (now: number) => {
        renderAt((now - t0) / 1000);
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      if (readyRafId) cancelAnimationFrame(readyRafId);
      window.removeEventListener("resize", resize);
      if (!prefersReduced) {
        window.removeEventListener("pointermove", onPointerMove);
      }
      renderer.domElement.removeEventListener("webglcontextlost", onContextLost);
      geometries.forEach((g) => g.dispose());
      materials.forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
      scene.environment = null;
      envRT.dispose();
      pmremGenerator.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === host) {
        host.removeChild(renderer.domElement);
      }
    };
  }, []);

  if (fallback) {
    return (
      <div
        className={`flex items-center justify-center rounded-xl bg-[#111110] ${className}`}
        aria-hidden="true"
      />
    );
  }

  return (
    <div
      ref={hostRef}
      className={`w-full select-none transition-[opacity,transform] duration-700 ease-out motion-reduce:transition-none ${
        ready ? "scale-100 opacity-100" : "scale-[0.97] opacity-0"
      } ${className}`}
      style={{
        maskImage: "radial-gradient(ellipse 78% 78% at 50% 52%, black 55%, transparent 100%)",
        WebkitMaskImage: "radial-gradient(ellipse 78% 78% at 50% 52%, black 55%, transparent 100%)",
      }}
      aria-hidden="true"
    />
  );
};

export default WelcomeScene3D;
