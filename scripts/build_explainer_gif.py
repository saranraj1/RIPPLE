"""Render RIPPLE's calm 20s editorial concept explainer as an optimized inline GIF (< 2.5 MB).

Uses local Chromium (exact Plus Jakarta Sans + Noto Sans Tamil shaping) to render deterministic
keyed frames in Warm Chalk & Graphite v4.1, then encodes an optimized adaptive-palette GIF via Pillow.
Also exports 4 beat preview PNGs to brag-output/frames/ for visual inspection.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_GIF = ROOT / "docs" / "screenshots" / "ripple-explainer.gif"
FRAMES_DIR = ROOT / "brag-output" / "frames"

W, H = 960, 540
FPS = 8
DURATION_S = 20.0
TOTAL_FRAMES = int(FPS * DURATION_S)  # 160 frames

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Tamil:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 960px; height: 540px; overflow: hidden;
    background: #111110; color: #F2F0EC;
    font-family: 'Plus Jakarta Sans', 'Noto Sans Tamil', sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .stage { position: relative; width: 960px; height: 540px; overflow: hidden; background: #111110; }

  /* Subtle ambient amber warmth */
  .glow {
    position: absolute; left: 50%; top: 50%;
    width: 680px; height: 420px; transform: translate(-50%, -50%);
    background: radial-gradient(ellipse at center, rgba(232,154,60,0.085) 0%, rgba(232,154,60,0.015) 48%, transparent 72%);
    pointer-events: none;
  }

  /* Concentric ripple rings */
  .ring {
    position: absolute; left: 50%; top: 50%;
    border-radius: 50%;
    border: 1.2px solid rgba(232,154,60,0.22);
    transform: translate(-50%, -50%);
    pointer-events: none;
  }

  /* Beat containers */
  .beat {
    position: absolute; inset: 0;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 48px 64px;
    opacity: 0;
    will-change: opacity, transform;
  }

  .eyebrow {
    font-size: 13px; font-weight: 600; letter-spacing: 0.14em;
    text-transform: uppercase; color: #E89A3C; margin-bottom: 18px;
  }

  h1.title {
    font-size: 46px; font-weight: 800; letter-spacing: -0.025em;
    line-height: 1.12; text-align: center; color: #F2F0EC;
    max-width: 780px;
  }
  .sub {
    margin-top: 20px; font-size: 19px; font-weight: 400;
    color: #A6A29A; text-align: center; letter-spacing: -0.005em;
  }

  /* Beat 2 */
  .quote-card {
    background: #181816; border: 1px solid rgba(232,154,60,0.32);
    border-radius: 16px; padding: 20px 28px; max-width: 760px; width: 100%;
    text-align: center;
  }
  .quote-label {
    font-size: 12px; font-weight: 600; letter-spacing: 0.08em;
    text-transform: uppercase; color: #E89A3C; margin-bottom: 8px;
  }
  .quote-text {
    font-family: 'Plus Jakarta Sans', 'Noto Sans Tamil', sans-serif;
    font-size: 21px; font-weight: 500; line-height: 1.5; color: #F2F0EC;
  }
  .connector {
    width: 340px; height: 42px; margin: 4px 0 6px;
  }
  .split-grid {
    display: grid; grid-template-columns: 1fr 1fr; gap: 20px;
    width: 100%; max-width: 760px;
  }
  .card {
    background: #181816; border: 1px solid rgba(242,240,236,0.09);
    border-radius: 16px; padding: 24px 26px;
  }
  .card-tag {
    font-size: 12px; font-weight: 600; letter-spacing: 0.1em;
    text-transform: uppercase; color: #A6A29A; margin-bottom: 10px;
  }
  .card-tag.amber { color: #E89A3C; }
  .card-big {
    font-size: 32px; font-weight: 700; letter-spacing: -0.02em;
    color: #F2F0EC; font-variant-numeric: tabular-nums;
  }
  .card-big span.arrow { color: #E89A3C; font-weight: 500; margin: 0 6px; }
  .card-note {
    margin-top: 8px; font-size: 15px; line-height: 1.45; color: #A6A29A;
  }

  /* Beat 3 */
  .trust-list {
    display: flex; flex-direction: column; gap: 18px;
    width: 100%; max-width: 760px; margin-top: 8px;
  }
  .trust-card {
    background: #181816; border: 1px solid rgba(242,240,236,0.09);
    border-radius: 16px; padding: 24px 28px;
    display: flex; align-items: center; justify-content: space-between; gap: 24px;
  }
  .trust-title { font-size: 21px; font-weight: 600; color: #F2F0EC; }
  .trust-desc { font-size: 15px; color: #A6A29A; margin-top: 4px; }
  .pill {
    flex-shrink: 0; font-size: 15px; font-weight: 600;
    padding: 8px 16px; border-radius: 999px;
    font-variant-numeric: tabular-nums;
  }
  .pill.chalk {
    background: rgba(242,240,236,0.08); color: #F2F0EC;
    border: 1px solid rgba(242,240,236,0.16);
  }
  .pill.amber {
    background: rgba(232,154,60,0.14); color: #E89A3C;
    border: 1px solid rgba(232,154,60,0.34);
  }

  /* Beat 4 */
  .wordmark-row {
    display: flex; align-items: center; gap: 16px; margin-bottom: 18px;
  }
  .brand-word {
    font-size: 62px; font-weight: 800; letter-spacing: -0.03em; color: #F2F0EC;
  }
  .tagline {
    font-size: 24px; font-weight: 500; color: #C9C5BC; text-align: center;
  }
  .url-pill {
    margin-top: 28px; font-size: 16px; font-weight: 500;
    color: #E89A3C; padding: 8px 20px; border-radius: 999px;
    background: rgba(232,154,60,0.09); border: 1px solid rgba(232,154,60,0.28);
    letter-spacing: 0.01em;
  }

  /* Bottom progress hairline */
  .progress-track {
    position: absolute; left: 0; right: 0; bottom: 0; height: 2px;
    background: rgba(242,240,236,0.06);
  }
  .progress-fill {
    height: 100%; width: 0%; background: #E89A3C; opacity: 0.65;
  }
</style>
</head>
<body>
<div class="stage">
  <div class="glow" id="glow"></div>
  <div class="ring" id="r1"></div>
  <div class="ring" id="r2"></div>
  <div class="ring" id="r3"></div>

  <!-- Beat 1: 0:00–0:04 -->
  <div class="beat" id="b1">
    <div class="eyebrow">Day 9</div>
    <h1 class="title">Most gym resolutions<br/>die on Day 9.</h1>
    <p class="sub" id="b1sub">7:30 PM &middot; 5h sleep &middot; sore legs &middot; 30 min &middot; &#8377;70 left</p>
  </div>

  <!-- Beat 2: 0:04–0:10 -->
  <div class="beat" id="b2">
    <div class="quote-card" id="b2quote">
      <div class="quote-label">One sentence &middot; Tamil-English</div>
      <div class="quote-text">&ldquo;Slept 5h, legs sore, 30 min தான் இருக்கு, dinner ₹70 தான்.&rdquo;</div>
    </div>
    <svg class="connector" viewBox="0 0 340 42" fill="none" id="b2conn">
      <path d="M170 0 C170 20, 42 18, 42 40" stroke="#E89A3C" stroke-opacity="0.55" stroke-width="1.6"/>
      <path d="M170 0 C170 20, 298 18, 298 40" stroke="#E89A3C" stroke-opacity="0.55" stroke-width="1.6"/>
      <circle cx="170" cy="4" r="3.5" fill="#E89A3C"/>
    </svg>
    <div class="split-grid">
      <div class="card" id="b2left">
        <div class="card-tag">Workout</div>
        <div class="card-big">60m<span class="arrow">&rarr;</span>30m</div>
        <div class="card-note">Shoulder &amp; legs protected (R8 &gt; R11)</div>
      </div>
      <div class="card" id="b2right">
        <div class="card-tag amber">Dinner</div>
        <div class="card-big">&#8377;120<span class="arrow">&rarr;</span>&#8377;70</div>
        <div class="card-note">Real hostel meal, approx pricing</div>
      </div>
    </div>
  </div>

  <!-- Beat 3: 0:10–0:15 -->
  <div class="beat" id="b3">
    <div class="eyebrow">Honest, not reckless</div>
    <h1 class="title" style="font-size:38px; margin-bottom:22px;">No guessing. No wasted food.</h1>
    <div class="trust-list">
      <div class="trust-card" id="b3c1">
        <div>
          <div class="trust-title">Missing food data stays Unknown</div>
          <div class="trust-desc">Never coerced to zero. Fake deficiency claims stay blocked.</div>
        </div>
        <span class="pill chalk">NULL &ne; 0</span>
      </div>
      <div class="trust-card" id="b3c2">
        <div>
          <div class="trust-title">Work around hostel mess food</div>
          <div class="trust-desc">Snap the menu and add the cheapest protein instead of replacing it.</div>
        </div>
        <span class="pill amber">Boiled Egg &middot; &approx;&#8377;12</span>
      </div>
    </div>
  </div>

  <!-- Beat 4: 0:15–0:20 -->
  <div class="beat" id="b4">
    <div class="wordmark-row">
      <svg width="56" height="56" viewBox="0 0 56 56" fill="none">
        <path d="M6 28 C14 14, 22 42, 28 28 C34 14, 42 42, 50 28" stroke="#E89A3C" stroke-width="4.2" stroke-linecap="round"/>
      </svg>
      <div class="brand-word">RIPPLE</div>
    </div>
    <div class="tagline">Your day changes. Your fitness plan adapts.</div>
    <div class="url-pill">ripple-hj5b.onrender.com</div>
  </div>

  <div class="progress-track"><div class="progress-fill" id="pfill"></div></div>
</div>

<script>
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function easeOut(x) { return 1 - Math.pow(1 - clamp(x, 0, 1), 3); }
function fadeWindow(t, start, end, fi, fo) {
  if (t <= start || t >= end) return 0;
  const a = easeOut((t - start) / fi);
  const b = easeOut((end - t) / fo);
  return Math.min(a, b);
}

window.setFrameTime = function(t) {
  // Concentric slow ripple rings (gentle breathing motion)
  const rings = [
    { el: document.getElementById('r1'), off: 0.0, base: 180, span: 420 },
    { el: document.getElementById('r2'), off: 0.33, base: 180, span: 420 },
    { el: document.getElementById('r3'), off: 0.66, base: 180, span: 420 },
  ];
  const ringWeight = t >= 15 ? 1.15 : (t < 4 ? 0.95 : 0.45);
  for (const r of rings) {
    const p = ((t * 0.14) + r.off) % 1;
    const sz = r.base + p * r.span;
    const alpha = Math.pow(1 - p, 1.55) * 0.24 * ringWeight;
    r.el.style.width = sz + 'px';
    r.el.style.height = (sz * 0.62) + 'px';
    r.el.style.borderColor = `rgba(232,154,60,${alpha.toFixed(3)})`;
  }

  // Progress bar
  document.getElementById('pfill').style.width = ((clamp(t / 20, 0, 1)) * 100).toFixed(2) + '%';

  // Beat 1: 0.0 – 4.2s
  const b1 = fadeWindow(t, 0.0, 4.15, 0.55, 0.45);
  const b1El = document.getElementById('b1');
  b1El.style.opacity = b1.toFixed(3);
  b1El.style.transform = `translateY(${((1 - easeOut(t / 0.7)) * 12).toFixed(1)}px)`;
  document.getElementById('b1sub').style.opacity = easeOut((t - 0.55) / 0.65).toFixed(3);

  // Beat 2: 4.0 – 10.2s
  const b2 = fadeWindow(t, 3.95, 10.15, 0.45, 0.45);
  const b2El = document.getElementById('b2');
  b2El.style.opacity = b2.toFixed(3);
  document.getElementById('b2quote').style.opacity = easeOut((t - 4.05) / 0.5).toFixed(3);
  document.getElementById('b2quote').style.transform = `translateY(${((1 - easeOut((t - 4.05) / 0.55)) * 10).toFixed(1)}px)`;
  document.getElementById('b2conn').style.opacity = easeOut((t - 4.85) / 0.45).toFixed(3);
  const l = easeOut((t - 5.15) / 0.55);
  const rgt = easeOut((t - 5.45) / 0.55);
  const lEl = document.getElementById('b2left');
  const rEl = document.getElementById('b2right');
  lEl.style.opacity = l.toFixed(3);
  lEl.style.transform = `translateY(${((1 - l) * 14).toFixed(1)}px)`;
  rEl.style.opacity = rgt.toFixed(3);
  rEl.style.transform = `translateY(${((1 - rgt) * 14).toFixed(1)}px)`;

  // Beat 3: 10.0 – 15.2s
  const b3 = fadeWindow(t, 9.95, 15.15, 0.45, 0.45);
  document.getElementById('b3').style.opacity = b3.toFixed(3);
  const c1 = easeOut((t - 10.25) / 0.55);
  const c2 = easeOut((t - 10.75) / 0.55);
  const c1El = document.getElementById('b3c1');
  const c2El = document.getElementById('b3c2');
  c1El.style.opacity = c1.toFixed(3);
  c1El.style.transform = `translateY(${((1 - c1) * 12).toFixed(1)}px)`;
  c2El.style.opacity = c2.toFixed(3);
  c2El.style.transform = `translateY(${((1 - c2) * 12).toFixed(1)}px)`;

  // Beat 4: 15.0 – 20.0s (holds calmly until the end)
  const b4 = clamp(easeOut((t - 15.0) / 0.65), 0, 1);
  const b4El = document.getElementById('b4');
  b4El.style.opacity = b4.toFixed(3);
  b4El.style.transform = `translateY(${((1 - b4) * 12).toFixed(1)}px)`;
};
window.setFrameTime(0);
</script>
</body>
</html>
"""


