#!/usr/bin/env python3
"""
APSGJA Gold & Silver Rate Backend for Nabeel's Tax Calculator file.
Port 8003 (8000 = Video Downloader, 8001 = voice backend, 8002 = gas/wasa).

v8 (2026-12-01) — DAILY HISTORY. Nabeel: "jis din mai file open na kro us din ka rate he ni lagy ga" — the file only opened on some days, and _cache holds one day only, so a rate the backend saw on a day the file never opened was lost. Now the backend keeps every day it has seen (_history, seeded from history_seed.json, saved to history.json) and merges it with Investify's `recent` table (last 30 days, with Karachi High/Low + dollar + spot) in _merged_history(); the backend's own record wins on a conflict (e.g. silver 28 Nov: ARY 4851, Investify 4850). GET /history returns the merged list, and /rates now carries the same list as `history`, so the file backfills any missed day under its own date the next time it opens. The backend already re-scrapes every 5 min via the /health UptimeRobot ping, so no day is missed while it is up.

v10 (2026-12-03) — FUEL history: full 117-row Investify history (1 Dec 2025 – 3 Dec 2026) + cap 30 -> 200
must look like Investify's "Petrol Price in Pakistan Today" page and
update live every day. The file cannot fetch Investify or OGRA itself
(neither site sends Access-Control-Allow-Origin, verified 2026-12-03),
so the backend scrapes investify.pk/petrol-price-in-pakistan's five
server-rendered tables (all fuels, history, month-by-month, OGRA full
calculation, full tank) and serves them as GET /fuel. The breakdown is
derived from the OGRA calculation (import cost = total minus the other
lines, so it always sums). Fuel history is kept the same way as gold
(v8): fuel_history.json + fuel_history_seed.json, backend record wins.
The 5-min /health ping drives the fuel scrape too.

v12 (2026-12-05) — 10-GRAM BUG FIX. On 4 Dec 2026 the backend served
gold24=332,163 (the 10-gram price) as the per-tola rate, so the file
showed 1 Tola = PKR 332,163 and every unit card + the day change
(15.16% instead of 1.05%) went wrong with it. Cause: Dunya's article
summary ("10-gram gold ... to settle at Rs332,163") has no trailing
period in the extracted page text, so it merged with the body sentence
("per-tola rate declining by Rs4,100") and _rates_from_text took the
first "at Rs" match — the 10-gram price. Fix: in _metal_rate a candidate
number is skipped when a "10-gram"/"10 gram" mention sits after the last
"per tola" mention before it. Verified against the real 4 Dec article
text (gold 387,436, silver 4,821) + 5 synthetic cases. No file change
needed: v137's snapshot (387,436) was always correct; the live fetch
just overwrote it with the bad backend value. After redeploy the next
refresh re-scrapes Dunya, records 4 Dec = 387,436 (overwriting the bad
history row), and the file shows the right rate on its next open.

v13 (2026-12-05) — FOSSIL HEADLINE + the v12 note above was half wrong.
After the v12 redeploy the live /rates headline sat on 28 Nov (gold
387,836) all morning: rates_cache.json is committed in the repo in its
28 Nov state, a redeploy reloads it, and no 5 Dec rate exists yet to
overwrite it (only today's rates can win). And the file kept showing
332,163 anyway, because the bad value had been cached in the browser
as today's rate (same-day cache) and the file applies the cache when
the live fetch is rejected as stale. Fixes: (1) startup guard — if the
loaded cache is older than the newest recorded history day, drop its
gold/silver (file falls back to its snapshot; merged history still
serves the right days). (2) The file got its own v138: cache key bumped
(V1 -> V2, killing the poisoned cache) + a 10-gram guard in
applyApsgjaRates that skips a gold value within 1% of the current
tola's 10-gram price. The fossil cache file in the repo is now harmless
but may be deleted as cleanup; the guard makes it a no-op either way.

v14 (2026-12-05) — v13's guard BROKE /rates (HTTP 500). The guard used
_cache.pop() to drop the fossil keys, but /rates reads them by name
(_cache["gold24"], ["silver"], ["date"], ["source"]) — a popped key
raises KeyError, so /rates 500'd on every call while /health, /fuel,
/history and / all stayed 200. The v13 deploy WAS live (homepage showed
Gold —, Karachi 403,000) and the guard HAD cleared the fossil; only the
rates endpoint was dead. Fix: the guard now sets the keys to None
instead of popping them, so /rates returns gold24:null until the next
win. The file handles a null/failed fetch by showing its snapshot, so
v139 still showed the right 387,436 while /rates was down — but live
updates only resume once v14 is deployed.

v7 (2026-11-28) — FOUR APSGJA sources, first-published-wins. Nabeel:
"Dunya, ARY, UrduPoint aur Investify — ye 4 APSGJA ka same rate bataty
hain, to in 4 mai sy jo pehly rate published kary ga uska rate pick kar
k meri file mai aa jana chye." So the backend now polls all four and
serves the earliest-published rate for TODAY:
* Dunya News (dunyanews.tv) — daily gold article, as before.
* ARY News (arynews.tv) — daily gold article from the homepage.
* UrduPoint (urdupoint.com) — daily gold article from the business
  listing. NOTE: UrduPoint's listing/search/sitemap pages are
  Cloudflare-challenged (403) from servers, so its discovery is
  best-effort — when it cannot be reached, the other three cover the
  rate. Its article pages parse fine when found.
* Investify (investify.pk) — the gold page's own `announced` object
  (structured JSON in the page payload): perTola + day, no article
  needed. Investify carries NO publication time for the rate, so it
  ranks after the timed sources; it only wins when it is the only
  source with today's rate. Its silver is a day behind (announced.silver
  is yesterday's), so it never supplies today's silver.
First-published-wins: each source reports the rate's DATE and (when the
article carries one) its PUBLICATION TIME. For each metal separately,
among the sources holding TODAY's rate, the earliest publication time
wins; sources with no parseable time rank after the timed ones, in the
fixed order Dunya, ARY, UrduPoint, Investify. The winner is stable
within a day (publication times do not move), so the `source` URL the
file sees does not flip-flop. All four quote the same APSGJA rate, so
even if a timestamp is missing the VALUE served is the same — the
ranking only decides which source is credited and how early the rate
arrives.
Also fixes the v6 Dunya miss (2026-11-28): Dunya DID publish the
Saturday article 985348 ("Gold prices drop by Rs2,300 per tola",
Rs387,836) but v6 kept serving Friday's 985216. v6 took the FIRST gold
link off the homepage, which still pointed at the old article, and
never looked further. v7 checks the Business section first (both URL
styles, /index.php/en/Business/ and /en/Business/) and the homepage,
collects ALL gold article links, and tries them newest-first (highest
article ID) until one parses — so a stale homepage link can no longer
hide the new article. The same newest-first rule applies to UrduPoint.
The ARY live rates page (/gold-rates-today-in-pakistan) is DELIBERATELY
NOT used: it shows ARY's own live market rate (Rs391,000 on 28 Nov),
not the APSGJA announced rate. Only the dated daily article counts.

v6 (2026-11-28) — the note shows the WEEKDAY when a rate is from a
previous day ("Updated Friday 4:46 PM PKT"). Nabeel: the 4:46 PM gold rate
is from yesterday (Friday), so just "4:46 PM" reads as today. Found live
28 Nov: the backend's `date` is the SCRAPE date (today) even when the rate
is still Friday's announcement, so it cannot be used for the weekday. v6
returns gold_updated_date (the date of gold_updated_at, i.e. when the gold
VALUE last changed) and karachi_date (parsed from gold.pk's "As on" span),
so the file can prepend the weekday whenever the rate is not from today.
No change to the 5-min scrape cadence or /health.

v5 (2026-11-27) — the file shows WHEN each price was updated and HOW LONG
AGO the backend last rechecked. Nabeel: file kholne par foran latest data
mile, aur samne dikhta rahe ke gold ki price kis time update hui (e.g.
3:20 PM), Karachi ki kis time (e.g. 12:30 PM), aur data kitni der pehle
recheck hua ("checked 3 min ago" / "5 min ago"). So the backend now
tracks WHEN the gold value last CHANGED (gold_updated_at) — not just when
it last scraped — and returns it as gold_updated ("3:20 PM"). /rates also
already returns fetched_at (last scrape time), which the file uses for the
"checked ... ago" part. Karachi's update time already comes from gold.pk's
"As on" span, so it needs no change.

v4 (2026-11-27) — 5-minute freshness, driven by UptimeRobot. Nabeel:
"backend hr 5 mint mai data fetch krta rhy ku k uptime Robot 5 mint mai
backend active rhkta hai". UptimeRobot already pings /health every 5 min,
so /health now calls _refresh() (it used to return instantly without
refreshing) and REFRESH_SECONDS is 5 min instead of 30. Result: the
backend re-scrapes Dunya + gold.pk every 5 min even when the file is
closed, and the file (which polls every 5 min while open, v56) always
shows a rate at most ~5 min old. Traffic is still light: ~3 small
requests per scrape, 12 scrapes an hour.

v3 (2026-11-27) — adds the LIVE Karachi Sarafa board rate, so the file can
auto-update BOTH rates as soon as the official rate changes (Nabeel:
"jesy he karachi ka official rate update ho foran sy meri file mai be rate
update ho jana chye r isi trah sy apgjsa ka be").
* Karachi: gold.pk publishes the Karachi Saraf Jewellers Association board
  in plain HTML — <p class='goldratehome'>Rs. 398000.00</p> (first one is
  the 24K 1-tola rate) plus <span>As on Fri, Nov 27 2026, 16:23 PST</span>
  for its update time. Verified 27 Nov 2026: gold.pk 398,000 at 16:23 PST
  matches Investify's "Updated 4:23 PM" and sarafarate.com exactly.
  The file polls /rates every 10 minutes while open, so a new board rate
  shows up in the file within ~10 minutes of gold.pk updating.
* APSGJA: unchanged from v2 (Dunya News daily article). The two scrapes
  are independent — one failing never blocks the other; each keeps its
  own stale flag and its own last good rate.

v2 (2026-11-27) — fixes two bugs found when /rates went stale on
23 Nov 2026 and stayed stale for 4 days:
1. Discovery: the scraper only looked for the gold article on the Dunya
   homepage, but a gold article rotates off the homepage within a day
   (verified 27 Nov: homepage had NO gold link at all). v2 falls back
   to the Dunya Business section page, which lists the last ~2 days of
   articles including the gold one.
2. Parser: the old regex only matched "... to RsX" phrasing, so newer
   articles ("to settle at Rs378,636", "settled at Rs373,936") would
   not parse at all. v2 matches the rate after "to/at Rs" inside a
   per-tola sentence for that metal.
3. Silver: the old fallback took the FIRST "RsX per tola" in silver
   range anywhere in the text, so on 23 Nov — an article with NO silver
   sentence — it served Rs7,800 as the silver price. That 7,800 was
   actually the GOLD surge amount ("increased by Rs7,800 per tola").
   v2 only accepts a silver value from a sentence that mentions silver
   AND per tola; if an article has no silver rate, the scrape fails
   cleanly and the last good rate stays served (stale=true) instead of
   inventing a wrong price.

WHY A SERVER IS NEEDED
-----------------------
The file is for the common person in Pakistan, who follows the APSGJA
(All Pakistan Sarafa Gems & Jewellers Association) rate. There is NO free
public API for the APSGJA rate, and none for the live Karachi board rate
either: the file by itself cannot fetch them (gold.pk / sarafa.pk block
cross-origin reads from a file:// page), and the free proxies / RSS feeds
do not carry them. So this small server does what the file cannot: it
reads today's APSGJA rate from Dunya News (plus ARY, UrduPoint and
Investify since v7) and the live Karachi board rate from gold.pk, and
serves both as JSON. The file calls it when it opens and every 5 minutes
while it stays open; if the server is not running, the file shows its
built-in snapshot instead. UptimeRobot pings /health every 5 minutes,
which also triggers a refresh, so the backend keeps fetching fresh rates
even when the file is closed.

HOW IT GETS THE RATES
---------------------
APSGJA (v7 — four sources, first-published-wins; see the v7 note above):
1. Dunya: Business section (both URL styles) + homepage; newest gold
   article first (highest article ID); parse gold/silver from its
   sentences and its publication time from the article metadata.
2. ARY: homepage gold article links (article-style slugs only, not the
   live /gold-rates-today-in-pakistan page); first article dated today.
3. UrduPoint: Business listing / homepage; newest gold article first
   (highest article ID). Best-effort (Cloudflare may 403 the listings).
4. Investify: the gold page's `announced` JSON object (perTola + day).
   No publication time; ranks last; never supplies today's silver.
Each source returns the rate's DATE; only a rate dated TODAY can win.
Gold and silver are picked independently (they may come from different
sources). Both values are range-checked (gold 200,000-600,000; silver
2,000-10,000). A bad value is rejected and the last good rate is served
instead.
Karachi board:
1. GET https://gold.pk/ and take the first <p class='goldratehome'> —
   "Rs. 398000.00" is the 24K rate per tola (the next one is 10 grams).
2. Read its update time from the "As on Fri, Nov 27 2026, 16:23 PST" span
   and report it as 12-hour time ("4:23 PM").
3. Range-checked the same way (200,000-600,000).

PRIVACY / SAFETY
----------------
* No private data is involved at all: only the public APSGJA and Karachi
  board rates are fetched, from Dunya News, ARY, UrduPoint, Investify
  and gold.pk, and served to the file.
* The server only listens on 127.0.0.1 - nobody else on the network
  can reach it. The JSON is served with CORS open (*) so the file://
  page and the app's WebView can both read it.
* The last good rates are kept in rates_cache.json next to this file, so
  a restart keeps serving them until a fresh scrape succeeds.

ENDPOINTS
---------
  GET  /health  -> {"ok": true}
  GET  /rates   -> {"ok": true, "gold24": 390136, "silver": 4906,
                    "date": "27 November 2026",
                    "source": "Dunya News (APSGJA)", "stale": false,
                    "fetched_at": "2026-11-27T16:58:10+05:00",
                    "karachi": 398000, "karachi_updated": "4:23 PM",
                    "karachi_stale": false,
                    "karachi_source": "gold.pk (Karachi Saraf Jewellers Association)"}
                    On scrape failure with a cached rate: same shape with
                    "stale": true (and/or "karachi_stale": true). With no
                    rate at all: {"ok": false, ...}
  GET  /fuel    -> {"ok": true, "petrol": 312.0, "diesel": 340.0,
                    "kerosene": 257.67, "ldo": 207.27, "hobc": 399.0,
                    "lpg_kg": 294.08, "lpg_cyl": 3470.0, "jet": 269.5,
                    "date": "3 December 2026", "fetched_at": ...,
                    "calc": {...20 OGRA lines...},
                    "breakdown": {"import": 197.25, "customs": 19.65,
                    "ifem": 8.96, "omc": 7.87, "dealer": 9.98,
                    "pl": 63.29, "csl": 5.0, "taxes": 87.94},
                    "stats": {"highest": {"price": 458.41,
                    "date": "3 April 2026"}, "lowest": {"price": 253.17,
                    "date": "1 January 2026"}, "revisions": 94},
                    "history": [{date, petrol, pc, diesel, dc}...]}
  GET  /        -> tiny status page
"""
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

