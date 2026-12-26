"""Record a crisp 1280x720 MP4 demo video of the current RIPPLE app using Chrome CDP screencast + ffmpeg."""
from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "demo"
TMP_DIR = OUT_DIR / "_tmp_frames"
FINAL_MP4 = OUT_DIR / "ripple_demo_v2.mp4"
APP_URL = os.environ.get("RIPPLE_URL", "http://localhost:5173")

FFMPEG_EXE = (
    Path(os.environ.get("LOCALAPPDATA", ""))
    / "ms-playwright"
    / "ffmpeg-1013"
    / "ffmpeg-win64.exe"
)


def wait_for_data(page, timeout_ms: int = 8000) -> None:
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


def smooth_scroll(page, y: int, steps: int = 10, delay_ms: int = 80) -> None:
    start = page.evaluate("() => window.scrollY || 0")
    for i in range(1, steps + 1):
        target = start + (y - start) * (i / steps)
        page.evaluate(f"() => window.scrollTo(0, {target:.0f})")
        page.wait_for_timeout(delay_ms)


def click_sidebar(page, label: str) -> None:
    page.locator(f'nav button:visible:has-text("{label}")').first.click()
    page.wait_for_timeout(900)
    wait_for_data(page)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(400)


def record_frames() -> tuple[list[tuple[Path, float]], float]:
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    frames: list[tuple[Path, float]] = []
    frame_idx = 0
    rec_start = 0.0

    with sync_playwright() as p:
        launch_kwargs: dict = {
            "headless": True,
            "args": [
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist",
                "--disable-dev-shm-usage",
            ],
        }
        pw_chrome = (
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "ms-playwright"
            / "chromium-1259"
            / "chrome-win64"
            / "chrome.exe"
        )
        if pw_chrome.exists():
            launch_kwargs["executable_path"] = str(pw_chrome)
        else:
            launch_kwargs["channel"] = "msedge"

        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            device_scale_factor=1,
            color_scheme="dark",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)

        def on_frame(params: dict) -> None:
            nonlocal frame_idx
            now = time.monotonic()
            data = params.get("data")
            session_id = params.get("sessionId")
            if data:
                fpath = TMP_DIR / f"frame_{frame_idx:05d}.jpg"
                fpath.write_bytes(base64.b64decode(data))
                frames.append((fpath, now))
                frame_idx += 1
            if session_id is not None:
                try:
                    cdp.send("Page.screencastFrameAck", {"sessionId": session_id})
                except Exception:
                    pass

        cdp.on("Page.screencastFrame", on_frame)

        print(f"1. Loading {APP_URL} (Welcome 3D hero)...")
        page.goto(APP_URL, wait_until="networkidle", timeout=30000)
        page.evaluate("() => document.fonts && document.fonts.ready")
        try:
            page.wait_for_selector("canvas", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(1800)

        # Start real-time screencast once initial page & WebGL are ready
        rec_start = time.monotonic()
        cdp.send(
            "Page.startScreencast",
            {"format": "jpeg", "quality": 88, "maxWidth": 1280, "maxHeight": 720, "everyNthFrame": 1},
        )

        # Gentle pointer parallax sweep across the 3D steel tiffin bowl
        page.wait_for_timeout(1800)
        for mx, my in [(380, 260), (900, 250), (640, 340)]:
            page.mouse.move(mx, my, steps=10)
            page.wait_for_timeout(650)
        page.wait_for_timeout(1100)

        print("2. Entering Arun's Demo -> Living Plan...")
        page.get_by_role("button", name="Try Arun's Demo").first.click()
        page.wait_for_timeout(2200)
        wait_for_data(page)
        page.wait_for_timeout(1600)
        smooth_scroll(page, 280, steps=8, delay_ms=90)
        page.wait_for_timeout(1500)
        smooth_scroll(page, 0, steps=6, delay_ms=80)
        page.wait_for_timeout(700)

        print("3. Opening What-If Simulator preset (5h sleep · 30m · ₹60)...")
        sim_btn = page.get_by_role("button", name="Simulate").first
        if sim_btn.is_visible():
            sim_btn.click()
            page.wait_for_timeout(1100)
            preset = page.locator("div.fixed.inset-0.z-50 button:has-text('5h sleep')").first
            if preset.count() > 0 and preset.is_visible():
                preset.click()
                page.wait_for_timeout(1200)
                wait_for_data(page)
                page.wait_for_timeout(2600)
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)
            close_btn = page.locator("div.fixed.inset-0.z-50 button[aria-label*='close' i]").first
            if close_btn.count() > 0 and close_btn.is_visible():
                close_btn.click()
            page.wait_for_timeout(500)

        print("4. Train tab (Last time cues + How to drawer)...")
        click_sidebar(page, "Train")
        page.wait_for_timeout(2200)
        how_to = page.locator("button:has-text('How to')").first
        if how_to.count() > 0 and how_to.is_visible():
            how_to.click()
            page.wait_for_timeout(2400)
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)
            close_btn = page.locator("div.fixed.inset-0.z-50 button[aria-label*='close' i]").first
            if close_btn.count() > 0 and close_btn.is_visible():
                close_btn.click()
            page.wait_for_timeout(500)

        print("5. Nutrition tab...")
        click_sidebar(page, "Nutrition")
        page.wait_for_timeout(2200)
        smooth_scroll(page, 240, steps=6, delay_ms=90)
        page.wait_for_timeout(1600)

        print("6. Progress tab...")
        click_sidebar(page, "Progress")
        page.wait_for_timeout(2600)

        print("7. Profile tab...")
        click_sidebar(page, "Profile")
        page.wait_for_timeout(2200)
        smooth_scroll(page, 240, steps=6, delay_ms=90)
        page.wait_for_timeout(1500)

        rec_end = time.monotonic()
        try:
            cdp.send("Page.stopScreencast")
        except Exception:
            pass
        page.wait_for_timeout(300)
        context.close()
        browser.close()

    return frames, max(0.1, rec_end - rec_start)


