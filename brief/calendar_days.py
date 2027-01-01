"""Holidays and days of remembrance in the intro, and the short promo between the blocks (owner, 2027-01-01).

config/calendar.json holds the days. Every community gets the same form: what is celebrated, then one greeting for
all who celebrate. Days of mourning and days after a deadly night get the fact without congratulations. Days that
depend on the sighting of the moon have a window and are named only when the day's own news names them, once.
"""
import datetime as dt
import re

from .util import ROOT, config, load_json


def _matches(day, date):
    return date in day.get("dates", []) or date[5:] == day.get("every_year")


def _in_news(date, pattern):
    pool = load_json(ROOT / "data" / "raw" / f"{date}.json", {}) or {}
    return any(re.search(pattern, x.get("title") or "", re.I) for x in pool.get("items", []))


def _said_before(date, day):
    d = dt.date.fromisoformat(date)
    for k in range(1, 4):
        old = load_json(ROOT / "editions" / (d - dt.timedelta(days=k)).isoformat() / "spoken.json", {}) or {}
        if day["id"] in (old.get("log", {}).get("calendar") or []):
            return True
    return False


def greeting(date, heavy=False, cfg=None):
    """(text or None, ids of the days named)."""
    cfg = cfg or config("calendar.json")
    days = [d for d in cfg["days"] if _matches(d, date)
            and (not d.get("needs_news") or (_in_news(date, d["needs_news"]) and not _said_before(date, d)))]
    facts = [d["fact"] for d in days if d.get("fact")]
    joyful = [d for d in days if not d.get("mourning")]
    parts = list(facts)
    if joyful and len(joyful) == len(days) and not heavy:
        parts.append(joyful[0].get("greeting") or cfg["greeting"])
    return (" ".join(parts) or None), [d["id"] for d in days]


def promo(date, cfg):
    d = dt.date.fromisoformat(date)
    days, lines = cfg.get("weekdays", []), cfg.get("lines", [])
    if d.weekday() not in days or not lines:
        return None
    week = d.toordinal() // 7
    return lines[(week * len(days) + days.index(d.weekday())) % len(lines)]