HERE = Path(__file__).resolve().parent
CACHE_FILE = HERE / "rates_cache.json"
HISTORY_FILE = HERE / "history.json"
HISTORY_SEED_FILE = HERE / "history_seed.json"
PKT = ZoneInfo("Asia/Karachi")
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                    "Chrome/120 Mobile Safari/537.36"}
DUNYA_HOME = "https://dunyanews.tv/"
DUNYA_BUSINESS = "https://dunyanews.tv/index.php/en/Business/"
DUNYA_BUSINESS2 = "https://dunyanews.tv/en/Business/"
ARY_HOME = "https://arynews.tv/"
URDU_HOME = "https://www.urdupoint.com/"
URDU_BUSINESS = "https://www.urdupoint.com/en/business/"
INVESTIFY_URL = "https://www.investify.pk/gold-rate-in-pakistan"
GOLD_PK_URL = "https://gold.pk/"
INVESTIFY_FUEL_URL = "https://www.investify.pk/petrol-price-in-pakistan"
FUEL_CACHE_FILE = HERE / "fuel_cache.json"
FUEL_HISTORY_FILE = HERE / "fuel_history.json"
FUEL_HISTORY_SEED_FILE = HERE / "fuel_history_seed.json"
# Fuel price sanity ranges (Rs per litre, LPG cylinder per cylinder).
FUEL_RANGES = {"petrol": (100, 600), "diesel": (100, 700),
               "kerosene": (50, 500), "ldo": (50, 500),
               "hobc": (100, 800), "lpg_kg": (50, 600),
               "lpg_cyl": (500, 10000), "jet": (50, 600)}
