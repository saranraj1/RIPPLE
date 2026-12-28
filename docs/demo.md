# RIPPLE — 90-Second Judge Demo Guide

A crisp, async walkthrough for hackathon judges evaluating RIPPLE (Track 02: Hit the Gym).

- **Live App:** [https://ripple-hj5b.onrender.com](https://ripple-hj5b.onrender.com)
- **Demo Data Note:** Clicking **Try Arun's Demo** loads a Chennai hostel student persona whose 7-day meal and workout history is **synthetic demo data** (explicitly badged `DEMO` / `synthetic_demo`).

---

## Copy-Paste Tanglish Test Line

```text
Slept 5h, legs sore, 30 min தான் இருக்கு, dinner ₹70 தான்.
```

---

## 6 Quick Beats to Verify (~60–90 seconds)

1. **Dual-domain ripple (`Workout + Dinner`)**
   - From **Living Plan**, click **Simulate** → **`5h sleep · 30m · ₹60`**.
   - Confirm both **workout duration** and **dinner cost** adapt together inside the diff preview (`Zero DB writes`).
2. **Safety override (`R8 > R11`)**
   - Tap **`Something hurts`** (or type `"My shoulder hurts today"`) → click **Update ↑** → **Confirm & Replan**.
   - Open **`Why this plan?`** to see excluded exercises struck through with `"skipped for shoulder safety"` and the compact **`Who checked this`** strip.
3. **Train `"Last time"` cues, guilt-free `A → B → C` rotation & sculpted `MuscleMap`**
   - Open **Train** to see readiness-aware **`Last time`** cues (`DEMO`), the guilt-free **`A → B → C`** rotation badge (zero makeup penalty), the sculpted obsidian-and-amber Front/Back **`MuscleMap`** (tap any muscle to inspect or flag pain), 1-tap **`✓ Done`**, and **`How to`**.
4. **Hostel Kitchen & `"Use what I have"` pantry mode**
   - Open **Hostel Kitchen** to toggle **`No cooking` / `Kettle only` / `Full kitchen`** and **`No fridge`**, view the warm-chalk **Mess Slip**, or switch to **`Use what I have`** to build a quick recipe from whatever ingredients are in your room.
5. **Mess-menu add-on / nutrition-label scan (`4P+4C+9F` + `NULL != 0`)**
   - Open **Nutrition** → use **`Snap with camera`** or **`Upload menu / label`**.
   - Missing/unreadable nutrients stay **`Unknown` / `null`** (never coerced to `0`), packaged labels run the deterministic `4P + 4C + 9F` divergence check, and hostel mess menu scans suggest the cheapest protein add-ons from your local prices.
6. **1-Tap `Copy plan` & Cached Tamil `Bulbul v3` playback**
   - Back on **Living Plan**, click **`Copy plan`** for a plain-text WhatsApp/Notes summary (no rule IDs, explicit `approx` pricing).
   - Inside **`Why this plan?`**, click **Listen** to play the localized Tamil summary (`Bulbul v3` cached WAV) with speed controls (`1× / 1.25× / 1.5×`).

---

## Local Verification (3 Commands)

```bash
# 1. Backend unit, integration & Day-2 audit suite (141 tests)
cd backend && .venv/bin/pytest -q

# 2. Deterministic engine eval (50/50 safety, diet, honesty & determinism checks)
cd backend && .venv/bin/python ../scripts/eval_ripple_engine.py

# 3. Live Sarvam smoke check (reuses Bulbul WAV for Saaras v4 & Dictate; zero secrets logged)
cd backend && .venv/bin/python ../scripts/sarvam_live_check.py
```

*(On Windows PowerShell, use `.venv\Scripts\pytest.exe` and `.venv\Scripts\python.exe`.)*