def encode_mp4(frames: list[tuple[Path, float]], total_dur: float) -> None:
    if not frames:
        raise RuntimeError("No screencast frames were captured.")
    if not FFMPEG_EXE.exists():
        raise FileNotFoundError(f"ffmpeg not found at {FFMPEG_EXE}")

    concat_path = TMP_DIR / "frames.txt"
    lines: list[str] = []
    for i, (fpath, ts) in enumerate(frames):
        if i + 1 < len(frames):
            dur = max(0.03, min(2.0, frames[i + 1][1] - ts))
        else:
            dur = 0.8
        escaped = str(fpath).replace("\\", "/")
        lines.append(f"file '{escaped}'")
        lines.append(f"duration {dur:.4f}")
    # Concat demuxer quirk: repeat last file entry
    last_escaped = str(frames[-1][0]).replace("\\", "/")
    lines.append(f"file '{last_escaped}'")
    concat_path.write_text("\n".join(lines), encoding="utf-8")

    cmd = [
        str(FFMPEG_EXE),
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_path),
        "-vsync",
        "vfr",
        "-vf",
        "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=#111110",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "24",
        "-movflags",
        "+faststart",
        str(FINAL_MP4),
    ]
    print(f"Encoding {len(frames)} frames (~{total_dur:.1f}s) -> {FINAL_MP4.name}...")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stderr[-1200:])
        raise RuntimeError(f"ffmpeg failed with exit code {proc.returncode}")


def main() -> int:
    t0 = time.time()
    frames, total_dur = record_frames()
    print(f"Captured {len(frames)} frames over {total_dur:.1f}s.")
    encode_mp4(frames, total_dur)
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    print(f"Saved {FINAL_MP4} ({size_mb:.2f} MB) in {time.time() - t0:.1f}s total.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