FUEL_TANKS = [  # (vehicle, tank litres, diesel?)
    ("Honda CD 70", 8.5, False), ("Honda CG 125", 9.2, False),
    ("Suzuki Alto", 27, False), ("Suzuki Cultus", 35, False),
    ("Honda City", 40, False), ("Toyota Yaris", 42, False),
    ("Honda Civic", 47, False), ("Toyota Corolla", 50, False),
    ("Toyota Hilux (diesel)", 80, True),
    ("Toyota Fortuner (diesel)", 80, True)]
GOLD_MIN, GOLD_MAX = 200_000, 600_000
SILVER_MIN, SILVER_MAX = 2_000, 10_000
KARACHI_MIN, KARACHI_MAX = 200_000, 600_000
REFRESH_SECONDS = 5 * 60  # re-scrape at most every 5 minutes
_MONTHS = {"Jan": "January", "Feb": "February", "Mar": "March",
           "Apr": "April", "May": "May", "Jun": "June", "Jul": "July",
           "Aug": "August", "Sep": "September", "Oct": "October",
           "Nov": "November", "Dec": "December"}

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"],
                   allow_headers=["*"])

_lock = threading.Lock()
_cache = {"gold24": None, "silver": None, "date": None,
          "source": None, "fetched_at": None, "stale": True,
          "gold_updated_at": None,
          "silver_source": None, "silver_stale": True,
          "gold_published_at": None, "silver_published_at": None,
          "karachi": None, "karachi_updated": None,
          "karachi_date": None,
          "karachi_stale": True, "karachi_source": None}
