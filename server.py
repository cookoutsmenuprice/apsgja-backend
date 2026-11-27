#!/usr/bin/env python3
"""
APSGJA Gold & Silver Rate Backend for Nabeel's Tax Calculator file.
Port 8003 (8000 = Video Downloader, 8001 = voice backend, 8002 = gas/wasa).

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
public API for the APSGJA rate: the file by itself cannot fetch it, and the
free proxies / RSS feeds do not carry it either. So this small server does
what the file cannot: it reads today's APSGJA rate from Dunya News
(their daily gold article, found on the homepage) and serves it as JSON.
The file calls it when it opens; if the server is not running, the file
shows its built-in snapshot instead.

HOW IT GETS THE RATE
--------------------
1. GET https://dunyanews.tv/ (homepage) and take the first link to a
   Business gold article, e.g. /index.php/en/Business/984133-gold-silver-
   prices-decline-in-local-and-international-markets
2. GET that article and read the two rates from its sentences:
   gold  = the "to Rs376,336" after "24-karat gold per tola fell by ..."
   silver = the "to Rs4,600" after "silver per tola declined by ..."
3. Both values are range-checked (gold 200,000-600,000; silver 2,000-10,000).
   A bad value is rejected and the last good rate is served instead.

PRIVACY / SAFETY
----------------
* No private data is involved at all: only the public APSGJA rate is
  fetched, from Dunya News, and served to the file.
* The server only listens on 127.0.0.1 - nobody else on the network
  can reach it. The JSON is served with CORS open (*) so the file://
  page and the app's WebView can both read it.
* The last good rate is kept in rates_cache.json next to this file, so
  a restart keeps serving it until a fresh scrape succeeds.

ENDPOINTS
---------
  GET  /health  -> {"ok": true}
  GET  /rates   -> {"ok": true, "gold24": 376336, "silver": 4600,
                    "date": "22 November 2026",
                    "source": "Dunya News (APSGJA)", "stale": false,
                    "fetched_at": "2026-11-22T19:30:00+05:00"}
                    On scrape failure with a cached rate: same shape with
                    "stale": true. With no rate at all: {"ok": false, ...}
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
GOLD_MIN, GOLD_MAX = 200_000, 600_000
SILVER_MIN, SILVER_MAX = 2_000, 10_000
REFRESH_SECONDS = 30 * 60  # re-scrape at most every 30 minutes

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"],
                   allow_headers=["*"])

_lock = threading.Lock()
_cache = {"gold24": None, "silver": None, "date": None,
          "source": None, "fetched_at": None, "stale": True}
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
        try:
            gold, silver, source = _scrape()
        except Exception as e:
            print(f"[rates] scrape failed: {e}")
            _cache["stale"] = True
            return
        now = datetime.now(PKT)
        _cache.update({"gold24": gold, "silver": silver,
                       "date": _today_long(), "source": source,
                       "fetched_at": now.isoformat(), "stale": False})
        try:
            CACHE_FILE.write_text(json.dumps(_cache, indent=2),
                                  encoding="utf-8")
        except Exception:
            pass
        print(f"[rates] {gold} / {silver} ({_cache['date']})")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/rates")
def rates():
    _refresh()
    if _cache.get("gold24") is None:
        return JSONResponse({"ok": False,
                             "error": "no rate available yet, scrape failed"},
                            status_code=502)
    return {"ok": True, "gold24": _cache["gold24"],
            "silver": _cache["silver"], "date": _cache["date"],
            "source": _cache["source"], "stale": bool(_cache.get("stale")),
            "fetched_at": _cache["fetched_at"]}


@app.get("/", response_class=HTMLResponse)
def index():
    _refresh()
    c = _cache
    body = (f"<h1>APSGJA Rates Backend</h1>"
            f"<p>Gold 24K per tola: <b>{c.get('gold24') or '—'}</b><br>"
            f"Silver per tola: <b>{c.get('silver') or '—'}</b><br>"
            f"Date: {c.get('date') or '—'}"
            f"{' (stale — showing last good rate)' if c.get('stale') else ''}<br>"
            f"Source: {c.get('source') or '—'}</p>"
            f"<p>JSON: <a href='/rates'>/rates</a> &nbsp; Health: <a href='/health'>/health</a></p>")
    return body
