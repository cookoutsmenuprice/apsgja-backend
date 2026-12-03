apsgja-backend v9 — deploy steps (2026-12-03)
================================================
v9 adds the FUEL endpoint the Tax Calculator v123 file needs for live
daily petrol/diesel updates. Everything from v8 (gold/silver/Karachi
rates + /history) is unchanged.

WHAT IS NEW IN v9
- GET /fuel — live fuel data scraped from Investify's petrol page
  (https://www.investify.pk/petrol-price-in-pakistan), the same page the
  v123 fuel screen is modelled on:
    * all 8 fuels with price / change / previous / since
      (petrol, diesel, kerosene, LDO, HOBC, LPG per kg, LPG 11.8 kg
      cylinder, jet fuel)
    * 18-day petrol/diesel history (newest first)
    * OGRA's full 20-line petrol calculation + the breakdown
      (import cost / customs / IFEM / margins / levies)
    * stats: highest petrol 458.41 (3 Apr 2026), lowest 253.17
      (1 Jan 2026), 94 revisions since daily pricing
    * full-tank costs for 10 vehicles
  The scraper parses the tables by header row (never by position) and
  range-checks every value, so a changed page cannot push a wild rate.
  Fuel history is recorded day by day into fuel_history.json on the
  server (same pattern as gold's history.json) — a day the file is
  never opened still gets recorded.
- The fuel scrape runs inside the same 5-minute refresh the
  UptimeRobot monitor already drives, so it stays awake for free.

HOW TO DEPLOY (same as v8 — you do this in your GitHub repo)
1. Open your repo: cookoutsmenuprice/apsgja-backend
2. Replace server.py with the one in this zip.
3. Add fuel_history_seed.json (new file — the 18 days of fuel
   history, 31 Oct – 3 Dec 2026, so the history is full from day one).
   history_seed.json is included too (unchanged from v8 — you already
   have it; no need to re-add it).
4. Commit + push. Render auto-deploys (service apsgja-rates).
5. Wait ~2 minutes, then check in your browser:
     https://apsgja-backend.onrender.com/fuel
   It should say "ok": true with petrol 312 and diesel 340.
6. Open the v123 file — the fuel screen's note changes from
   "Rate from Thursday, December 3, 2026 · Source: OGRA price
   publication" to "Updated ... · Source: OGRA (via Investify)".
   From then on, every evening's new OGRA rate appears in the file
   automatically the next time it is opened (and within 5 minutes
   while it stays open). No new file needed for future rates.

FILES IN THIS ZIP
- server.py ................ v9 (FastAPI, port 8003 locally)
- fuel_history_seed.json .... 18 days of fuel history (seed)
- history_seed.json ......... gold history seed (unchanged from v8)
- render.yaml ............... Render service apsgja-rates (free)
- requirements.txt .......... fastapi, uvicorn, requests, beautifulsoup4
- README.md ................. backend readme (from v8)
- README_V9.txt ............. this file

NOT included (runtime files — never upload these):
  rates_cache.json, history.json, fuel_cache.json, fuel_history.json,
  __pycache__, server_v*.py

VERIFIED 2026-12-03 (local run, port 8014):
  GET /fuel -> ok:true, petrol 312.0, diesel 340.0, kerosene 257.67,
  ldo 207.27, hobc 399.0, lpg_kg 294.08, lpg_cyl 3470.0, jet 269.5,
  18 history rows, 10 full-tank rows, breakdown import 197.25 /
  taxes 87.94 (matching Investify exactly).
  GET /rates still fine (gold unaffected).
  The v123 file was tested against this backend locally: fuel status
  "live", note "Updated ... Source: OGRA (via Investify)".