if CACHE_FILE.exists():
    try:
        _cache.update(json.loads(CACHE_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass

# v8: daily history — keyed by the announcement date ("30 November 2026").
# history.json (recorded days) wins over history_seed.json (the known-good
# Nov 12-30 values, also used when history.json is wiped by a redeploy).
_history = {}
for _hf in (HISTORY_FILE, HISTORY_SEED_FILE):
    try:
        if _hf.exists():
            _history.update(json.loads(_hf.read_text(encoding="utf-8")))
            break
    except Exception:
        pass
# v13: never serve a fossil headline. rates_cache.json is committed in the
# repo (28 Nov 2026 state: gold 387,836) and a redeploy reloads it, so a
# fresh container serves a days-old rate until that day's announcement
# wins — on 5 Dec 2026 the headline sat on 28 Nov all morning after the
# v12 redeploy. If the loaded cache is older than the newest recorded
# history day, drop its gold/silver: the file then falls back to its
# snapshot (and the merged history still serves the right days), and the
# next win repopulates the cache.
try:
    _hist_dates = []
    for _d in _history:
        try:
            _hist_dates.append(datetime.strptime(_d, "%d %B %Y"))
        except Exception:
            pass
    _cd = _cache.get("date")
    if _hist_dates and _cd:
        _cdt = datetime.strptime(_cd, "%d %B %Y")
        if _cdt < max(_hist_dates):
            # v14: set to None, do NOT pop — /rates reads these keys by
            # name (_cache["gold24"] etc.), and popping them made /rates
            # 500 (KeyError) on the v13 deploy. The keys must stay present.
            for _k in ("gold24", "silver", "date", "source",
                       "gold_updated_at", "gold_published_at",
                       "silver_source", "silver_published_at"):
                _cache[_k] = None
            _cache["stale"] = True
            _cache["silver_stale"] = True
            print("[rates] v13: dropped fossil cache "
                  f"(was {_cd}, history newest "
                  f"{max(_hist_dates).strftime('%d %B %Y')})")
except Exception:
    pass
# Investify `recent` rows, stashed by _scrape_investify during a refresh.
_recent_cache = {"ts": 0, "rows": []}

# v9: fuel — current OGRA rates + history, same shape as the gold cache.
_fuel_cache = {"petrol": None, "diesel": None, "kerosene": None,
               "ldo": None, "hobc": None, "lpg_kg": None,
               "lpg_cyl": None, "jet": None, "date": None,
               "fetched_at": None, "stale": True,
               "source": None, "calc": None, "breakdown": None,
               "stats": None, "ogra_doc": None}
if FUEL_CACHE_FILE.exists():
    try:
        _fuel_cache.update(json.loads(
            FUEL_CACHE_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
# v9: fuel history — keyed by the effective date ("3 December 2026").
_fuel_history = {}
for _ff in (FUEL_HISTORY_SEED_FILE, FUEL_HISTORY_FILE):
    try:
        if _ff.exists():
            _data = json.loads(_ff.read_text(encoding="utf-8"))
            if isinstance(_data, dict):
                _fuel_history.update(_data)
            elif isinstance(_data, list):
                for _r in _data:
                    if isinstance(_r, dict) and _r.get("date"):
                        _fuel_history[_r["date"]] = _r
    except Exception:
        pass


def _today_long():
    now = datetime.now(PKT)
    return f"{now.day} {now.strftime('%B')} {now.year}"


def _num(s):
    try:
        return int(s.replace(",", "").strip())
    except Exception:
        return None


def _time12(iso):
    """ISO timestamp -> 12-hour time string ("3:20 PM"), or None."""
    try:
        d = datetime.fromisoformat(iso)
        h, m = d.hour, d.minute
        return f"{h % 12 or 12}:{m:02d} {'PM' if h >= 12 else 'AM'}"
    except Exception:
        return None


def _long_date(iso):
    """ISO timestamp -> long date string ("27 November 2026"), or None."""
    try:
        d = datetime.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B')} {d.year}"
    except Exception:
        return None


def _parse_iso(s):
    """An ISO-8601 timestamp string -> aware datetime, or None."""
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=PKT)
        return d
    except Exception:
        return None


def _long_from_ymd(ymd):
    """'2026-11-28' -> '28 November 2026', or None."""
    try:
        y, m, d = (int(x) for x in ymd.split("-"))
        months = ["", "January", "February", "March", "April", "May",
                  "June", "July", "August", "September", "October",
                  "November", "December"]
        return f"{d} {months[m]} {y}"
    except Exception:
        return None


def _published_at(html):
    """Publication time of a news article page -> aware datetime or None.

    Tries, in order: the article:published_time meta tag, JSON-LD
    datePublished, then a visible '28 Nov 26, 14:13:49' style stamp
    (assumed PKT — these are Pakistani news sites).
    """
    m = re.search(
        r'<meta[^>]+property=["\']article:published_time["\'][^>]+'
        r'content=["\']([^"\']+)["\']', html, re.I)
    if not m:
        m = re.search(
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+'
            r'property=["\']article:published_time["\']', html, re.I)
    if m:
        d = _parse_iso(m.group(1))
        if d:
            return d
    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html)
    if m:
        d = _parse_iso(m.group(1))
        if d:
            return d
    # Visible '28 Nov 26, 14:13:49' style stamp. Dunya prints a "UTC"
    # label next to it, but the time is actually local (PKT): on
    # 28 Nov 2026 the article was already listed "3 hours ago" at
    # 5:40 PM PKT, which only fits 14:13 PKT, not 14:13 UTC (7:13 PM).
    # So the label is ignored and the time is read as PKT.
    m = re.search(r'(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|'
                  r'Nov|Dec)\s+(\d{2,4}),?\s+(\d{1,2}):(\d{2})'
                  r'(?::(\d{2}))?', html)
    if m:
        try:
            y = int(m.group(3))
            if y < 100:
                y += 2000
            mon = list(_MONTHS).index(m.group(2)) + 1
            d = datetime(y, mon, int(m.group(1)), int(m.group(4)),
                         int(m.group(5)), int(m.group(6) or 0),
                         tzinfo=PKT)
            return d
        except Exception:
            pass
    return None


def _rates_from_text(text):
    """Gold/silver per tola out of a news gold article's plain text.

    Sentence-based: a rate counts only when it sits in a sentence that
    names the metal AND says per tola, and the number follows a rate
    marker ("to Rs", "at Rs", "down to Rs", "settled at Rs", ...).
    Change amounts ("rose by Rs4,700", "increased by Rs7,800") never
    match, because they follow "by", not "to"/"at". The 10-gram price
    is skipped by the guard in _metal_rate (v12): a candidate number is
    rejected when a "10-gram" mention sits after the last "per tola"
    mention before it. The old assumption that the 10-gram price lives
    in its own sentence broke on 4 Dec 2026, when Dunya's summary line
    merged with the body sentence and the first "at Rs" match was the
    10-gram price (Rs332,163 served as the tola rate).
    If a metal has no such sentence (e.g. the 23 Nov 2026 article has
    no silver sentence at all), that metal returns None and the scrape
    fails cleanly instead of inventing a price.
    """
    text = re.sub(r"\s+", " ", text)
    # Split into sentences; protect "Rs." so it does not split there.
    guarded = text.replace("Rs.", "Rs\u00a0")
    sentences = re.split(r"(?<=[.!?])\s+", guarded)
    sentences = [s.replace("Rs\u00a0", "Rs.") for s in sentences]

    def _metal_rate(metal, lo, hi):
        for sent in sentences:
            low = sent.lower()
            if metal not in low:
                continue
            if "per tola" not in low and "per-tola" not in low:
                continue
            for m in re.finditer(r"(?:to|at)\s+Rs\.?\s?([\d,]{3,})", sent):
                # v12: the 10-gram price must never win. Dunya's 4 Dec 2026
                # article puts its summary ("10-gram gold ... to settle
                # at Rs332,163") in the same extracted sentence as the
                # body ("per-tola rate declining by Rs4,100"), because the
                # summary has no trailing period in the page text, so the
                # first "at Rs" match is the 10-gram price. Skip a
                # candidate when a "10-gram"/"10 gram" mention sits after
                # the last "per tola" mention before it: the number then
                # belongs to the 10-gram price, not the per-tola price.
                before = low[:m.start()]
                last_tola = max(before.rfind("per tola"),
                                before.rfind("per-tola"))
                last_10g = max(before.rfind("10-gram"),
                               before.rfind("10 gram"),
                               before.rfind("10g"))
                if last_10g >= 0 and last_10g > last_tola:
                    continue
                val = _num(m.group(1))
                if val is not None and lo <= val <= hi:
                    return val
        return None

    gold = _metal_rate("gold", GOLD_MIN, GOLD_MAX)
    silver = _metal_rate("silver", SILVER_MIN, SILVER_MAX)
    return gold, silver


def _article_result(gold, silver, pub, source, priority):
    """One source's scrape -> result dict, or None if it has no rate."""
    if gold is None and silver is None:
        return None
    date_long = None
    if pub is not None:
        date_long = _long_date(pub.astimezone(PKT).isoformat())
    return {"gold": gold, "silver": silver, "rate_date": date_long,
            "pub_epoch": pub.timestamp() if pub is not None else None,
            "pub_iso": pub.isoformat() if pub is not None else None,
            "source": source, "priority": priority}


def _gold_links(soup, base):
    """All (article_id, url) pairs whose link mentions gold.

    Article ID = the leading number in the slug (Dunya 985348, UrduPoint
    2299943). Links without a number get id 0 and sort last.
    """
    out = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "gold" not in href.lower():
            continue
        url = urljoin(base, href)
        m = re.search(r"/(\d{5,})[^/]*$", url)
        if not m:
            m = re.search(r"-(\d{5,})\.html", url)
        out.append((int(m.group(1)) if m else 0, url))
    return out


def _fetch(url):
    page = requests.get(url, headers=UA, timeout=20)
    page.raise_for_status()
    return page.text


def _scrape_dunya():
    """Newest Dunya gold article (highest article ID across the Business
    section — both URL styles — and the homepage), parsed for rates.

    v7 fix: v6 took the FIRST gold link off the homepage, which on
    28 Nov 2026 still pointed at Friday's article 985216 while the new
    Saturday article 985348 sat on the Business section. Newest-first
    (highest ID) across all listings, trying up to 3 articles until one
    parses, means a stale homepage link can no longer hide the new one.
    Returns a result dict or None.
    """
    candidates = []
    seen = set()
    for listing in (DUNYA_BUSINESS, DUNYA_BUSINESS2, DUNYA_HOME):
        try:
            html = _fetch(listing)
        except Exception as e:
            print(f"[rates] Dunya listing {listing} failed: {e}")
            continue
        for aid, url in _gold_links(
                BeautifulSoup(html, "html.parser"), "https://dunyanews.tv"):
            if url not in seen:
                seen.add(url)
                candidates.append((aid, url))
    candidates.sort(key=lambda c: -c[0])
    for _, art in candidates[:3]:
        try:
            html = _fetch(art)
        except Exception as e:
            print(f"[rates] Dunya article {art} fetch failed: {e}")
            continue
        text = BeautifulSoup(html, "html.parser").get_text(" ")
        gold, silver = _rates_from_text(text)
        pub = _published_at(html)
        res = _article_result(gold, silver, pub,
                              f"Dunya News (APSGJA): {art}", 0)
        if res is not None and res["rate_date"]:
            return res
        print(f"[rates] Dunya article {art} parsed gold={gold} "
              f"silver={silver} date={res['rate_date'] if res else None} "
              f"— skipping")
    return None


def _scrape_ary():
    """ARY's daily gold article from the homepage.

    Article-style slugs only — the standing /gold-rates-today-in-pakistan
    page is ARY's own live market rate (Rs391,000 on 28 Nov), NOT the
    APSGJA announced rate, so it is deliberately never used. Tries up to
    3 candidate articles in page order; the first dated today wins.
    """
    try:
        html = _fetch(ARY_HOME)
    except Exception as e:
        print(f"[rates] ARY homepage failed: {e}")
        return None
    cands = []
    seen = set()
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        href = a["href"]
        if "gold" not in href.lower():
            continue
        if "gold-rates-today" in href.lower():
            continue
        url = urljoin("https://arynews.tv/", href)
        if url not in seen:
            seen.add(url)
            cands.append(url)
    for art in cands[:3]:
        try:
            html = _fetch(art)
        except Exception as e:
            print(f"[rates] ARY article {art} fetch failed: {e}")
            continue
        text = BeautifulSoup(html, "html.parser").get_text(" ")
        gold, silver = _rates_from_text(text)
        pub = _published_at(html)
        res = _article_result(gold, silver, pub,
                              f"ARY News (APSGJA): {art}", 1)
        if res is not None and res["rate_date"] == _today_long():
            return res
        print(f"[rates] ARY article {art} parsed gold={gold} "
              f"silver={silver} date={res['rate_date'] if res else None} "
              f"— skipping")
    return None


def _scrape_urdupoint():
    """UrduPoint's daily gold article (newest first, highest article ID).

    Best-effort: UrduPoint's listing pages are Cloudflare-challenged
    (403) from servers, so discovery may fail on a given refresh — the
    other three sources cover the rate then. When a listing loads, the
    article itself parses like the others.
    """
    candidates = []
    seen = set()
    for listing in (URDU_BUSINESS, URDU_HOME):
        try:
            html = _fetch(listing)
        except Exception as e:
            print(f"[rates] UrduPoint listing {listing} failed: {e}")
            continue
        for aid, url in _gold_links(
                BeautifulSoup(html, "html.parser"),
                "https://www.urdupoint.com"):
            if url not in seen:
                seen.add(url)
                candidates.append((aid, url))
    candidates.sort(key=lambda c: -c[0])
    for _, art in candidates[:3]:
        try:
            html = _fetch(art)
        except Exception as e:
            print(f"[rates] UrduPoint article {art} fetch failed: {e}")
            continue
        text = BeautifulSoup(html, "html.parser").get_text(" ")
        gold, silver = _rates_from_text(text)
        pub = _published_at(html)
        res = _article_result(gold, silver, pub,
                              f"UrduPoint (APSGJA): {art}", 2)
        if res is not None and res["rate_date"] == _today_long():
            return res
        print(f"[rates] UrduPoint article {art} parsed gold={gold} "
              f"silver={silver} date={res['rate_date'] if res else None} "
              f"— skipping")
    return None


def _extract_investify_payload(html):
    """The Next.js RSC payload object holding `announced` + `recent`.

    The payload sits in the page as an escaped JSON string; find
    `generatedAt`, walk back to its opening brace, unescape, and
    brace-match respecting strings. Returns the dict or None.
    """
    i = html.find("generatedAt")
    if i < 0:
        return None
    start = html.rfind("{", 0, i)
    if start < 0:
        return None
    seg = html[start:start + 400000]
    un = seg.replace('\\"', '"').replace("\\n", " ")
    depth = 0
    instr = False
    esc = False
    end = None
    for k, ch in enumerate(un):
        if instr:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                instr = False
        else:
            if ch == '"':
                instr = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = k + 1
                    break
    if end is None:
        return None
    try:
        return json.loads(un[:end])
    except Exception:
        return None


def _scrape_investify():
    """Investify's own `announced` object: today's APSGJA rate, no
    article needed. No publication time exists for the rate, so it ranks
    after the timed sources (it only wins when it is the only source
    holding today's rate). Its silver is a day behind — announced.silver
    is yesterday's — so it never supplies today's silver.
    """
    try:
        html = _fetch(INVESTIFY_URL)
    except Exception as e:
        print(f"[rates] Investify page failed: {e}")
        return None
    payload = _extract_investify_payload(html)
    if not payload:
        print("[rates] Investify payload not found")
        return None
    # v8: keep the `recent` table for the history merge (see _investify_recent).
    try:
        _recent_cache["ts"] = time.time()
        _recent_cache["rows"] = payload.get("recent") or []
    except Exception:
        pass
    ann = payload.get("announced") or {}
    if ann.get("series") != "apgjsa":
        return None
    day = ann.get("day")
    date_long = _long_from_ymd(day) if day else None
    gold = ann.get("perTola")
    if not isinstance(gold, int) or not (GOLD_MIN <= gold <= GOLD_MAX):
        return None
    silver = None
    sil = ann.get("silver") or {}
    if sil.get("day") == day:
        s = sil.get("perTola")
        if isinstance(s, int) and SILVER_MIN <= s <= SILVER_MAX:
            silver = s
    return {"gold": gold, "silver": silver, "rate_date": date_long,
            "pub_epoch": None, "pub_iso": None,
            "source": f"Investify (APSGJA): {INVESTIFY_URL}",
            "priority": 3}


def _pick(results, key):
    """First-published-wins for one metal among today's rates.

    Among the sources holding a rate dated TODAY, the earliest
    publication time wins; sources with no parseable time rank after
    the timed ones, in the fixed order Dunya, ARY, UrduPoint,
    Investify. Returns the winning result dict or None.
    """
    today = _today_long()
    cands = [r for r in results
             if r.get(key) is not None and r.get("rate_date") == today]
    if not cands:
        return None
    cands.sort(key=lambda r: (r["pub_epoch"] is None,
                              r["pub_epoch"] if r["pub_epoch"] is not None
                              else 0,
                              r["priority"]))
    return cands[0]


def _scrape_karachi():
    """Karachi Sarafa board 24K rate per tola + its update time, from gold.pk.

    Returns (rate, updated_12h, date_long) or raises. gold.pk shows the
    board in plain HTML: <span>As on Fri, Nov 27 2026, 16:23 PST</span>
    and <p class='goldratehome'>Rs. 398000.00</p> — the FIRST goldratehome
    is the 24K 1-tola rate (the next one is 10 grams). Verified 27 Nov
    2026: gold.pk 398,000 at 16:23 PST matches Investify's "Updated
    4:23 PM" and sarafarate.com exactly. v6 also parses the date out of
    the "As on" span ("Nov 27 2026" -> "27 November 2026") so the file
    can show the weekday when the board rate is from a previous day.
    """
    page = requests.get(GOLD_PK_URL, headers=UA, timeout=20)
    page.raise_for_status()
    soup = BeautifulSoup(page.text, "html.parser")
    rate = None
    for p in soup.find_all("p", class_="goldratehome"):
        m = re.search(r"Rs\.?\s*([\d,]+(?:\.\d+)?)", p.get_text(" "))
        if not m:
            continue
        try:
            v = int(float(m.group(1).replace(",", "")))
        except Exception:
            continue
        if KARACHI_MIN <= v <= KARACHI_MAX:
            rate = v
            break
    if rate is None:
        raise RuntimeError("no Karachi rate on gold.pk")
    updated = None
    date_long = None
    m = re.search(r"As on[^<]*?(\d{1,2}):(\d{2})", page.text)
    if m:
        h, mi = int(m.group(1)), m.group(2)
        ap = "PM" if h >= 12 else "AM"
        updated = f"{h % 12 or 12}:{mi} {ap}"
    dm = re.search(r"As on[^<]*?([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4})", page.text)
    if dm:
        mon = _MONTHS.get(dm.group(1))
        if mon:
            date_long = f"{int(dm.group(2))} {mon} {dm.group(3)}"
    return rate, updated, date_long


def _record_history(gold_win, silver_win):
    """Record today's scraped rates into _history (and history.json).

    Only the ANNOUNCEMENT date is recorded, never the scrape date: a
    30 Nov rate served on 1 Dec belongs to 30 Nov. Called at the end of
    _refresh(), when _cache holds the fresh Karachi scrape. A day is
    recorded once its gold rate is known; silver/Karachi are overlaid
    only when this refresh actually produced them (a failed Karachi
    scrape must never record yesterday's board rate under today).
    """
    try:
        if not gold_win or not gold_win.get("rate_date"):
            return
        day = gold_win["rate_date"]
        rec = dict(_history.get(day) or {})
        if gold_win.get("gold") is not None:
            rec["gold24"] = gold_win["gold"]
        if silver_win and silver_win.get("silver") is not None:
            rec["silver"] = silver_win["silver"]
        if not _cache.get("karachi_stale"):
            kr = _cache.get("karachi")
            if kr is not None:
                rec["karachi"] = kr
            if _cache.get("karachi_date"):
                rec["karachi_date"] = _cache["karachi_date"]
        rec["date"] = day
        if rec != _history.get(day):
            _history[day] = rec
            try:
                HISTORY_FILE.write_text(
                    json.dumps(_history, indent=2, sort_keys=True),
                    encoding="utf-8")
            except Exception:
                pass
    except Exception:
        pass


def _investify_recent():
    """Investify's `recent` table (last 30 days) as history entries.

    Each row: {date, gold24, silver, karachi, karachi_high, karachi_low,
    usd, world}. `world` is the international price in rupees:
    round(xau * usd * 11.6638/31.1035) = round(xau * usd * 0.375) — the
    same formula the file's PRICE_CHART uses (verified: 27 Nov
    3653.31 * 276.25 * 0.375 = 378,460). A null dollar carries the last
    known one (28 Nov: no usd, so 276.25 from 27 Nov -> world 378,117,
    matching the file). Rows with no rate at all (e.g. today before the
    announcement) are skipped. Sundays never appear in the table.
    Returns [] on failure — history must never break /rates.
    """
    rows = None
    try:
        if time.time() - _recent_cache.get("ts", 0) < REFRESH_SECONDS:
            rows = _recent_cache.get("rows") or []
    except Exception:
        rows = None
    if rows is None:
        try:
            html = _fetch(INVESTIFY_URL)
            payload = _extract_investify_payload(html)
            rows = (payload or {}).get("recent") or []
            _recent_cache["ts"] = time.time()
            _recent_cache["rows"] = rows
        except Exception as e:
            print(f"[rates] Investify recent failed: {e}")
            return []
    out = []
    last_usd = None
    for r in reversed(rows):  # oldest first, so the dollar carries forward
        try:
            day = _long_from_ymd(r.get("day") or "")
            if not day:
                continue
            ks = r.get("ksja") or {}
            usd = r.get("usdPkr")
            if isinstance(usd, (int, float)):
                last_usd = usd
            xau = r.get("xau")
            world = None
            if isinstance(xau, (int, float)) and last_usd:
                world = round(xau * last_usd * 0.375)
            e = {"date": day,
                 "gold24": r.get("apgjsa"),
                 "silver": r.get("silver"),
                 "karachi": ks.get("close"),
                 "karachi_high": ks.get("high"),
                 "karachi_low": ks.get("low"),
                 "usd": last_usd,
                 "world": world}
            if (e["gold24"] is None and e["silver"] is None
                    and e["karachi"] is None):
                continue
            out.append(e)
        except Exception:
            continue
    out.reverse()  # newest first
    return out


def _merged_history():
    """Merged daily history, newest first, at most 30 days.

    Investify's `recent` table is the base (it has Karachi High/Low,
    dollar and spot); the backend's own record (_history, from its own
    scrapes + the seed) overlays gold/silver/Karachi for the same date
    and wins on a conflict. A Karachi value is overlaid only when its
    board date matches the entry date.
    """
    merged = {}
    for e in _investify_recent():
        merged[e["date"]] = dict(e)
    for day, rec in _history.items():
        e = merged.get(day) or {"date": day, "gold24": None, "silver": None,
                                "karachi": None, "karachi_high": None,
                                "karachi_low": None, "usd": None,
                                "world": None}
        for k in ("gold24", "silver"):
            if rec.get(k) is not None:
                e[k] = rec[k]
        if rec.get("karachi") is not None and rec.get("karachi_date") in (None, day):
            e["karachi"] = rec["karachi"]
        merged[day] = e
    out = [e for e in merged.values()
           if e.get("gold24") is not None or e.get("silver") is not None
           or e.get("karachi") is not None]
    def _key(e):
        try:
            return datetime.strptime(e["date"], "%d %B %Y")
        except Exception:
            return datetime.min
    out.sort(key=_key, reverse=True)
    return out[:30]




def _fuel_num(txt):
    """A price/change number out of a table cell ('Rs 312.00 /litre',
    '▲ +2.00', '• 0.00', '▼ -15.55', 'Rs 3,470 /cylinder')."""
    if txt is None:
        return None
    m = re.search(r"([+-]?\d[\d,]*(?:\.\d+)?)", str(txt).replace(",", ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except Exception:
        return None


def _fuel_date(short):
    """'03/12/2026' -> '3 December 2026'; None when unparseable."""
    try:
        d = datetime.strptime(str(short).strip(), "%d/%m/%Y")
        return f"{d.day} {d.strftime('%B')} {d.year}"
    except Exception:
        return None


def _scrape_fuel():
    """Investify's petrol page: all fuels, history, OGRA calculation.

    The five tables are server-rendered, so plain BeautifulSoup works.
    Tables are found by their header row, never by position (the page
    gains/loses sections). Every value is range-checked; a row that
    fails is skipped, never invented. Returns the fuel dict or None.
    """
    html = _fetch(INVESTIFY_FUEL_URL)
    soup = BeautifulSoup(html, "html.parser")
    # v11: OGRA's own price-publication document — Investify links it as
    # "Open the OGRA document" (e.g. /download/18844 for 3 Dec 2026).
    # The download ID changes with every publication, so the file links
    # the live value from /fuel instead of a hard-coded one.
    ogra_doc = None
    try:
        for _a in soup.find_all("a", href=True):
            if "Open the OGRA document" in _a.get_text(" ", strip=True) \
                    and _a["href"].startswith(
                        "https://www.ogra.org.pk/download/"):
                ogra_doc = _a["href"]
                break
    except Exception:
        ogra_doc = None
    tables = {}
    for t in soup.find_all("table"):
        heads = [c.get_text(" ", strip=True)
                 for c in t.find("tr").find_all(["th", "td"])]
        if heads[:2] == ["Fuel", "Price"]:
            tables["fuels"] = t
        elif heads[:2] == ["Effective", "Petrol"]:
            tables["history"] = t
        elif heads[:2] == ["Component", "Value"]:
            tables["calc"] = t
    if "fuels" not in tables or "history" not in tables:
        raise RuntimeError("fuel tables not found on Investify page")
    fuels = {}
    want = [("Petrol (Motor Spirit)", "petrol"),
            ("High speed diesel", "diesel"),
            ("Kerosene oil", "kerosene"),
            ("Light diesel oil", "ldo"),
            ("High octane", "hobc"),
            ("LPG, per kg", "lpg_kg"),
            ("LPG, 11.8 kg", "lpg_cyl"),
            ("Jet fuel", "jet")]
    for row in tables["fuels"].find_all("tr")[1:]:
        cells = [c.get_text(" ", strip=True)
                 for c in row.find_all(["th", "td"])]
        if len(cells) < 5:
            continue
        key = next((k for p, k in want if cells[0].startswith(p)), None)
        if key is None:
            continue
        price = _fuel_num(cells[1])
        lo, hi = FUEL_RANGES[key]
        if price is None or not (lo <= price <= hi):
            continue
        fuels[key] = {"price": price, "change": _fuel_num(cells[2]),
                      "prev": _fuel_num(cells[3]),
                      "since": _fuel_date(cells[4])}
    if "petrol" not in fuels or "diesel" not in fuels:
        raise RuntimeError("petrol/diesel missing from fuel table")
    history = []
    for row in tables["history"].find_all("tr")[1:]:
        cells = [c.get_text(" ", strip=True)
                 for c in row.find_all(["th", "td"])]
        if len(cells) < 5:
            continue
        day = _fuel_date(cells[0])
        p = _fuel_num(cells[1])
        d = _fuel_num(cells[3])
        if not day or p is None or not (100 <= p <= 600):
            continue
        if d is not None and not (100 <= d <= 700):
            d = None
        history.append({"date": day, "petrol": p,
                        "pc": _fuel_num(cells[2]),
                        "diesel": d, "dc": _fuel_num(cells[4])})
    if not history:
        raise RuntimeError("fuel history table empty")
    calc = {}
    if "calc" in tables:
        want_c = [("Platts average", "platts"),
                  ("Premium including freight", "premium"),
                  ("Cost and freight US$", "cf_usd"),
                  ("SBP exchange rate", "sbp"),
                  ("Cost and freight in rupees", "cf_rs"),
                  ("Incidentals", "incidentals"),
                  ("Ocean loss", "ocean"),
                  ("Cost at Karachi port", "port"),
                  ("Exchange rate adjustment", "exch"),
                  ("Customs duty", "customs"),
                  ("Ex-refinery", "exref"),
                  ("Inland freight", "ifem"),
                  ("Oil marketing company margin", "omc"),
                  ("Dealer margin", "dealer"),
                  ("Price before levies", "before_levies"),
                  ("Petroleum levy Rs", "pl"),
                  ("of which through refineries", "pl_ref"),
                  ("of which in the price", "pl_price"),
                  ("Climate support levy", "csl"),
                  ("Total price per litre", "total")]
        for row in tables["calc"].find_all("tr")[1:]:
            cells = [c.get_text(" ", strip=True)
                     for c in row.find_all(["th", "td"])]
            if len(cells) < 2:
                continue
            key = next((k for p, k in want_c
                        if cells[0].startswith(p)), None)
            if key is not None:
                calc[key] = _fuel_num(cells[1])
    breakdown = None
    if calc.get("total") and calc.get("customs") is not None \
            and calc.get("pl_price") is not None:
        total = calc["total"]
        imp = round(total - (calc.get("customs", 0)
                             + calc.get("ifem", 0) + calc.get("omc", 0)
                             + calc.get("dealer", 0)
                             + calc.get("pl_price", 0)
                             + calc.get("csl", 0)), 2)
        taxes = round(calc.get("customs", 0) + calc.get("pl_price", 0)
                      + calc.get("csl", 0), 2)
        breakdown = {"import": imp, "customs": calc.get("customs"),
                     "ifem": calc.get("ifem"), "omc": calc.get("omc"),
                     "dealer": calc.get("dealer"),
                     "pl": calc.get("pl_price"), "csl": calc.get("csl"),
                     "taxes": taxes,
                     "pct": {k: round(v / total * 100, 1)
                             for k, v in
                             (("import", imp),
                              ("customs", calc.get("customs", 0)),
                              ("ifem", calc.get("ifem", 0)),
                              ("omc", calc.get("omc", 0)),
                              ("dealer", calc.get("dealer", 0)),
                              ("pl", calc.get("pl_price", 0)),
                              ("csl", calc.get("csl", 0)))}}
    stats = None
    try:
        text = soup.get_text(" ", strip=True)
        hm = re.search(r"Highest petrol price\s*Rs\s*([\d,]+\.\d+)\s*on\s*"
                       r"([A-Za-z]+ \d{1,2}, \d{4})", text)
        lm = re.search(r"Lowest petrol price\s*Rs\s*([\d,]+\.\d+)\s*on\s*"
                       r"([A-Za-z]+ \d{1,2}, \d{4})", text)
        rm = re.search(r"Revisions since daily pricing\s*(\d+)", text)
        if hm or lm or rm:
            stats = {"highest": ({"price": float(hm.group(1)
                                                 .replace(",", "")),
                                  "date": hm.group(2)} if hm else None),
                     "lowest": ({"price": float(lm.group(1)
                                                .replace(",", "")),
                                 "date": lm.group(2)} if lm else None),
                     "revisions": int(rm.group(1)) if rm else None}
    except Exception:
        stats = None
    _out = {"fuels": fuels, "history": history,
            "calc": calc or None, "breakdown": breakdown,
            "stats": stats, "date": history[0]["date"]}
    if ogra_doc:
        _out["ogra_doc"] = ogra_doc
    return _out


def _record_fuel_history(rows):
    """Merge scraped history rows into _fuel_history (fuel_history.json).

    Keyed by effective date; a row is only added/updated when it
    changes. The backend's own record wins on a later merge.
    """
    try:
        changed = False
        for r in rows or []:
            day = r.get("date")
            if not day:
                continue
            rec = {"date": day, "petrol": r.get("petrol"),
                   "pc": r.get("pc"), "diesel": r.get("diesel"),
                   "dc": r.get("dc")}
            if rec != _fuel_history.get(day):
                _fuel_history[day] = rec
                changed = True
        if changed:
            FUEL_HISTORY_FILE.write_text(
                json.dumps(_fuel_history, indent=2, sort_keys=True),
                encoding="utf-8")
    except Exception:
        pass


def _merged_fuel_history():
    """Fuel history, newest first, at most 200 days (v10: the full Investify history).

    Scraped table is the base; the backend's own record (seed + days
    it saw itself) overlays and wins on a conflict.
    """
    merged = {}
    try:
        for r in (_fuel_cache.get("_rows") or []):
            merged[r["date"]] = dict(r)
    except Exception:
        pass
    for day, rec in _fuel_history.items():
        merged[day] = dict(rec)
    out = [e for e in merged.values() if e.get("petrol") is not None]

    def _key(e):
        try:
            # v10: a date may carry Investify's "*" marker ("18 April 2026*")
            return datetime.strptime(str(e["date"]).replace("*", ""), "%d %B %Y")
        except Exception:
            return datetime.min
    out.sort(key=_key, reverse=True)
    return out[:200]


def _refresh(force=False):
    with _lock:
        last = _cache.get("fetched_at")
        if not force and last:
            try:
                age = time.time() - datetime.fromisoformat(last).timestamp()
                if age < REFRESH_SECONDS:
                    return
            except Exception:
                pass
        # APSGJA (four sources, first-published-wins) and Karachi
        # (gold.pk) are independent: one failing must never block the
        # other, and each keeps its own stale flag and last good rate.
        results = []
        for fn in (_scrape_dunya, _scrape_ary, _scrape_urdupoint,
                   _scrape_investify):
            try:
                r = fn()
            except Exception as e:
                print(f"[rates] {fn.__name__} raised: {e}")
                r = None
            if r is not None:
                results.append(r)
                print(f"[rates] {fn.__name__}: gold={r['gold']} "
                      f"silver={r['silver']} date={r['rate_date']} "
                      f"pub={r['pub_iso']}")
        now = datetime.now(PKT)
        gold_win = _pick(results, "gold")
        if gold_win is not None:
            gold = gold_win["gold"]
            old_gold = _cache.get("gold24")
            if old_gold is None or gold != old_gold:
                # The rate VALUE changed (a new announcement) — record when.
                _cache["gold_updated_at"] = now.isoformat()
            _cache.update({"gold24": gold,
                           "date": _today_long(),
                           "source": gold_win["source"],
                           "fetched_at": now.isoformat(), "stale": False,
                           "gold_published_at": gold_win["pub_iso"]})
            print(f"[rates] APSGJA gold {gold} via "
                  f"{gold_win['source']}")
        else:
            _cache["stale"] = True
            print("[rates] APSGJA gold: no source has today's rate")
        silver_win = _pick(results, "silver")
        if silver_win is not None:
            _cache.update({"silver": silver_win["silver"],
                           "silver_source": silver_win["source"],
                           "silver_stale": False,
                           "silver_published_at":
                               silver_win["pub_iso"]})
            print(f"[rates] APSGJA silver {silver_win['silver']} via "
                  f"{silver_win['source']}")
        else:
            _cache["silver_stale"] = True
            print("[rates] APSGJA silver: no source has today's rate")
        _cache["fetched_at"] = now.isoformat()
        try:
            kr, kr_upd, kr_date = _scrape_karachi()
        except Exception as e:
            print(f"[rates] Karachi scrape failed: {e}")
            _cache["karachi_stale"] = True
        else:
            upd = {"karachi": kr, "karachi_updated": kr_upd,
                   "karachi_stale": False,
                   "karachi_source": "gold.pk (Karachi Saraf "
                   "Jewellers Association)"}
            if kr_date:
                upd["karachi_date"] = kr_date
            _cache.update(upd)
            print(f"[rates] Karachi {kr} (updated {kr_upd} {kr_date or ''})".strip())
        _record_history(gold_win, silver_win)  # v8: keep the day for /history
        # v9: fuel — independent of gold/Karachi; a failed scrape never
        # blocks the rest, and the last good fuel rate stays served.
        try:
            fr = _scrape_fuel()
        except Exception as e:
            print(f"[rates] fuel scrape failed: {e}")
            _fuel_cache["stale"] = True
        else:
            now_f = datetime.now(PKT)
            fu = fr["fuels"]
            _fuel_cache.update({
                "petrol": fu["petrol"]["price"],
                "diesel": fu["diesel"]["price"],
                "kerosene": fu.get("kerosene", {}).get("price"),
                "ldo": fu.get("ldo", {}).get("price"),
                "hobc": fu.get("hobc", {}).get("price"),
                "lpg_kg": fu.get("lpg_kg", {}).get("price"),
                "lpg_cyl": fu.get("lpg_cyl", {}).get("price"),
                "jet": fu.get("jet", {}).get("price"),
                "date": fr["date"], "fetched_at": now_f.isoformat(),
                "stale": False,
                "source": "Investify (OGRA): " + INVESTIFY_FUEL_URL,
                "fuels": fu,
                "calc": fr["calc"], "breakdown": fr["breakdown"],
                "stats": fr["stats"], "_rows": fr["history"]})
            if fr.get("ogra_doc"):
                _fuel_cache["ogra_doc"] = fr["ogra_doc"]
            _record_fuel_history(fr["history"])
            try:
                FUEL_CACHE_FILE.write_text(
                    json.dumps({k: v for k, v in _fuel_cache.items()
                                if k != "_rows"}, indent=2),
                    encoding="utf-8")
            except Exception:
                pass
            print(f"[rates] fuel {fr['date']}: petrol "
                  f"{_fuel_cache['petrol']} diesel {_fuel_cache['diesel']}")
        try:
            CACHE_FILE.write_text(json.dumps(_cache, indent=2),
                                  encoding="utf-8")
        except Exception:
            pass


@app.get("/health")
def health():
    # UptimeRobot pings this every 5 min; refresh here so the backend
    # re-scrapes on that cadence even when the file is closed. A failed
    # scrape never fails the health check — _refresh() catches it and the
    # last good rate stays served.
    _refresh()
    return {"ok": True}


@app.get("/rates")
def rates():
    _refresh()
    if _cache.get("gold24") is None and _cache.get("karachi") is None:
        return JSONResponse({"ok": False,
                             "error": "no rate available yet, scrape failed"},
                            status_code=502)
    gold_upd_iso = _cache.get("gold_updated_at") or _cache.get("fetched_at")
    gold_upd_date = None
    if gold_upd_iso:
        try:
            gold_upd_date = _long_date(gold_upd_iso)
        except Exception:
            gold_upd_date = None
    return {"ok": True, "gold24": _cache["gold24"],
            "silver": _cache["silver"], "date": _cache["date"],
            "source": _cache["source"], "stale": bool(_cache.get("stale")),
            "fetched_at": _cache["fetched_at"],
            "gold_updated": _time12(gold_upd_iso) if gold_upd_iso else None,
            "gold_updated_date": gold_upd_date,
            "gold_published_at": _cache.get("gold_published_at"),
            "silver_source": _cache.get("silver_source"),
            "silver_stale": bool(_cache.get("silver_stale", True)),
            "silver_published_at": _cache.get("silver_published_at"),
            "karachi": _cache.get("karachi"),
            "karachi_updated": _cache.get("karachi_updated"),
            "karachi_date": _cache.get("karachi_date"),
            "karachi_stale": bool(_cache.get("karachi_stale", True)),
            "karachi_source": _cache.get("karachi_source"),
            "history": _merged_history()}


@app.get("/history")
def history():
    # v8: the last 30 days the backend has seen (Investify `recent` merged
    # with the backend's own record). The file backfills any missed day
    # from this on its next open.
    _refresh()
    return {"ok": True, "history": _merged_history()}


@app.get("/fuel")
def fuel():
    # v9: daily OGRA fuel rates + OGRA calculation + history, scraped
    # from Investify's petrol page. The file calls this on open (and
    # caches same-day); until the first successful scrape it serves
    # the last good rates with stale=true.
    _refresh()
    c = _fuel_cache
    if c.get("petrol") is None:
        return JSONResponse({"ok": False,
                             "error": "no fuel rate available yet, "
                             "scrape failed"}, status_code=502)
    out = {"ok": True,
           "petrol": c.get("petrol"), "diesel": c.get("diesel"),
           "kerosene": c.get("kerosene"), "ldo": c.get("ldo"),
           "hobc": c.get("hobc"), "lpg_kg": c.get("lpg_kg"),
           "lpg_cyl": c.get("lpg_cyl"), "jet": c.get("jet"),
           "date": c.get("date"), "fetched_at": c.get("fetched_at"),
           "stale": bool(c.get("stale")),
           "source": c.get("source"),
           "ogra_doc": c.get("ogra_doc"),
           "fuels": c.get("fuels"),
           "calc": c.get("calc"), "breakdown": c.get("breakdown"),
           "stats": c.get("stats"),
           "full_tank": [{"vehicle": v, "tank": t, "diesel": d}
                         for v, t, d in FUEL_TANKS],
           "history": _merged_fuel_history()}
    return out


@app.get("/", response_class=HTMLResponse)
def index():
    _refresh()
    c = _cache
    body = (f"<h1>APSGJA + Karachi Rates Backend</h1>"
            f"<p>Gold 24K per tola (APSGJA): <b>{c.get('gold24') or '—'}</b><br>"
            f"Silver per tola: <b>{c.get('silver') or '—'}</b><br>"
            f"Date: {c.get('date') or '—'}"
            f"{' (stale — showing last good rate)' if c.get('stale') else ''}<br>"
            f"Source: {c.get('source') or '—'}<br>"
            f"Silver source: {c.get('silver_source') or '—'}</p>"
            f"<p>Karachi board 24K per tola: <b>{c.get('karachi') or '—'}</b><br>"
            f"Updated: {c.get('karachi_updated') or '—'}"
            f"{' (stale — showing last good rate)' if c.get('karachi_stale') else ''}<br>"
            f"Source: {c.get('karachi_source') or '—'}</p>"
            f"<p>Petrol per litre (OGRA): <b>{_fuel_cache.get('petrol') or '—'}</b><br>"
            f"Diesel per litre: <b>{_fuel_cache.get('diesel') or '—'}</b><br>"
            f"Fuel date: {_fuel_cache.get('date') or '—'}"
            f"{' (stale — showing last good rate)' if _fuel_cache.get('stale') else ''}</p>"
            f"<p>JSON: <a href='/rates'>/rates</a> &nbsp; History: <a href='/history'>/history</a> &nbsp; Fuel: <a href='/fuel'>/fuel</a> &nbsp; Health: <a href='/health'>/health</a></p>")
    return body
