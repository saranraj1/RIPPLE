import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, Scale, ShieldCheck, X, Zap } from "lucide-react";

interface Props {
  onEnterDemo: () => void;
  onStartOnboarding: () => void;
  onClose?: () => void;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

interface RenderItem {
  depth: number;
  draw: (ctx: CanvasRenderingContext2D) => void;
}

const ROT_FOCAL = 460;

function rotate3D(p: Vec3, rx: number, ry: number, rz = 0): Vec3 {
  // Rotate around Y
  const cy = Math.cos(ry);
  const sy = Math.sin(ry);
  const x1 = p.x * cy + p.z * sy;
  const z1 = -p.x * sy + p.z * cy;
  const y1 = p.y;

  // Rotate around X
  const cx = Math.cos(rx);
  const sx = Math.sin(rx);
  const y2 = y1 * cx - z1 * sx;
  const z2 = y1 * sx + z1 * cx;

  // Rotate around Z
  const cz = Math.cos(rz);
  const sz = Math.sin(rz);
  return {
    x: x1 * cz - y2 * sz,
    y: x1 * sz + y2 * cz,
    z: z2,
  };
}

function project3D(
  p: Vec3,
  cx: number,
  cy: number,
  scale: number
): { sx: number; sy: number; s: number; z: number } {
  const s = (ROT_FOCAL / Math.max(80, ROT_FOCAL + p.z)) * scale;
  return {
    sx: cx + p.x * s,
    sy: cy + p.y * s,
    s,
    z: p.z,
  };
}

const BOWL_PROFILE: Array<{ y: number; r: number }> = [
  { y: -26, r: 64 }, // outer flared lip
  { y: -22, r: 61 }, // rolled rim edge
  { y: -15, r: 58 }, // upper wall
  { y: -4, r: 55 },  // upper belly
  { y: 8, r: 48 },   // mid curve
  { y: 18, r: 38 },  // lower curve
  { y: 25, r: 25 },  // rounded base
  { y: 28, r: 12 },  // foot ring
];

const BOWL_SEGS = 28;

const STEAM_WISPS: Array<{
  ox: number;
  oz: number;
  phase: number;
  speed: number;
  height: number;
  sway: number;
  rgb: string;
  maxAlpha: number;
  width: number;
}> = [
  { ox: -16, oz: -4, phase: 0.0, speed: 0.24, height: 74, sway: 11, rgb: "242, 240, 236", maxAlpha: 0.34, width: 2.0 },
  { ox: 4, oz: 6, phase: 0.32, speed: 0.21, height: 86, sway: 13, rgb: "232, 154, 60", maxAlpha: 0.30, width: 2.3 },
  { ox: 20, oz: -6, phase: 0.62, speed: 0.26, height: 68, sway: 10, rgb: "242, 240, 236", maxAlpha: 0.26, width: 1.7 },
  { ox: -4, oz: -10, phase: 0.85, speed: 0.19, height: 80, sway: 12, rgb: "232, 154, 60", maxAlpha: 0.22, width: 1.6 },
];

export const WelcomeScreen: React.FC<Props> = ({ onEnterDemo, onStartOnboarding, onClose }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pointerRef = useRef({ tx: 0, ty: 0, x: 0, y: 0 });
  const exitingRef = useRef(false);
  const exitStartRef = useRef(0);
  const exitTimerRef = useRef<number | null>(null);
  const onCloseRef = useRef(onClose);
  const onEnterDemoRef = useRef(onEnterDemo);
  useEffect(() => {
    onCloseRef.current = onClose;
    onEnterDemoRef.current = onEnterDemo;
  }, [onClose, onEnterDemo]);
  const [exiting, setExiting] = useState(false);

  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
      if (exitTimerRef.current !== null) {
        window.clearTimeout(exitTimerRef.current);
        exitTimerRef.current = null;
      }
    };
  }, []);

  const triggerExitRef = useRef<(cb: () => void) => void>(() => {});

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        triggerExitRef.current(onCloseRef.current ?? onEnterDemoRef.current);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let width = 340;
    let height = 240;
    let rafId = 0;
    let drawFn: ((now: number) => void) | null = null;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      width = Math.max(220, Math.floor(rect.width));
      height = Math.max(180, Math.floor(rect.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (prefersReduced && drawFn) {
        drawFn(performance.now());
      }
    };

    resize();
    window.addEventListener("resize", resize);

    const t0 = performance.now();

    const drawFrame = (now: number) => {
      const elapsed = (now - t0) / 1000;
      const ptr = pointerRef.current;
      ptr.x += (ptr.tx - ptr.x) * 0.08;
      ptr.y += (ptr.ty - ptr.y) * 0.08;

      // Smooth zoom-through portal factor when exiting
      let portal = 0;
      if (exitingRef.current) {
        portal = Math.min(1, (now - exitStartRef.current) / 520);
      }
      const easePortal = portal * portal * (3 - 2 * portal);

      ctx.clearRect(0, 0, width, height);

      const cx = width / 2;
      const cy = height / 2 + 18 * Math.min(width / 330, height / 235);
      const baseScale = Math.min(width / 330, height / 235);
      const scale = baseScale * (1 + easePortal * 1.6);

      // Ambient warm amber/chalk glow fading strictly into #111110
      const haloR = 128 * scale;
      const halo = ctx.createRadialGradient(cx, cy - 8 * scale, 6, cx, cy - 8 * scale, haloR);
      halo.addColorStop(0, `rgba(232, 154, 60, ${0.14 * (1 - easePortal * 0.5)})`);
      halo.addColorStop(0.45, `rgba(242, 240, 236, ${0.045 * (1 - easePortal * 0.6)})`);
      halo.addColorStop(1, "rgba(17, 17, 16, 0)");
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy - 8 * scale, haloR, 0, Math.PI * 2);
      ctx.fill();

      // Base halo: 3 slow concentric ripple ellipses beneath the bowl
      const ringCount = 3;
      const rippleY = cy + 34 * baseScale;
      for (let i = 0; i < ringCount; i++) {
        const phase = prefersReduced
          ? 0.22 + i * 0.28
          : (elapsed * 0.22 + i / ringCount + easePortal * 0.5) % 1;
        const rxRing = (48 + phase * 108) * scale * (1 + easePortal * 0.45);
        const ryRing = rxRing * 0.28;
        const alpha = Math.max(0, (1 - phase) ** 1.55) * 0.28 * (1 + easePortal * 0.5);
        ctx.strokeStyle =
          i % 2 === 0
            ? `rgba(232, 154, 60, ${Math.min(0.45, alpha)})`
            : `rgba(242, 240, 236, ${Math.min(0.38, alpha * 0.9)})`;
        ctx.lineWidth = 1.15;
        ctx.beginPath();
        ctx.ellipse(cx, rippleY, rxRing, ryRing, 0, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Soft contact shadow directly beneath the foot ring
      const shadowGrad = ctx.createRadialGradient(cx, rippleY - 4 * scale, 4, cx, rippleY - 4 * scale, 52 * scale);
      shadowGrad.addColorStop(0, "rgba(0, 0, 0, 0.48)");
      shadowGrad.addColorStop(1, "rgba(17, 17, 16, 0)");
      ctx.fillStyle = shadowGrad;
      ctx.beginPath();
      ctx.ellipse(cx, rippleY - 4 * scale, 52 * scale, 13 * scale, 0, 0, Math.PI * 2);
      ctx.fill();

      const items: RenderItem[] = [];

      // Calm 3/4 overhead tilt with smooth pointer parallax
      const bowlRx = 0.42 + (prefersReduced ? 0 : Math.sin(elapsed * 0.45) * 0.03) + ptr.y * 0.18;
      const bowlRy = (prefersReduced ? 0.18 : elapsed * 0.18) + ptr.x * 0.28;
      const bowlRz = -0.04;
      const floatY = prefersReduced ? 0 : Math.sin(elapsed * 1.1) * 3.0;

      // Normalized upper-left warm key light
      const lightX = -0.55;
      const lightY = -0.52;
      const lightZ = -0.65;

      // 1. Exterior brushed dark graphite bowl shell (lathe quads)
      for (let i = 0; i < BOWL_PROFILE.length - 1; i++) {
        const ringA = BOWL_PROFILE[i];
        const ringB = BOWL_PROFILE[i + 1];
        for (let k = 0; k < BOWL_SEGS; k++) {
          const a0 = (k / BOWL_SEGS) * Math.PI * 2;
          const a1 = ((k + 1) / BOWL_SEGS) * Math.PI * 2;
          const aMid = (a0 + a1) * 0.5;

          const v00 = rotate3D({ x: Math.cos(a0) * ringA.r, y: ringA.y + floatY, z: Math.sin(a0) * ringA.r }, bowlRx, bowlRy, bowlRz);
          const v10 = rotate3D({ x: Math.cos(a1) * ringA.r, y: ringA.y + floatY, z: Math.sin(a1) * ringA.r }, bowlRx, bowlRy, bowlRz);
          const v11 = rotate3D({ x: Math.cos(a1) * ringB.r, y: ringB.y + floatY, z: Math.sin(a1) * ringB.r }, bowlRx, bowlRy, bowlRz);
          const v01 = rotate3D({ x: Math.cos(a0) * ringB.r, y: ringB.y + floatY, z: Math.sin(a0) * ringB.r }, bowlRx, bowlRy, bowlRz);

          const p00 = project3D(v00, cx, cy, scale);
          const p10 = project3D(v10, cx, cy, scale);
          const p11 = project3D(v11, cx, cy, scale);
          const p01 = project3D(v01, cx, cy, scale);

          const avgZ = (v00.z + v10.z + v11.z + v01.z) * 0.25;

          // Approximate outward surface normal for soft brushed steel shading
          const dy = ringB.y - ringA.y;
          const dr = ringB.r - ringA.r;
          const len = Math.hypot(dy, dr) || 1;
          const nr = dy / len;
          const ny = -dr / len;
          const nRot = rotate3D({ x: Math.cos(aMid) * nr, y: ny, z: Math.sin(aMid) * nr }, bowlRx, bowlRy, bowlRz);
          const diff = Math.max(0, nRot.x * lightX + nRot.y * lightY + nRot.z * lightZ);

          // Soft brushed sheen band across the steel body
          const sheen = Math.pow(Math.max(0, Math.cos(aMid + bowlRy - 2.35)), 4) * 0.22;
          const lit = Math.min(1, 0.14 + diff * 0.62 + sheen);
          const cr = Math.round(22 + lit * 56);
          const cg = Math.round(22 + lit * 54);
          const cb = Math.round(20 + lit * 48);

          // Subtle chalk glint near the rolled lip
          const isRimBand = i === 0;
          const rimAlpha = isRimBand ? Math.min(0.45, 0.08 + diff * 0.34) : 0.04;

          items.push({
            depth: avgZ,
            draw: (c) => {
              c.beginPath();
              c.moveTo(p00.sx, p00.sy);
              c.lineTo(p10.sx, p10.sy);
              c.lineTo(p11.sx, p11.sy);
              c.lineTo(p01.sx, p01.sy);
              c.closePath();
              c.fillStyle = `rgb(${cr}, ${cg}, ${cb})`;
              c.fill();
              // Faint stroke seals hairline seams between adjacent quads
              c.strokeStyle = isRimBand
                ? `rgba(242, 240, 236, ${rimAlpha.toFixed(3)})`
                : `rgba(${cr}, ${cg}, ${cb}, 0.9)`;
              c.lineWidth = isRimBand ? 0.9 : 0.6;
              c.stroke();
            },
          });
        }
      }

      // 2. Inner recessed rim wall + warm amber/sand broth surface
      const brothY = -16 + floatY;
      const brothPts: Array<{ sx: number; sy: number }> = [];
      let brothSumZ = 0;
      const outerRimPts: Array<{ sx: number; sy: number; z: number }> = [];
      const innerRimPts: Array<{ sx: number; sy: number }> = [];
      for (let k = 0; k < BOWL_SEGS; k++) {
        const ang = (k / BOWL_SEGS) * Math.PI * 2;
        const bp = rotate3D({ x: Math.cos(ang) * 53, y: brothY, z: Math.sin(ang) * 53 }, bowlRx, bowlRy, bowlRz);
        const bpr = project3D(bp, cx, cy, scale);
        brothPts.push({ sx: bpr.sx, sy: bpr.sy });
        brothSumZ += bp.z;

        const op = rotate3D({ x: Math.cos(ang) * 64, y: -26 + floatY, z: Math.sin(ang) * 64 }, bowlRx, bowlRy, bowlRz);
        const opr = project3D(op, cx, cy, scale);
        outerRimPts.push({ sx: opr.sx, sy: opr.sy, z: op.z });

        const ip = rotate3D({ x: Math.cos(ang) * 57, y: -24 + floatY, z: Math.sin(ang) * 57 }, bowlRx, bowlRy, bowlRz);
        const ipr = project3D(ip, cx, cy, scale);
        innerRimPts.push({ sx: ipr.sx, sy: ipr.sy });
      }
      const brothCenter = project3D(rotate3D({ x: -8, y: brothY, z: -6 }, bowlRx, bowlRy, bowlRz), cx, cy, scale);
      const brothAvgZ = brothSumZ / BOWL_SEGS;

      // Recessed dark steel cavity visible above the broth line
      items.push({
        depth: brothAvgZ + 2,
        draw: (c) => {
          c.beginPath();
          innerRimPts.forEach((pt, idx) => (idx === 0 ? c.moveTo(pt.sx, pt.sy) : c.lineTo(pt.sx, pt.sy)));
          c.closePath();
          c.fillStyle = "#191917";
          c.fill();
        },
      });

      // Matte warm amber/sand broth surface
      items.push({
        depth: brothAvgZ - 1,
        draw: (c) => {
          const brothGrad = c.createRadialGradient(
            brothCenter.sx,
            brothCenter.sy,
            4 * scale,
            brothCenter.sx + 6 * scale,
            brothCenter.sy + 4 * scale,
            56 * scale
          );
          brothGrad.addColorStop(0, "rgba(232, 154, 60, 0.88)");
          brothGrad.addColorStop(0.55, "rgba(214, 195, 165, 0.78)");
          brothGrad.addColorStop(1, "rgba(94, 70, 48, 0.92)");
          c.beginPath();
          brothPts.forEach((pt, idx) => (idx === 0 ? c.moveTo(pt.sx, pt.sy) : c.lineTo(pt.sx, pt.sy)));
          c.closePath();
          c.fillStyle = brothGrad;
          c.fill();

          // Subtle inner meniscus ring
          c.strokeStyle = "rgba(242, 240, 236, 0.16)";
          c.lineWidth = 1;
          c.stroke();
        },
      });

      // Fine chalk-white flared rim highlight (depth-sorted segments)
      for (let k = 0; k < BOWL_SEGS; k++) {
        const nextK = (k + 1) % BOWL_SEGS;
        const a = outerRimPts[k];
        const b = outerRimPts[nextK];
        const segZ = (a.z + b.z) * 0.5;
        items.push({
          depth: segZ - 2,
          draw: (c) => {
            c.strokeStyle = segZ < 0 ? "rgba(242, 240, 236, 0.62)" : "rgba(242, 240, 236, 0.24)";
            c.lineWidth = (segZ < 0 ? 1.8 : 1.1) * scale;
            c.lineCap = "round";
            c.beginPath();
            c.moveTo(a.sx, a.sy);
            c.lineTo(b.sx, b.sy);
            c.stroke();
          },
        });
      }

      // 3. Softly curling 3D steam wisps rising from the warm broth
      const steamSegs = 22;
      for (const wisp of STEAM_WISPS) {
        const risePhase = prefersReduced ? 0.0 : (elapsed * wisp.speed + wisp.phase) % 1;
        const pts: Array<{ sx: number; sy: number; z: number; t: number }> = [];
        let sumZ = 0;
        for (let s = 0; s <= steamSegs; s++) {
          const t = s / steamSegs;
          const localY = brothY - 4 - t * wisp.height;
          const drift = prefersReduced
            ? Math.sin(t * 4.2 + wisp.phase * Math.PI * 2) * wisp.sway * (0.35 + t * 0.65)
            : Math.sin(t * 4.4 - elapsed * 1.45 + wisp.phase * Math.PI * 2) * wisp.sway * (0.3 + t * 0.8);
          const localZ = wisp.oz + Math.cos(t * 3.1 - (prefersReduced ? 0 : elapsed * 0.9) + wisp.phase * 4) * 5;
          const localX = wisp.ox + drift + ptr.x * 16 * t;
          const r = rotate3D({ x: localX, y: localY, z: localZ }, bowlRx * 0.55, bowlRy * 0.35, 0);
          const pr = project3D(r, cx, cy, scale);
          pts.push({ sx: pr.sx, sy: pr.sy, z: r.z, t });
          sumZ += r.z;
        }
        items.push({
          depth: sumZ / (steamSegs + 1) - 18,
          draw: (c) => {
            c.save();
            c.lineCap = "round";
            for (let s = 0; s < steamSegs; s++) {
              const p1 = pts[s];
              const p2 = pts[s + 1];
              // Smooth fade in at broth, gently drift & vanish near top
              const envelope = Math.sin(Math.min(1, p1.t) * Math.PI);
              const pulse = prefersReduced ? 1 : 0.72 + 0.28 * Math.sin((risePhase + p1.t * 0.4) * Math.PI * 2);
              const alpha = Math.max(0, envelope * pulse * wisp.maxAlpha * (1 - easePortal * 0.6));
              if (alpha <= 0.01) continue;
              c.strokeStyle = `rgba(${wisp.rgb}, ${alpha.toFixed(3)})`;
              c.lineWidth = (wisp.width * (1.05 - p1.t * 0.55)) * scale;
              c.beginPath();
              c.moveTo(p1.sx, p1.sy);
              c.lineTo(p2.sx, p2.sy);
              c.stroke();
            }
            c.restore();
          },
        });
      }

      // Painter's algorithm: farthest Z drawn first, nearest Z drawn last
      items.sort((a, b) => b.depth - a.depth);
      for (const item of items) {
        item.draw(ctx);
      }

      if (!prefersReduced || exitingRef.current) {
        if (portal < 1) {
          drawFn = drawFrame;
    rafId = requestAnimationFrame(drawFrame);
        }
      }
    };

    drawFn = drawFrame;
    rafId = requestAnimationFrame(drawFrame);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
    };
  }, []);

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = ((e.clientX - rect.left) / Math.max(1, rect.width) - 0.5) * 2;
    const ny = ((e.clientY - rect.top) / Math.max(1, rect.height) - 0.5) * 2;
    pointerRef.current.tx = Math.max(-1, Math.min(1, nx));
    pointerRef.current.ty = Math.max(-1, Math.min(1, ny));
  };

  const handlePointerLeave = () => {
    pointerRef.current.tx = 0;
    pointerRef.current.ty = 0;
  };

  const triggerExit = (cb: () => void) => {
    if (exitingRef.current) return;
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      cb();
      return;
    }
    exitingRef.current = true;
    exitStartRef.current = performance.now();
    setExiting(true);
    exitTimerRef.current = window.setTimeout(() => {
      exitTimerRef.current = null;
      cb();
    }, 480);
  };
  triggerExitRef.current = triggerExit;

  return (
    <div
      className={`fixed inset-0 z-50 overflow-y-auto bg-[#111110] text-ink transition-opacity duration-500 ${
        exiting ? "pointer-events-none opacity-0" : "opacity-100"
      }`}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      role="dialog"
      aria-modal="true"
      aria-label="Welcome to RIPPLE"
    >
      {onClose && (
        <button
          type="button"
          onClick={() => triggerExit(onClose)}
          aria-label="Close welcome dialog"
          className="fixed right-4 top-4 z-50 flex h-10 w-10 items-center justify-center rounded-lg bg-surface text-ink-muted transition hover:bg-surface-inner hover:text-ink"
        >
          <X className="h-4 w-4" />
        </button>
      )}

      <div
        className={`relative z-10 mx-auto flex w-full max-w-4xl flex-col items-center gap-12 px-4 py-8 transition-transform duration-500 sm:px-8 ${
          exiting ? "scale-[1.03]" : "scale-100"
        }`}
      >
        {/* Above the fold: Hero + Centerpiece + Real Tanglish Moment + CTAs */}
        <div className="flex min-h-[92vh] w-full flex-col items-center justify-center gap-6">
          <header className="flex flex-col items-center text-center">
            <h1 className="font-display text-5xl font-extrabold tracking-tight text-ink sm:text-6xl">
              RIPPLE
            </h1>
            <p className="mt-2 max-w-xl text-sm font-medium leading-relaxed text-ink sm:text-base">
              Your day changes. Your workout and meals adapt together.
            </p>
          </header>

          {/* Interactive Canvas Centerpiece (South Indian steel tiffin bowl + amber steam + ripples) */}
          <section
            className="relative flex w-full max-w-[340px] flex-col items-center sm:max-w-[400px]"
            aria-label="Interactive illustration of a warm South Indian steel tiffin bowl with rising steam over ripple rings"
          >
            <canvas
              ref={canvasRef}
              className="h-[205px] w-full select-none sm:h-[235px]"
              aria-hidden="true"
            />
          </section>

          {/* Compact Problem + Real Tanglish Moment */}
          <section className="w-full max-w-xl space-y-5">
            <div className="rounded-xl border border-[#E89A3C]/25 bg-[#181816] px-5 py-4 text-left">
              <p className="text-xs font-medium text-[#E89A3C]">
                7:30 PM in a Chennai hostel. 5 hours of sleep. ₹70 left for dinner.
              </p>
              <div className="mt-3 space-y-2 text-sm leading-relaxed">
                <p className="text-ink-muted">
                  <span className="font-semibold text-ink">You:</span>{" "}
                  &ldquo;Slept 5h, legs sore, 30 min தான் இருக்கு, dinner ₹70 தான்.&rdquo;
                </p>
                <p className="text-ink-muted">
                  <span className="font-semibold text-[#E89A3C]">RIPPLE:</span>{" "}
                  &ldquo;No stress tonight. Lighter 30-min session, nourishing dinner inside ₹70.&rdquo;
                </p>
              </div>
            </div>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={() => triggerExit(onEnterDemo)}
                className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-lg bg-ember px-7 py-3 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover focus:outline-none focus:ring-2 focus:ring-ember/60 focus:ring-offset-2 focus:ring-offset-canvas"
              >
                <span>Try Arun&apos;s Demo</span>
                <ArrowRight className="h-4 w-4" />
              </button>

              <button
                type="button"
                onClick={() => triggerExit(onStartOnboarding)}
                className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-lg bg-surface-inner px-6 py-3 text-sm font-medium text-ink transition hover:bg-surface focus:outline-none focus:ring-2 focus:ring-ink/30"
              >
                Set up my own plan
              </button>
            </div>

            <p className="text-center text-xs text-ink-muted">
              Instant demo session · No account required · Scroll to read more
            </p>
          </section>
        </div>

        {/* Below the fold: Why Rigid Apps Fail, 3 Pillars, Is vs Is Not */}
        <section className="w-full space-y-8 pb-12" aria-labelledby="problem-heading">
          <div className="ripple-card rounded-2xl p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-wider text-ember">
              The problem we are solving
            </p>
            <h2 id="problem-heading" className="mt-2 font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Eating well and training right should not require a huge budget or a perfect day.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-ink-muted sm:text-base">
              Most fitness apps assume a textbook schedule, Western grocery prices, and unlimited energy. When you are a hostel or PG student living on ₹180 a day for food, one bad night of sleep, a packed evening, or a tight week leaves you skipping the day out of guilt. RIPPLE keeps your workout and meals linked so one small update adjusts both safely.
            </p>
          </div>

          {/* 3 Plain-Language Value Pillars */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-sage">
                <Zap className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  One update moves everything
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Change sleep, soreness, time, or budget. Both your workout and meals adjust together right away.
              </p>
            </article>

            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-ember">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  You stay in control
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Speak in Tamil, English, or Tanglish. You review and approve every change before anything is saved.
              </p>
            </article>

            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-ink">
                <Scale className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  Maximum nutrition per rupee
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Missing food details stay marked Unknown, never guessed as zero, with realistic ₹180/day meal plans.
              </p>
            </article>
          </div>

          <div className="ripple-card rounded-2xl p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              What makes it different
            </p>
            <h2 className="mt-2 font-display text-xl font-bold text-ink sm:text-2xl">
              What RIPPLE is, and what it is not
            </h2>
            <div className="mt-4 divide-y divide-hairline text-xs sm:text-sm">
              <div className="hidden grid-cols-2 gap-6 pb-2.5 sm:grid">
                <span className="font-semibold text-sage">What RIPPLE is</span>
                <span className="font-semibold text-ink-muted">What RIPPLE is not</span>
              </div>
              {(
                [
                  [
                    "A living daily planner that adapts your workout and meals together",
                    "A static logbook or a rigid chart that breaks after one busy day",
                  ],
                  [
                    "Maximum nutrition stretched from your real Indian rupee budget",
                    "Expensive imported meal plans built for Western grocery prices",
                  ],
                  [
                    "Safety-first planning that protects you when something hurts",
                    "A guessing chatbot that pushes risky workouts anyway",
                  ],
                  [
                    'Honest "Unknown" whenever food information is missing',
                    "A doctor, a diagnosis tool, or a source of fake deficiency claims",
                  ],
                ] as const
              ).map(([isText, isNotText], idx) => (
                <div key={idx} className="grid grid-cols-1 gap-2 py-3.5 sm:grid-cols-2 sm:gap-6">
                  <div>
                    <span className="mb-0.5 block text-[11px] font-semibold text-sage sm:hidden">
                      What RIPPLE is
                    </span>
                    <p className="text-ink">{isText}</p>
                  </div>
                  <div>
                    <span className="mb-0.5 block text-[11px] font-semibold text-ink-muted sm:hidden">
                      What RIPPLE is not
                    </span>
                    <p className="text-ink-muted">{isNotText}</p>
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-6 flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={() => triggerExit(onEnterDemo)}
                className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-ember px-7 py-2.5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover"
              >
                <span>See how Arun&apos;s day adapts</span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => triggerExit(onStartOnboarding)}
                className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-surface-inner px-6 py-2.5 text-sm font-medium text-ink transition hover:bg-surface"
              >
                Build my own plan
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};
