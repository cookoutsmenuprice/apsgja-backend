APSGJA BACKEND v10 — deploy steps (same as v9, replaces it)
=============================================================
v10 changes (2026-12-03):
- fuel_history_seed.json now holds the FULL Investify history: 117 rows,
  1 Dec 2025 – 3 Dec 2026 (transcribed from Investify's history table and
  verified: every change equals the price difference from the next row).
- /fuel history cap raised 30 -> 200, so the live /fuel returns all 117.
- Fuel history loader fixed: it loads the seed FIRST, then overlays the
  runtime fuel_history.json (v9 loaded only the first file it found, so
  the seed could be silently skipped), and it accepts a dict or list seed.
- The 18 Apr 2026 row carries Investify's "*" marker; the sort key strips
  it before parsing, so the row sorts in place instead of dropping to the end.
- Gold/silver/Karachi code untouched.

If you have NOT deployed v9 yet: deploy v10 instead (same steps, ignore v9).
If you already deployed v9: replace server.py and fuel_history_seed.json
in your GitHub repo (cookoutsmenuprice/apsgja-backend) with the v10 files.
Render auto-deploys on push (a few minutes).

Check it worked:
  https://apsgja-backend.onrender.com/fuel
  -> "ok": true, petrol 312, diesel 340, history with 117 rows,
     first "3 December 2026", last "1 December 2025".
  https://apsgja-backend.onrender.com/rates
  -> unchanged (gold/silver/Karachi as before).

The file (Tax Calculator v124) shows the 3 Dec 2026 snapshot until v10 is
live; after that the fuel screen updates daily on its own. No file change
is needed when a new rate comes — the backend scrapes Investify daily.
