"""Record a smooth 65s 1280x720 demo video of RIPPLE (real GPU window + exact timeline resampling).

Outputs:
  - demo/ripple_demo_v3.mp4 (never overwrites existing files in demo/)
  - demo/v3_frames/key_01.png ... key_06.png (6 evenly spaced keyframes for visual QA)
"""
from __future__ import annotations

import base64
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "demo"
TMP_DIR = OUT_DIR / "_tmp_v3"
FRAMES_DIR = OUT_DIR / "v3_frames"
FINAL_MP4 = OUT_DIR / "ripple_demo_v3.mp4"
APP_URL = os.environ.get("RIPPLE_URL", "http://localhost:5173")
HEALTH_URL = os.environ.get("RIPPLE_HEALTH_URL", "http://127.0.0.1:8000/api/health")


def check_servers() -> None:
    for url in (APP_URL, HEALTH_URL):
        with urllib.request.urlopen(url, timeout=8) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Server check failed for {url}: HTTP {resp.status}")
            body = resp.read().decode(errors="replace")[:120]
            print(f"OK {url} ({resp.status}) {body!r}")


def glide_click(page, locator, pause_before_ms: int = 350, steps: int = 18) -> bool:
    """Glide the mouse smoothly to a visible element center and click it."""
    if locator.count() == 0:
        return False
    el = locator.first
    try:
        if not el.is_visible():
            return False
        el.scroll_into_view_if_needed(timeout=4000)
        box = el.bounding_box(timeout=4000)
        if not box:
            el.click()
            return True
        tx = box["x"] + box["width"] / 2
        ty = box["y"] + box["height"] / 2
        page.mouse.move(tx, ty, steps=steps)
        page.wait_for_timeout(pause_before_ms)
        page.mouse.click(tx, ty)
        return True
    except Exception:
        return False


def wait_ready(page, timeout_ms: int = 8000) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=timeout_ms)
    except Exception:
        pass
    try:
        page.wait_for_function(
            "() => !document.body.innerText.includes('Loading…') && !document.body.innerText.includes('Loading...')",
            timeout=timeout_ms,
        )
    except Exception:
        pass


def smooth_scroll(page, target_y: int, steps: int = 14, delay_ms: int = 45) -> None:
    start_y = page.evaluate("() => window.scrollY || 0")
    for i in range(1, steps + 1):
        y = start_y + (target_y - start_y) * (i / steps)
        page.evaluate(f"() => window.scrollTo(0, {y:.0f})")
        page.wait_for_timeout(delay_ms)


def close_modal_if_open(page) -> None:
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    close_btn = page.locator("div.fixed.inset-0.z-50 button[aria-label*='close' i]").first
    if close_btn.count() > 0 and close_btn.is_visible():
        glide_click(page, close_btn, pause_before_ms=180, steps=10)
    page.wait_for_timeout(350)


def launch_browser(p):
    env_exe = os.environ.get("CHROMIUM_EXECUTABLE_PATH", "").strip()
    pw_chrome = (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "ms-playwright"
        / "chromium-1259"
        / "chrome-win64"
        / "chrome.exe"
    )
    base_args = [
        "--window-size=1280,780",
        "--disable-dev-shm-usage",
        "--disable-infobars",
    ]
    if env_exe and Path(env_exe).exists():
        exe = env_exe
    elif os.name == "nt" and pw_chrome.exists():
        exe = str(pw_chrome)
    else:
        exe = None
    try:
        kwargs = {"headless": False, "args": base_args}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        print("Browser launched: headless=False (real GPU)")
        return browser
    except Exception as exc:
        print(f"Real GPU launch unavailable ({type(exc).__name__}); falling back to SwiftShader.")
        kwargs = {
            "headless": True,
            "args": base_args
            + [
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist",
            ],
        }
        if exe:
            kwargs["executable_path"] = exe
        return p.chromium.launch(**kwargs)