def main() -> int:
    if FRAMES_DIR.exists():
        shutil.rmtree(FRAMES_DIR, ignore_errors=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    OUT_GIF.parent.mkdir(parents=True, exist_ok=True)

    env_exe = os.environ.get("CHROMIUM_EXECUTABLE_PATH", "").strip()
    pw_chrome = (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "ms-playwright"
        / "chromium-1259"
        / "chrome-win64"
        / "chrome.exe"
    )
    launch_kwargs: dict = {"headless": True, "args": ["--disable-dev-shm-usage"]}
    if env_exe and Path(env_exe).exists():
        launch_kwargs["executable_path"] = env_exe
    elif os.name == "nt" and pw_chrome.exists():
        launch_kwargs["executable_path"] = str(pw_chrome)

    pil_frames: list[Image.Image] = []
    preview_times = {2.2: "beat1.png", 7.2: "beat2.png", 12.6: "beat3.png", 17.8: "beat4.png"}

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.set_content(HTML, wait_until="networkidle")
        page.evaluate("() => document.fonts && document.fonts.ready")
        page.wait_for_timeout(400)

        for i in range(TOTAL_FRAMES):
            t = i / FPS
            page.evaluate(f"window.setFrameTime({t:.3f})")
            png_bytes = page.screenshot(type="png")
            import io
            img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
            # Quantize each frame cleanly against a compact dark-studio palette for crisp text & < 2.5 MB size
            q = img.quantize(colors=48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            pil_frames.append(q)

            for pt, name in preview_times.items():
                if abs(t - pt) < (0.5 / FPS):
                    img.save(FRAMES_DIR / name)
        browser.close()

    # Exact 20.0s duration -> 125 ms per frame at 8 fps
    pil_frames[0].save(
        OUT_GIF,
        save_all=True,
        append_images=pil_frames[1:],
        duration=int(1000 / FPS),
        loop=0,
        optimize=True,
    )
    size_mb = OUT_GIF.stat().st_size / (1024 * 1024)
    print(f"SAVED {OUT_GIF} | {W}x{H} @ {FPS}fps | {TOTAL_FRAMES} frames ({DURATION_S:.1f}s) | {size_mb:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
