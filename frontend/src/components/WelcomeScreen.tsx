import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, Scale, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { RippleWaves } from "./RippleWaves";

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

function buildDumbbellDiscs(): Array<{ x: number; radius: number; thick: number; inner?: boolean }> {
  return [
    // Left plates (outer -> inner)
    { x: -64, radius: 22, thick: 7 },
    { x: -53, radius: 33, thick: 9 },
    { x: -43, radius: 28, thick: 6, inner: true },
    // Right plates (inner -> outer)
    { x: 43, radius: 28, thick: 6, inner: true },
    { x: 53, radius: 33, thick: 9 },
    { x: 64, radius: 22, thick: 7 },
  ];
}

const DUMBBELL_DISCS = buildDumbbellDiscs();

const MACRO_ARCS = [
  { start: 0.08, end: 2.02, color: "rgba(138, 184, 112, 0.94)", glow: "rgba(138, 184, 112, 0.35)", label: "PROTEIN" },
  { start: 2.28, end: 4.18, color: "rgba(234, 216, 183, 0.90)", glow: "rgba(234, 216, 183, 0.28)", label: "CARBS" },
  { start: 4.44, end: 6.10, color: "rgba(230, 164, 76, 0.95)", glow: "rgba(230, 164, 76, 0.38)", label: "FAT" },
];

