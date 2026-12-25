"""One-time reproducible fetcher for RIPPLE's 46 exercise 2-frame pose images.

Source: https://github.com/yuhonas/free-exercise-db (Unlicense / public domain).
Downloads only matched 0.jpg (start) and 1.jpg (peak) frames into
frontend/public/exercises/<ripple_id>/ and writes
frontend/src/data/exerciseMediaManifest.json.

Unmatched or niche movements are intentionally omitted so RIPPLE falls back to
its dedicated, exercise-ID-aware ExerciseMotion SVG glyphs (never wrong photos).
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = ROOT / "backend" / "app" / "data" / "exercises_seed.json"
OUT_DIR = ROOT / "frontend" / "public" / "exercises"
MANIFEST_PATH = ROOT / "frontend" / "src" / "data" / "exerciseMediaManifest.json"

INDEX_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
IMG_BASE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises"

# Curated candidate names in free-exercise-db (exact ID match tried in order).
# Any ID not present in the remote index falls back cleanly to dedicated SVG.
CURATED_MAP: dict[str, list[str]] = {
    "bb_bench": ["Barbell_Bench_Press_-_Medium_Grip"],
    "db_floor_press": ["Dumbbell_Floor_Press", "One_Arm_Dumbbell_Bench_Press"],
    "push_up": ["Pushups", "Push-Ups_-_Close_Triceps_Position"],
    "incline_db_press": ["Incline_Dumbbell_Press"],
    "cable_row": ["Seated_Cable_Rows"],
    "db_row": ["One-Arm_Dumbbell_Row", "Bent_Over_Two-Dumbbell_Row"],
    "inverted_row": ["Inverted_Row"],
    "bb_ohp": ["Standing_Military_Press", "Barbell_Shoulder_Press"],
    "db_ohp": ["Standing_Dumbbell_Press", "Dumbbell_Shoulder_Press", "Seated_Dumbbell_Press"],
    "lateral_raise": ["Side_Lateral_Raise"],
    "face_pull": ["Face_Pull"],
    "lat_pulldown": ["Wide-Grip_Lat_Pulldown"],
    "pull_up": ["Pullups", "Band_Assisted_Pull-Up"],
    "bb_squat": ["Barbell_Full_Squat", "Barbell_Squat"],
    "goblet_squat": ["Goblet_Squat"],
    "bw_squat": ["Bodyweight_Squat"],
    "leg_press": ["Leg_Press"],
    "bb_rdl": ["Romanian_Deadlift"],
    "db_rdl": ["Stiff-Legged_Dumbbell_Deadlift", "Romanian_Deadlift_with_Dumbbells"],
    "glute_bridge": ["Butt_Lift_Bridge", "Barbell_Glute_Bridge"],
    "split_squat": ["Split_Squat_with_Dumbbells", "Dumbbell_Lunges"],
    "db_curl": ["Dumbbell_Bicep_Curl", "Dumbbell_Alternate_Bicep_Curl"],
    "tricep_pushdown": ["Triceps_Pushdown"],
    "db_overhead_ext": ["Tricep_Dumbbell_Kickback"],
    "plank": ["Plank"],
    "dead_bug": ["Dead_Bug"],
    "calf_raise": ["Standing_Calf_Raises", "Standing_Dumbbell_Calf_Raise"],
    "chest_supported_row": ["Dumbbell_Incline_Row"],
    "incline_push_up": ["Incline_Push-Up", "Push-Up_Wide"],
    "db_squeeze_press": ["Dumbbell_Bench_Press"],
    "pec_deck_fly": ["Butterfly", "Machine_Fly"],
    "landmine_press": ["Landmine_Linear_Jammer", "One-Arm_Side_Deadlift"],
    "seated_hip_thrust": ["Barbell_Hip_Thrust", "Barbell_Glute_Bridge"],
    "lying_leg_curl": ["Lying_Leg_Curls", "Seated_Leg_Curl"],
    "db_step_up": ["Dumbbell_Step_Ups"],
    "db_hammer_curl": ["Hammer_Curls"],
    "cable_curl": ["Cable_Hammer_Curls_-_Rope_Attachment", "Standing_Biceps_Cable_Curl"],
    "seated_calf_raise": ["Seated_Calf_Raise"],
    "farmer_carry": ["Farmers_Walk"],
    "single_leg_glute_bridge": ["Single_Leg_Glute_Bridge", "Butt_Lift_Bridge"],
    "pike_push_up": ["Handstand_Push-Ups"],
    "superman_hold": ["Superman"],
    # Intentionally omitted (dedicated Forest-Obsidian SVG glyphs are clearer & exact):
    # - band_pull_apart (named "Isometric Wall W-Hold (No Equip)")
    # - mobility_flow ("Gentle Mobility & Walk")
    # - thoracic_mobility ("Thoracic & Hip Flow (No Equip)")
    # - bird_dog (handled with clean SVG if not in index)
    "bird_dog": ["Bird_Dog", "Alternating_Superman"],
}


def _try_optimize_jpeg(raw: bytes, max_width: int = 480, quality: int = 78) -> bytes:
    try:
        from io import BytesIO
        from PIL import Image  # type: ignore

        with Image.open(BytesIO(raw)) as im:
            im = im.convert("RGB")
            if im.width > max_width:
                ratio = max_width / float(im.width)
                im = im.resize((max_width, max(1, int(im.height * ratio))), Image.LANCZOS)
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=quality, optimize=True)
            return buf.getvalue()
    except Exception:
        return raw


def _fetch_bytes(url: str, timeout: int = 20) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": "RIPPLE-ExerciseMediaFetcher/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        return None
    return None


def main() -> int:
    seed_exercises = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(seed_exercises)} RIPPLE exercises from seed.")

    print("Fetching free-exercise-db index...")
    index_raw = _fetch_bytes(INDEX_URL, timeout=30)
    if not index_raw:
        print("ERROR: Could not fetch free-exercise-db index.", file=sys.stderr)
        return 1

    remote_items = json.loads(index_raw.decode("utf-8"))
    by_id: dict[str, dict] = {item["id"]: item for item in remote_items if "id" in item}
    print(f"Index contains {len(by_id)} exercises.")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, dict] = {}
    matched_count = 0
    svg_fallback: list[str] = []
    total_bytes = 0

    for ex in seed_exercises:
        rid = ex["id"]
        candidates = CURATED_MAP.get(rid, [])
        chosen = None
        for cid in candidates:
            if cid in by_id:
                chosen = by_id[cid]
                break

        if not chosen or not chosen.get("images"):
            svg_fallback.append(rid)
            continue

        imgs = chosen["images"][:2]
        ex_dir = OUT_DIR / rid
        saved_frames: list[str] = []
        for idx, rel in enumerate(imgs):
            img_url = f"{IMG_BASE}/{rel}"
            raw = _fetch_bytes(img_url, timeout=20)
            if not raw:
                continue
            opt = _try_optimize_jpeg(raw)
            out_file = ex_dir / f"{idx}.jpg"
            ex_dir.mkdir(parents=True, exist_ok=True)
            out_file.write_bytes(opt)
            total_bytes += len(opt)
            saved_frames.append(f"/exercises/{rid}/{idx}.jpg")

        if saved_frames:
            manifest[rid] = {
                "frames": saved_frames,
                "source": "free-exercise-db",
                "sourceId": chosen["id"],
                "license": "Unlicense (public domain)",
            }
            matched_count += 1
            print(f"  [OK] {rid} -> {chosen['id']} ({len(saved_frames)} frames)")
        else:
            svg_fallback.append(rid)
            print(f"  [FALLBACK] {rid} (image download failed)")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nDone: {matched_count}/{len(seed_exercises)} matched with photos ({total_bytes / 1024:.0f} KB total).")
    print(f"Dedicated SVG fallback ({len(svg_fallback)}): {svg_fallback}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
