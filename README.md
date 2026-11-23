# APSGJA Gold & Silver Rate Backend

Small server for Nabeel's Tax Calculator file (port **8003**).
It reads today's APSGJA rate from Dunya News and serves it as JSON,
because there is no free public APSGJA API the file could call itself.

## Run it (Windows)

Double-click **`start_backend.bat`**. First time it installs the packages
(fastapi, uvicorn, requests, beautifulsoup4) — internet needed once.
Then keep the window open and open the Tax Calculator file.

## Run it (Linux / Mac)

```sh
./start_backend.sh
```

## Check it

- http://127.0.0.1:8003/ — status page
- http://127.0.0.1:8003/rates — JSON: `{"ok": true, "gold24": 376336,
  "silver": 4600, "date": "22 November 2026", "source": "Dunya News (APSGJA)", ...}`
- http://127.0.0.1:8003/health — `{"ok": true}`

## How the file uses it

`OmniSuit_Tax_Calculator_v62.html` calls `http://127.0.0.1:8003/rates`
when it opens. If the backend is running, the file shows today's APSGJA
rate. If it is not running, the file shows today's saved rate, and if
there is none, its built-in snapshot (22 November 2026).

## For the app on the phone

A backend on this PC can only be reached from this PC. For the app,
the backend must live on the internet: host this same folder on a
public server (any Python host) and change one line in the HTML file —
`RATES_BACKEND_URL` — to the public `https://.../rates` address.

## Hosting on Render (free) — the way that works

PythonAnywhere FREE does **not** work for this backend: free accounts
can only open whitelisted sites, Dunya News is not on that list, and
the allorigins proxy cannot fetch Dunya either (500/520). Render free
has no such block, and it runs FastAPI as-is.

1. Put this folder in a GitHub repo (e.g. `apsgja-backend`).
2. render.com → New → Web Service → connect the repo. Render reads
   `render.yaml` by itself: Python, free plan, installs requirements,
   starts uvicorn. No code change needed.
3. You get a URL like `https://apsgja-rates.onrender.com`.
   Check `https://apsgja-rates.onrender.com/rates` in a browser —
   it should show today's gold/silver JSON.
4. **Keep it awake:** Render free sleeps after 15 minutes idle, and a
   sleeping backend means the file shows yesterday's saved rate on the
   first open. Fix: UptimeRobot (free) → add a monitor for
   `https://apsgja-rates.onrender.com/health`, ping every 5 minutes.
   That keeps the backend warm around the clock.
5. Send the URL to Buddy — he will build v63 of the HTML file with
   `RATES_BACKEND_URL` set to `https://<your-app>.onrender.com/rates`.
