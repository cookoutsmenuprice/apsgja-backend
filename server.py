#!/usr/bin/env python3
"""
APSGJA Gold & Silver Rate Backend for Nabeel's Tax Calculator file.
Port 8003 (8000 = Video Downloader, 8001 = voice backend, 8002 = gas/wasa).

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
reads today's APSGJA rate from Dunya News and the live Karachi board rate
from gold.pk, and serves both as JSON. The file calls it when it opens
and every 5 minutes while it stays open; if the server is not running,
the file shows its built-in snapshot instead. UptimeRobot pings /health
every 5 minutes, which also triggers a refresh, so the backend keeps
fetching fresh rates even when the file is closed.

HOW IT GETS THE RATES
---------------------
APSGJA:
1. GET https://dunyanews.tv/ (homepage) and take the first link to a
   Business gold article, e.g. /index.php/en/Business/984133-gold-silver-
   prices-decline-in-local-and-international-markets
2. GET that article and read the two rates from its sentences:
   gold  = the "to Rs376,336" after "24-karat gold per tola fell by ..."
   silver = the "to Rs4,600" after "silver per tola declined by ..."
3. Both values are range-checked (gold 200,000-600,000; silver 2,000-10,000).
   A bad value is rejected and the last good rate is served instead.
Karachi board:
1. GET https://gold.pk/ and take the first <p class='goldratehome'> —
   "Rs. 398000.00" is the 24K rate per tola (the next one is 10 grams).
2. Read its update time from the "As on Fri, Nov 27 2026, 16:23 PST" span
   and report it as 12-hour time ("4:23 PM").
3. Range-checked the same way (200,000-600,000).

PRIVACY / SAFETY
----------------
* No private data is involved at all: only the public APSGJA and Karachi
  board rates are fetched, from Dunya News and gold.pk, and served to the file.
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
  GET  /        -> tiny status page
"""
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

HERE = Path(__file__).resolve().parent
CACHE_FILE = HERE / "rates_cache.json"
PKT = ZoneInfo("Asia/Karachi")
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                    "Chrome/120 Mobile Safari/537.36"}
HOME_URL = "https://dunyanews.tv/"
BUSINESS_URL = "https://dunyanews.tv/index.php/en/Business/"
GOLD_PK_URL = "https://gold.pk/"
GOLD_MIN, GOLD_MAX = 200_000, 600_000
SILVER_MIN, SILVER_MAX = 2_000, 10_000
KARACHI_MIN, KARACHI_MAX = 200_000, 600_000
REFRESH_SECONDS = 5 * 60  # re-scrape at most every 5 minutes

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"],
                   allow_headers=["*"])

_lock = threading.Lock()
_cache = {"gold24": None, "silver": None, "date": None,
          "source": None, "fetched_at": None, "stale": True,
          "gold_updated_at": None,
          "karachi": None, "karachi_updated": None,
          "karachi_date": None,
          "karachi_stale": True, "karachi_source": None}
if CACHE_FILE.exists():
    try:
        _cache.update(json.loads(CACHE_FILE.read_text(encoding="utf-8")))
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


def _rates_from_text(text):
    """Gold/silver per tola out of a Dunya gold article's plain text.

    Sentence-based: a rate counts only when it sits in a sentence that
    names the metal AND says per tola, and the number follows a rate
    marker ("to Rs", "at Rs", "down to Rs", "settled at Rs", ...).
    Change amounts ("rose by Rs4,700", "increased by Rs7,800") never
    match, because they follow "by", not "to"/"at". The 10-gram price
    never matches, because its sentence says "10 grams", not per tola.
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
                val = _num(m.group(1))
                if val is not None and lo <= val <= hi:
                    return val
        return None

    gold = _metal_rate("gold", GOLD_MIN, GOLD_MAX)
    silver = _metal_rate("silver", SILVER_MIN, SILVER_MAX)
    return gold, silver


def _find_gold_article(soup):
    """First /Business/ link whose URL mentions gold, or None."""
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/Business/" in href and "gold" in href.lower():
            return href if href.startswith("http") else \
                "https://dunyanews.tv" + href
    return None


def _scrape():
    """Returns (gold24, silver, source) or raises."""
    art = None
    for listing in (HOME_URL, BUSINESS_URL):
        try:
            page = requests.get(listing, headers=UA, timeout=20)
            page.raise_for_status()
        except Exception:
            continue
        art = _find_gold_article(
            BeautifulSoup(page.text, "html.parser"))
        if art:
            break
    if not art:
        raise RuntimeError("no gold article link on Dunya homepage "
                           "or Business page")
    page = requests.get(art, headers=UA, timeout=20)
    page.raise_for_status()
    text = BeautifulSoup(page.text, "html.parser").get_text(" ")
    gold, silver = _rates_from_text(text)
    if gold is None or silver is None:
        raise RuntimeError(f"could not parse rates from {art} "
                           f"(gold={gold}, silver={silver})")
    return gold, silver, f"Dunya News (APSGJA): {art}"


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
        months = {"Jan": "January", "Feb": "February", "Mar": "March",
                  "Apr": "April", "May": "May", "Jun": "June",
                  "Jul": "July", "Aug": "August", "Sep": "September",
                  "Oct": "October", "Nov": "November", "Dec": "December"}
        mon = months.get(dm.group(1))
        if mon:
            date_long = f"{int(dm.group(2))} {mon} {dm.group(3)}"
    return rate, updated, date_long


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
        # APSGJA (Dunya) and Karachi (gold.pk) are independent: one
        # failing must never block the other, and each keeps its own
        # stale flag and last good rate.
        try:
            gold, silver, source = _scrape()
        except Exception as e:
            print(f"[rates] APSGJA scrape failed: {e}")
            _cache["stale"] = True
        else:
            now = datetime.now(PKT)
            old_gold = _cache.get("gold24")
            if old_gold is None or gold != old_gold:
                # The rate VALUE changed (a new announcement) — record when.
                _cache["gold_updated_at"] = now.isoformat()
            _cache.update({"gold24": gold, "silver": silver,
                           "date": _today_long(), "source": source,
                           "fetched_at": now.isoformat(), "stale": False})
            print(f"[rates] APSGJA {gold} / {silver} ({_cache['date']})")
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
            "karachi": _cache.get("karachi"),
            "karachi_updated": _cache.get("karachi_updated"),
            "karachi_date": _cache.get("karachi_date"),
            "karachi_stale": bool(_cache.get("karachi_stale", True)),
            "karachi_source": _cache.get("karachi_source")}


@app.get("/", response_class=HTMLResponse)
def index():
    _refresh()
    c = _cache
    body = (f"<h1>APSGJA + Karachi Rates Backend</h1>"
            f"<p>Gold 24K per tola (APSGJA): <b>{c.get('gold24') or '—'}</b><br>"
            f"Silver per tola: <b>{c.get('silver') or '—'}</b><br>"
            f"Date: {c.get('date') or '—'}"
            f"{' (stale — showing last good rate)' if c.get('stale') else ''}<br>"
            f"Source: {c.get('source') or '—'}</p>"
            f"<p>Karachi board 24K per tola: <b>{c.get('karachi') or '—'}</b><br>"
            f"Updated: {c.get('karachi_updated') or '—'}"
            f"{' (stale — showing last good rate)' if c.get('karachi_stale') else ''}<br>"
            f"Source: {c.get('karachi_source') or '—'}</p>"
            f"<p>JSON: <a href='/rates'>/rates</a> &nbsp; Health: <a href='/health'>/health</a></p>")
    return body