def record_storyboard() -> tuple[list[tuple[Path, float]], float]:
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    frames: list[tuple[Path, float]] = []
    idx = 0

    with sync_playwright() as p:
        browser = launch_browser(p)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            device_scale_factor=1,
            color_scheme="dark",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)

        def on_frame(params: dict) -> None:
            nonlocal idx
            now = time.monotonic()
            data = params.get("data")
            sid = params.get("sessionId")
            if data:
                fpath = TMP_DIR / f"f_{idx:05d}.jpg"
                fpath.write_bytes(base64.b64decode(data))
                frames.append((fpath, now))
                idx += 1
            if sid is not None:
                try:
                    cdp.send("Page.screencastFrameAck", {"sessionId": sid})
                except Exception:
                    pass

        cdp.on("Page.screencastFrame", on_frame)

        # Pre-warm WebGL & fonts BEFORE starting capture so frame 1 is crisp with zero flash
        print("Pre-warming Welcome 3D hero...")
        page.goto(APP_URL, wait_until="networkidle", timeout=30000)
        page.evaluate("() => document.fonts && document.fonts.ready")
        try:
            page.wait_for_selector("canvas", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(1600)

        t_start = time.monotonic()
        cdp.send(
            "Page.startScreencast",
            {"format": "jpeg", "quality": 90, "maxWidth": 1280, "maxHeight": 720, "everyNthFrame": 1},
        )

        # Shot 1 (0:00–0:08): Welcome hero — 3D brushed-steel tiffin bowl + dumbbell + Tanglish moment
        print("Shot 1 (0:00-0:08): Welcome 3D hero...")
        page.mouse.move(640, 260, steps=10)
        page.wait_for_timeout(1400)
        for mx, my in [(420, 250), (880, 240), (620, 320)]:
            page.mouse.move(mx, my, steps=22)
            page.wait_for_timeout(1100)
        page.wait_for_timeout(1200)

        # Shot 2 (0:08–0:16): Enter Arun's Demo -> calm Living Plan
        print("Shot 2 (0:08-0:16): Entering Arun's Demo -> Living Plan...")
        glide_click(page, page.get_by_role("button", name="Try Arun's Demo"), pause_before_ms=400, steps=20)
        page.wait_for_timeout(2000)
        wait_ready(page)
        page.wait_for_timeout(2800)
        smooth_scroll(page, 220, steps=12, delay_ms=45)
        page.wait_for_timeout(1600)
        smooth_scroll(page, 0, steps=10, delay_ms=40)
        page.wait_for_timeout(700)

        # Shot 3 (0:16–0:28): What-If Cross-Domain Ripple (5h sleep · 30m · ₹60)
        print("Shot 3 (0:16-0:28): What-If Simulator -> 5h sleep · 30m · ₹60...")
        if glide_click(page, page.get_by_role("button", name="Simulate"), pause_before_ms=350, steps=16):
            page.wait_for_timeout(1400)
            preset = page.locator("div.fixed.inset-0.z-50 button:has-text('5h sleep')").first
            if glide_click(page, preset, pause_before_ms=450, steps=16):
                page.wait_for_timeout(1600)
                wait_ready(page)
                page.wait_for_timeout(4500)
            else:
                page.wait_for_timeout(3000)
            close_modal_if_open(page)
        page.wait_for_timeout(800)

        # Shot 4 (0:28–0:38): Real Update & ConfirmCard (or quick ₹70 dinner adaptation)
        print("Shot 4 (0:28-0:38): Real Update -> ConfirmCard / Confirm & Replan...")
        sore_chip = page.locator("button:has-text('5h sleep, sore legs')").first
        if sore_chip.count() > 0 and sore_chip.is_visible():
            glide_click(page, sore_chip, pause_before_ms=350, steps=16)
            page.wait_for_timeout(2600)
            wait_ready(page)
            confirm_btn = page.locator("button:has-text('Confirm & Replan'), button:has-text('Confirm & Log')").first
            if confirm_btn.count() > 0 and confirm_btn.is_visible():
                page.wait_for_timeout(3000)
                glide_click(page, confirm_btn, pause_before_ms=350, steps=16)
                page.wait_for_timeout(2200)
                wait_ready(page)
            else:
                page.wait_for_timeout(2600)
        else:
            budget_chip = page.locator("button:has-text('₹70 dinner')").first
            glide_click(page, budget_chip, pause_before_ms=350, steps=16)
            page.wait_for_timeout(3500)
            wait_ready(page)
        page.wait_for_timeout(1400)

        # Shot 5 (0:38–0:46): Safety Override (R8) via Something hurts chip
        print("Shot 5 (0:38-0:46): Safety Override (R8)...")
        hurt_chip = page.locator("button:has-text('Something hurts')").first
        if hurt_chip.count() > 0 and hurt_chip.is_visible():
            glide_click(page, hurt_chip, pause_before_ms=350, steps=16)
            page.wait_for_timeout(2600)
            wait_ready(page)
            confirm_btn = page.locator("button:has-text('Confirm & Replan'), button:has-text('Confirm & Log')").first
            if confirm_btn.count() > 0 and confirm_btn.is_visible():
                page.wait_for_timeout(2200)
                glide_click(page, confirm_btn, pause_before_ms=350, steps=16)
                page.wait_for_timeout(2200)
                wait_ready(page)
            else:
                page.wait_for_timeout(2400)
        page.wait_for_timeout(1500)

        # Shot 6 (0:46–0:55): Train 50/50 -> Last time cue + tap Done on 1 exercise
        print("Shot 6 (0:46-0:55): Train 50/50 + tap Done...")
        glide_click(page, page.locator('nav button:visible:has-text("Train")'), pause_before_ms=300, steps=18)
        page.wait_for_timeout(1500)
        wait_ready(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(2500)
        done_btn = page.locator("button:has-text('Done')").first
        if glide_click(page, done_btn, pause_before_ms=400, steps=16):
            page.wait_for_timeout(3200)
        else:
            page.wait_for_timeout(2200)

        # Shot 7 (0:55–1:05): Nutrition & Honesty (₹180/day, camera/label scan, NULL != 0)
        print("Shot 7 (0:55-1:05): Nutrition & Honesty...")
        glide_click(page, page.locator('nav button:visible:has-text("Nutrition")'), pause_before_ms=300, steps=18)
        page.wait_for_timeout(1500)
        wait_ready(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(3500)
        smooth_scroll(page, 260, steps=14, delay_ms=45)
        page.wait_for_timeout(3200)

        # Ensure minimum ~60s clip length cleanly
        elapsed = time.monotonic() - t_start
        if elapsed < 62.0:
            extra_ms = int((62.0 - elapsed) * 1000)
            page.wait_for_timeout(extra_ms)

        t_end = time.monotonic()
        try:
            cdp.send("Page.stopScreencast")
        except Exception:
            pass
        page.wait_for_timeout(300)
        context.close()
        browser.close()

    return frames, max(0.1, t_end - t_start)


def encode_mp4_and_keyframes(frames: list[tuple[Path, float]], total_dur: float) -> dict:
    if not frames:
        raise RuntimeError("No screencast frames captured.")
    w, h = 1280, 720
    fps = 24.0
    target_frames = max(1, int(round(total_dur * fps)))

    # Normalize timestamps relative to first frame
    t0 = frames[0][1]
    rel_ts = [f[1] - t0 for f in frames]

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(FINAL_MP4), fourcc, fps, (w, h))
    if not writer.isOpened():
        raise RuntimeError("OpenCV VideoWriter failed to open.")

    # Stream-resample variable-rate CDP frames onto a true constant-24fps real-time timeline
    f_idx = 0
    cached_path: Path | None = None
    cached_img: np.ndarray | None = None
    for out_i in range(target_frames):
        cur_t = out_i / fps
        while f_idx + 1 < len(frames) and rel_ts[f_idx + 1] <= cur_t:
            f_idx += 1
        p = frames[f_idx][0]
        if p != cached_path:
            img = cv2.imread(str(p))
            if img is not None:
                if img.shape[1] != w or img.shape[0] != h:
                    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
                cached_img = img
                cached_path = p
        if cached_img is not None:
            writer.write(cached_img)
    writer.release()

    # Extract 6 evenly spaced keyframes for visual QA
    if FRAMES_DIR.exists():
        shutil.rmtree(FRAMES_DIR, ignore_errors=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(FINAL_MP4))
    fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    rfps = float(cap.get(cv2.CAP_PROP_FPS))
    rw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    rh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    key_indices = [int(round(i * (fc - 1) / 5)) for i in range(6)]
    for k, fi in enumerate(key_indices, start=1):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, frame = cap.read()
        if ok and frame is not None:
            cv2.imwrite(str(FRAMES_DIR / f"key_0{k}.png"), frame)
    cap.release()

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    return {
        "width": rw,
        "height": rh,
        "fps": rfps,
        "frame_count": fc,
        "duration_s": round(fc / max(rfps, 1.0), 2),
        "size_mb": round(size_mb, 2),
        "captured_raw_frames": len(frames),
    }


def main() -> int:
    check_servers()
    try:
        frames, total_dur = record_storyboard()
        print(f"Captured {len(frames)} raw frames over {total_dur:.1f}s. Resampling to 24fps MP4...")
        meta = encode_mp4_and_keyframes(frames, total_dur)
        print(f"SAVED {FINAL_MP4} | {meta}")
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