export const WelcomeScreen: React.FC<Props> = ({ onEnterDemo, onStartOnboarding, onClose }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pointerRef = useRef({ tx: 0, ty: 0, x: 0, y: 0 });
  const exitingRef = useRef(false);
  const exitStartRef = useRef(0);
  const exitTimerRef = useRef<number | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const onEnterDemoRef = useRef(onEnterDemo);
  onEnterDemoRef.current = onEnterDemo;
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
      const cy = height / 2;
      const baseScale = Math.min(width / 330, height / 225);
      const scale = baseScale * (1 + easePortal * 1.9);

      // Ambient sage/ember core halo
      const haloR = 115 * scale;
      const halo = ctx.createRadialGradient(cx, cy, 4, cx, cy, haloR);
      halo.addColorStop(0, `rgba(138, 184, 112, ${0.22 * (1 - easePortal * 0.5)})`);
      halo.addColorStop(0.5, `rgba(230, 164, 76, ${0.07 * (1 - easePortal * 0.6)})`);
      halo.addColorStop(1, "rgba(7, 14, 11, 0)");
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
      ctx.fill();

      // Subtle concentric ripple rings pulsing under the centerpiece
      const ringCount = 3;
      for (let i = 0; i < ringCount; i++) {
        const phase = prefersReduced
          ? 0.25 + i * 0.26
          : ((elapsed * 0.36 + i / ringCount + easePortal * 0.6) % 1);
        const rxRing = (54 + phase * 118) * scale * (1 + easePortal * 0.5);
        const ryRing = rxRing * 0.36;
        const alpha = Math.max(0, (1 - phase) ** 1.65) * 0.28 * (1 + easePortal * 0.8);
        ctx.strokeStyle = i % 2 === 0
          ? `rgba(138, 184, 112, ${Math.min(0.6, alpha)})`
          : `rgba(234, 216, 183, ${Math.min(0.5, alpha)})`;
        ctx.lineWidth = 1.25;
        ctx.beginPath();
        ctx.ellipse(cx, cy + 20 * baseScale, rxRing, ryRing, 0, 0, Math.PI * 2);
        ctx.stroke();
      }

      const items: RenderItem[] = [];

      // Camera rotation for the dumbbell
      const dbRy = (prefersReduced ? -0.45 : elapsed * 0.42) + ptr.x * 0.45;
      const dbRx = 0.26 + (prefersReduced ? 0 : Math.sin(elapsed * 0.7) * 0.08) + ptr.y * 0.32;
      const dbRz = -0.18;
      const floatY = prefersReduced ? 0 : Math.sin(elapsed * 1.45) * 5;

      // 1. Dumbbell central bar (depth-sampled segments)
      const barSegs = 12;
      for (let i = 0; i < barSegs; i++) {
        const xA = -68 + (136 * i) / barSegs;
        const xB = -68 + (136 * (i + 1)) / barSegs;
        const pA = rotate3D({ x: xA, y: floatY, z: 0 }, dbRx, dbRy, dbRz);
        const pB = rotate3D({ x: xB, y: floatY, z: 0 }, dbRx, dbRy, dbRz);
        const prA = project3D(pA, cx, cy, scale);
        const prB = project3D(pB, cx, cy, scale);
        const avgZ = (pA.z + pB.z) / 2;
        const isGrip = Math.abs((xA + xB) / 2) < 28;
        items.push({
          depth: avgZ,
          draw: (c) => {
            c.strokeStyle = isGrip ? "rgba(234, 216, 183, 0.88)" : "rgba(182, 168, 140, 0.75)";
            c.lineWidth = (isGrip ? 8.5 : 6.2) * ((prA.s + prB.s) / 2);
            c.lineCap = "round";
            c.beginPath();
            c.moveTo(prA.sx, prA.sy);
            c.lineTo(prB.sx, prB.sy);
            c.stroke();
            if (isGrip) {
              // Subtle specular top line
              c.strokeStyle = "rgba(255, 248, 230, 0.42)";
              c.lineWidth = 1.6 * prA.s;
              c.beginPath();
              c.moveTo(prA.sx, prA.sy - 2.2 * prA.s);
              c.lineTo(prB.sx, prB.sy - 2.2 * prB.s);
              c.stroke();
            }
          },
        });
      }

      // 2. Dumbbell weight plates (beveled 3D rings)
      const discPts = 20;
      for (const disc of DUMBBELL_DISCS) {
        for (const side of [-disc.thick / 2, disc.thick / 2]) {
          const pts: Array<{ sx: number; sy: number; z: number }> = [];
          let sumZ = 0;
          for (let k = 0; k < discPts; k++) {
            const ang = (k / discPts) * Math.PI * 2;
            const local: Vec3 = {
              x: disc.x + side,
              y: floatY + Math.cos(ang) * disc.radius,
              z: Math.sin(ang) * disc.radius,
            };
            const r = rotate3D(local, dbRx, dbRy, dbRz);
            const pr = project3D(r, cx, cy, scale);
            pts.push({ sx: pr.sx, sy: pr.sy, z: r.z });
            sumZ += r.z;
          }
          const avgZ = sumZ / discPts;
          const isOuterEdge = side > 0 === (disc.x > 0);
          items.push({
            depth: avgZ,
            draw: (c) => {
              c.beginPath();
              pts.forEach((pt, idx) => (idx === 0 ? c.moveTo(pt.sx, pt.sy) : c.lineTo(pt.sx, pt.sy)));
              c.closePath();

              // Rich Forest-Obsidian brushed metallic plate gradient
              const minX = Math.min(...pts.map((p) => p.sx));
              const maxX = Math.max(...pts.map((p) => p.sx));
              const minY = Math.min(...pts.map((p) => p.sy));
              const maxY = Math.max(...pts.map((p) => p.sy));
              const grad = c.createLinearGradient(minX, minY, maxX, maxY);
              if (disc.inner) {
                grad.addColorStop(0, "rgba(42, 62, 50, 0.96)");
                grad.addColorStop(1, "rgba(15, 26, 21, 0.98)");
              } else {
                grad.addColorStop(0, "rgba(52, 74, 60, 0.95)");
                grad.addColorStop(0.55, "rgba(19, 32, 26, 0.98)");
                grad.addColorStop(1, "rgba(10, 18, 14, 0.99)");
              }
              c.fillStyle = grad;
              c.fill();

              c.strokeStyle = isOuterEdge
                ? "rgba(234, 216, 183, 0.72)"
                : "rgba(138, 184, 112, 0.45)";
              c.lineWidth = isOuterEdge ? 1.6 * scale : 1.1 * scale;
              c.stroke();
            },
          });
        }
      }

      // 3. Orbiting 3D Macro / Nutrient Ring (passes behind AND in front of dumbbell!)
      const orbitRx = 0.56 + ptr.y * 0.18;
      const orbitRy = (prefersReduced ? 0.25 : elapsed * 0.55) + ptr.x * 0.35;
      const orbitRz = -0.22;
      const orbitRadius = 114;

      // Guide hairline ellipse segments
      const guideSegs = 40;
      for (let i = 0; i < guideSegs; i++) {
        const a1 = (i / guideSegs) * Math.PI * 2;
        const a2 = ((i + 1) / guideSegs) * Math.PI * 2;
        const p1 = rotate3D({ x: Math.cos(a1) * orbitRadius, y: 0, z: Math.sin(a1) * orbitRadius }, orbitRx, orbitRy, orbitRz);
        const p2 = rotate3D({ x: Math.cos(a2) * orbitRadius, y: 0, z: Math.sin(a2) * orbitRadius }, orbitRx, orbitRy, orbitRz);
        const pr1 = project3D(p1, cx, cy, scale);
        const pr2 = project3D(p2, cx, cy, scale);
        const avgZ = (p1.z + p2.z) / 2;
        items.push({
          depth: avgZ,
          draw: (c) => {
            c.strokeStyle = avgZ < 0 ? "rgba(234, 216, 183, 0.22)" : "rgba(234, 216, 183, 0.08)";
            c.lineWidth = 1;
            c.beginPath();
            c.moveTo(pr1.sx, pr1.sy);
            c.lineTo(pr2.sx, pr2.sy);
            c.stroke();
          },
        });
      }

      // Luminous macro arcs (Protein / Carbs / Fat)
      const arcSegs = 16;
      for (const arc of MACRO_ARCS) {
        for (let i = 0; i < arcSegs; i++) {
          const a1 = arc.start + ((arc.end - arc.start) * i) / arcSegs;
          const a2 = arc.start + ((arc.end - arc.start) * (i + 1)) / arcSegs;
          const p1 = rotate3D({ x: Math.cos(a1) * orbitRadius, y: 0, z: Math.sin(a1) * orbitRadius }, orbitRx, orbitRy, orbitRz);
          const p2 = rotate3D({ x: Math.cos(a2) * orbitRadius, y: 0, z: Math.sin(a2) * orbitRadius }, orbitRx, orbitRy, orbitRz);
          const pr1 = project3D(p1, cx, cy, scale);
          const pr2 = project3D(p2, cx, cy, scale);
          const avgZ = (p1.z + p2.z) / 2;
          const frontBoost = avgZ < 0 ? 1 : 0.42;
          items.push({
            depth: avgZ,
            draw: (c) => {
              c.save();
              c.globalAlpha = frontBoost * (1 - easePortal * 0.4);
              c.strokeStyle = arc.color;
              c.lineWidth = (avgZ < 0 ? 4.4 : 2.8) * ((pr1.s + pr2.s) / 2);
              c.lineCap = "round";
              if (avgZ < 0) {
                c.shadowColor = arc.glow;
                c.shadowBlur = 10;
              }
              c.beginPath();
              c.moveTo(pr1.sx, pr1.sy);
              c.lineTo(pr2.sx, pr2.sy);
              c.stroke();
              c.restore();
            },
          });
        }

        // Orbiting leading nutrient bead on each macro arc
        const beadA = arc.end;
        const bp = rotate3D({ x: Math.cos(beadA) * orbitRadius, y: 0, z: Math.sin(beadA) * orbitRadius }, orbitRx, orbitRy, orbitRz);
        const bpr = project3D(bp, cx, cy, scale);
        items.push({
          depth: bp.z - 0.5,
          draw: (c) => {
            c.save();
            c.globalAlpha = (bp.z < 0 ? 1 : 0.5) * (1 - easePortal * 0.3);
            c.fillStyle = arc.color;
            c.shadowColor = arc.glow;
            c.shadowBlur = 12;
            c.beginPath();
            c.arc(bpr.sx, bpr.sy, (bp.z < 0 ? 4.2 : 2.8) * bpr.s, 0, Math.PI * 2);
            c.fill();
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
      className={`fixed inset-0 z-50 overflow-y-auto bg-canvas text-ink transition-opacity duration-500 ${
        exiting ? "pointer-events-none opacity-0" : "opacity-100"
      }`}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      role="dialog"
      aria-modal="true"
      aria-label="Welcome to RIPPLE"
    >
      <RippleWaves />

      {/* Ambient editorial top vignette */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_top,rgba(138,184,112,0.10),transparent_58%)]"
      />

      <main
        className={`relative z-10 mx-auto flex min-h-screen w-full max-w-5xl flex-col items-center justify-center gap-4 px-4 py-5 transition-transform duration-500 sm:gap-5 sm:px-8 sm:py-6 ${
          exiting ? "scale-[1.06]" : "scale-100"
        }`}
      >
        {/* Top eyebrow */}
        <header className="flex flex-col items-center text-center">
          <p className="inline-flex items-center gap-2 rounded-full border border-hairline bg-surface/80 px-3.5 py-1 text-[10px] font-semibold uppercase tracking-[0.22em] text-ink-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-sage" aria-hidden="true" />
            Nutrition × Training × Recovery
          </p>

          <h1 className="mt-3 font-display text-5xl font-semibold italic tracking-[0.06em] text-champagne sm:text-6xl lg:text-7xl">
            RIPPLE
          </h1>
          <p className="mt-1.5 max-w-md text-sm leading-relaxed text-ink-muted sm:text-base">
            Your day changes. Your fitness plan adapts.
          </p>
        </header>

        {/* Interactive 3D Canvas Centerpiece (Dumbbell + Orbiting Macro Ring) */}
        <section
          className="relative flex w-full max-w-[320px] flex-col items-center sm:max-w-[400px]"
          aria-label="Interactive 3D illustration linking strength training and macro nutrition"
        >
          <canvas
            ref={canvasRef}
            className="h-[180px] w-full select-none sm:h-[210px]"
            aria-hidden="true"
          />
          <div className="mt-0.5 flex flex-wrap items-center justify-center gap-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-sage" aria-hidden="true" />
              Protein
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-champagne" aria-hidden="true" />
              Carbs
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-ember" aria-hidden="true" />
              Fat
            </span>
          </div>
        </section>

        {/* 3-Card "Why RIPPLE ≠ Typical Fitness AI" Strip */}
        <section className="w-full space-y-4">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3 sm:gap-3.5">
            <article className="ripple-card rounded-2xl p-3.5 sm:p-4">
              <div className="mb-2.5 flex items-center gap-2 text-sage">
                <Zap className="h-4 w-4 shrink-0" />
                <h2 className="text-xs font-semibold uppercase tracking-[0.14em] text-champagne">
                  Cross-Domain Ripple
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                One update — sleep, soreness, time, or budget — bends both your workout and meals from one{" "}
                <span className="font-mono text-[11px] text-ink">snapshot_hash</span>.
              </p>
            </article>

            <article className="ripple-card rounded-2xl p-3.5 sm:p-4">
              <div className="mb-2 flex items-center gap-2 text-ember">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <h2 className="text-xs font-semibold uppercase tracking-[0.14em] text-champagne">
                  AI Parses, Code Decides
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Sarvam listens and speaks. Deterministic <span className="text-ink">R1–R11</span> safety rules and{" "}
                <span className="text-ink">ConfirmCard</span> gate every change.
              </p>
            </article>

            <article className="ripple-card rounded-2xl p-3.5 sm:p-4">
              <div className="mb-2 flex items-center gap-2 text-champagne">
                <Scale className="h-4 w-4 shrink-0" />
                <h2 className="text-xs font-semibold uppercase tracking-[0.14em] text-champagne">
                  Epistemically Honest
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Missing nutrients stay <span className="font-mono text-[11px] text-ink">NULL</span> (never zero), with{" "}
                <span className="text-ink">₹180/day</span> hostel &amp; mess meal math.
              </p>
            </article>
          </div>

          {/* Primary & Secondary CTAs */}
          <div className="flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
            <button
              type="button"
              onClick={() => triggerExit(onEnterDemo)}
              className="ember-glow inline-flex min-h-[48px] items-center justify-center gap-2 rounded-full bg-ember px-7 py-3 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover focus:outline-none focus:ring-2 focus:ring-ember/60 focus:ring-offset-2 focus:ring-offset-canvas"
            >
              <Sparkles className="h-4 w-4" />
              <span>Try Live Demo (Arun)</span>
              <ArrowRight className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => triggerExit(onStartOnboarding)}
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-full border border-hairline bg-surface px-6 py-3 text-sm font-medium text-champagne transition hover:border-ember/55 hover:text-ink focus:outline-none focus:ring-2 focus:ring-champagne/40"
            >
              Set up my own plan
            </button>
          </div>

          <p className="text-center text-[11px] text-ink-muted">
            Instant synthetic demo · No login required · Built with Sarvam AI
          </p>
        </section>
      </main>
    </div>
  );
};
