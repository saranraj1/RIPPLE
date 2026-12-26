"""Capture 6 mobile-view (390x844 @ 2x) RIPPLE screenshots and build a 5-phone showcase JPEG."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "screenshots" / "mobile"
SHOWCASE_PATH = ROOT / "docs" / "screenshots" / "mobile-showcase.jpg"
APP_URL = os.environ.get("RIPPLE_URL", "http://localhost:5173")


def check_overflow(page, label: str) -> int:
    info = page.evaluate(
        "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
    )
    overflow = max(0, int(info["sw"]) - int(info["iw"]))
    status = "OK" if overflow == 0 else f"OVERFLOW +{overflow}px"
    print(f"  [overflow] {label}: scrollWidth={info['sw']} innerWidth={info['iw']} ({status})")
    return overflow


def click_nav(page, name: str) -> None:
    """Click a visible navigation button by accessible name (handles mobile bottom bar vs desktop rail)."""
    loc = page.locator(f'nav button:visible:has-text("{name}")').first
    loc.click()
    page.wait_for_timeout(1200)
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(400)


def capture_screenshots() -> list[str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    console_issues: list[str] = []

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
        chrome_exe = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        pw_chrome = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1259" / "chrome-win64" / "chrome.exe"
        if pw_chrome.exists():
            launch_kwargs["executable_path"] = str(pw_chrome)
        elif chrome_exe.exists():
            launch_kwargs["executable_path"] = str(chrome_exe)
        else:
            launch_kwargs["channel"] = "msedge"

        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            color_scheme="dark",
        )
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_issues.append(f"[{msg.type}] {msg.text}")
            if msg.type in ("error", "warning")
            and "favicon" not in msg.text.lower()
            and "DevTools" not in msg.text
            else None,
        )
        page.on("pageerror", lambda err: console_issues.append(f"[pageerror] {err}"))

        print(f"Opening {APP_URL} ...")
        page.goto(APP_URL, wait_until="networkidle", timeout=30000)
        page.evaluate("() => document.fonts && document.fonts.ready")

        # 1. Welcome screen — wait for lazy Three.js WebGL canvas to mount and draw frames
        try:
            page.wait_for_selector("canvas", timeout=15000)
        except Exception:
            print("  [warn] No <canvas> appeared on Welcome screen within 15s")
        # Give Three.js + RoomEnvironment PMREM + shaders time to render under SwiftShader
        page.wait_for_timeout(3200)
        page.screenshot(path=str(OUT_DIR / "01-welcome.png"), full_page=False)
        print("Saved 01-welcome.png")
        check_overflow(page, "01-welcome")

        # 2. Living Plan — click "Try Arun's Demo"
        demo_btn = page.get_by_role("button", name="Try Arun's Demo").first
        demo_btn.click()
        page.wait_for_timeout(2000)
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        page.wait_for_timeout(800)
        greeting = page.evaluate(
            "() => { const h = document.querySelector('h1'); return h ? h.innerText.trim() : ''; }"
        )
        print(f"  [greeting] h1 = {greeting!r}")
        page.screenshot(path=str(OUT_DIR / "02-living-plan.png"), full_page=False)
        print("Saved 02-living-plan.png")
        check_overflow(page, "02-living-plan")

        # 3. Train tab
        click_nav(page, "Train")
        train_text = page.evaluate("() => document.body.innerText")
        has_last_time = "last time" in train_text.lower() or "match or go lighter" in train_text.lower()
        print(f"  [train] has_last_time_cue = {has_last_time}")
        page.screenshot(path=str(OUT_DIR / "03-train.png"), full_page=False)
        print("Saved 03-train.png")
        check_overflow(page, "03-train")

        # 4. Nutrition tab (mobile shortLabel = "Food") — wait for API data so "Loading..." clears
        click_nav(page, "Food")
        try:
            page.wait_for_function(
                "() => !document.body.innerText.includes('Loading…') && !document.body.innerText.includes('Loading...')",
                timeout=8000,
            )
            page.wait_for_timeout(400)
        except Exception:
            page.wait_for_timeout(1500)
        page.screenshot(path=str(OUT_DIR / "04-nutrition.png"), full_page=False)
        print("Saved 04-nutrition.png")
        check_overflow(page, "04-nutrition")

        # 5. Progress tab (mobile shortLabel = "Stats")
        click_nav(page, "Stats")
        try:
            page.wait_for_function(
                "() => !document.body.innerText.includes('Loading…') && !document.body.innerText.includes('Loading...')",
                timeout=8000,
            )
            page.wait_for_timeout(400)
        except Exception:
            page.wait_for_timeout(1500)
        page.screenshot(path=str(OUT_DIR / "05-progress.png"), full_page=False)
        print("Saved 05-progress.png")
        check_overflow(page, "05-progress")

        # 6. Profile tab
        click_nav(page, "Profile")
        page.screenshot(path=str(OUT_DIR / "06-profile.png"), full_page=False)
        print("Saved 06-profile.png")
        check_overflow(page, "06-profile")

        browser.close()

    return console_issues


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    w, h = size
    # 2x supersampled mask for crisp anti-aliased rounded corners
    scale = 2
    mask = Image.new("L", (w * scale, h * scale), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), radius=radius * scale, fill=255)
    return mask.resize((w, h), Image.Resampling.LANCZOS)


def make_phone_mockup(screen_path: Path, screen_w: int) -> Image.Image:
    screen = Image.open(screen_path).convert("RGBA")
    aspect = screen.height / screen.width
    screen_h = round(screen_w * aspect)
    screen = screen.resize((screen_w, screen_h), Image.Resampling.LANCZOS)

    bezel = max(7, round(screen_w * 0.032))
    outer_w = screen_w + bezel * 2
    outer_h = screen_h + bezel * 2
    outer_r = round(outer_w * 0.145)
    inner_r = max(10, outer_r - bezel)

    # Rounded screen mask
    s_mask = rounded_mask((screen_w, screen_h), inner_r)
    screen.putalpha(s_mask)

    # Phone body (#0B0B0A) with ultra-subtle warm rim edge
    phone = Image.new("RGBA", (outer_w, outer_h), (0, 0, 0, 0))
    p_draw = ImageDraw.Draw(phone)
    p_draw.rounded_rectangle(
        (0, 0, outer_w - 1, outer_h - 1),
        radius=outer_r,
        fill=(11, 11, 10, 255),
        outline=(44, 42, 39, 255),
        width=2,
    )
    phone.alpha_composite(screen, dest=(bezel, bezel))
    return phone


def build_showcase() -> None:
    canvas_w, canvas_h = 1600, 900
    bg = Image.new("RGBA", (canvas_w, canvas_h), (232, 228, 220, 255))  # #E8E4DC warm-chalk matte

    # Subtle radial warm studio vignette (still firmly #E8E4DC)
    overlay = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for step in range(40):
        t = step / 39
        alpha = int(18 * (t ** 1.8))
        pad = int((1 - t) * 420)
        od.rectangle((pad, pad // 2, canvas_w - pad, canvas_h - pad // 2), outline=(196, 189, 176, alpha), width=24)
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=40))
    bg.alpha_composite(overlay)

    # 5 phones fanned side-by-side with gentle alternating vertical stagger
    # Middle phone slightly larger/anchored lower
    order = [
        ("01-welcome.png", 252, -34),
        ("02-living-plan.png", 262, 22),
        ("03-train.png", 274, 46),
        ("04-nutrition.png", 262, -16),
        ("06-profile.png", 252, 28),
    ]
    gap = 34
    phones = [(make_phone_mockup(OUT_DIR / fname, sw), dy) for fname, sw, dy in order]
    total_w = sum(p.width for p, _ in phones) + gap * (len(phones) - 1)
    x = (canvas_w - total_w) // 2

    for phone, dy in phones:
        y = (canvas_h - phone.height) // 2 + dy

        # Soft layered drop shadow beneath each phone
        shadow_pad = 64
        shadow_layer = Image.new("RGBA", (phone.width + shadow_pad * 2, phone.height + shadow_pad * 2), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow_layer)
        outer_r = round(phone.width * 0.145)
        sd.rounded_rectangle(
            (shadow_pad, shadow_pad + 18, shadow_pad + phone.width - 1, shadow_pad + phone.height + 17),
            radius=outer_r,
            fill=(22, 20, 17, 74),
        )
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=24))
        bg.alpha_composite(shadow_layer, dest=(x - shadow_pad, y - shadow_pad))

        # Tighter contact shadow directly under phone
        contact_layer = Image.new("RGBA", (phone.width + 40, phone.height + 40), (0, 0, 0, 0))
        cd = ImageDraw.Draw(contact_layer)
        cd.rounded_rectangle(
            (20, 26, 20 + phone.width - 1, 26 + phone.height - 1),
            radius=outer_r,
            fill=(15, 14, 12, 48),
        )
        contact_layer = contact_layer.filter(ImageFilter.GaussianBlur(radius=8))
        bg.alpha_composite(contact_layer, dest=(x - 20, y - 20))

        bg.alpha_composite(phone, dest=(x, y))
        x += phone.width + gap

    rgb = bg.convert("RGB")
    SHOWCASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(SHOWCASE_PATH, format="JPEG", quality=88, optimize=True)
    size_kb = SHOWCASE_PATH.stat().st_size / 1024
    print(f"Saved {SHOWCASE_PATH} ({canvas_w}x{canvas_h}, {size_kb:.1f} KB)")


def main() -> int:
    t0 = time.time()
    issues = capture_screenshots()
    build_showcase()
    print(f"Done in {time.time() - t0:.1f}s.")
    if issues:
        print(f"Console warnings/errors ({len(issues)}):")
        for item in issues[:15]:
            print("  ", item)
    else:
        print("Console warnings/errors: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
