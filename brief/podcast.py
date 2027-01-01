"""Podcast feed for Spotify, Apple Podcasts, YouTube and others (owner, 2027-01-01): podcast/feed.xml.

Each published daily edition becomes an episode. Only editions that say aloud that they were made with AI are
added: Apple Podcasts guideline 1.11 wants it in the audio as well as in the description. The last `keep` episodes
stay on the site, so the GitHub Pages size limit is never reached.
"""
import datetime as dt
import html
import shutil
from email.utils import format_datetime
from xml.sax.saxutils import escape, quoteattr

from .speech import MONTHS_GEN
from .util import ROOT, config, load_json, now_utc, write_json

AI_WORDS = "штучного інтелекту"


def _description(d, cfg):
    out = []
    for seg in d["segments"]:
        if seg["kind"] == "story":
            links = ", ".join(f'<a href="{html.escape(x["url"])}">{html.escape(x["name"])}</a>' for x in seg["sources"][:3])
            out.append(f"<li>{html.escape(seg.get('title') or '')}: {links}</li>")
    return f"<p>{html.escape(cfg['ai_note'])}</p><p>Новини й першоджерела:</p><ul>{''.join(out)}</ul>"


def feed_xml(episodes, cfg):
    site = cfg["site"].rstrip("/")
    q = lambda p: quoteattr(f"{site}/{p}")  # noqa: E731
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" '
           'xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">',
           "<channel>", f"<title>{escape(cfg['title'])}</title>", f"<link>{site}/</link>",
           f"<atom:link href={q('podcast/feed.xml')} rel=\"self\" type=\"application/rss+xml\"/>",
           "<language>uk</language>", f"<description>{escape(cfg['description'] + ' ' + cfg['ai_note'])}</description>",
           f"<copyright>{escape(cfg['author'])}</copyright>",
           f"<itunes:author>{escape(cfg['author'])}</itunes:author>",
           f"<itunes:owner><itunes:name>{escape(cfg['author'])}</itunes:name><itunes:email>{escape(cfg['email'])}</itunes:email></itunes:owner>",
           f"<itunes:image href={q('podcast/cover.jpg')}/>",
           '<itunes:category text="News"><itunes:category text="Daily News"/></itunes:category>',
           "<itunes:explicit>false</itunes:explicit>", "<itunes:type>episodic</itunes:type>"]
    for e in episodes:
        out += ["<item>", f"<title>{escape(e['title'])}</title>",
                f"<description><![CDATA[{e['description'].replace(']]>', '')}]]></description>",
                f"<link>{site}/</link>", f"<guid isPermaLink=\"false\">brief-{e['date']}</guid>",
                f"<pubDate>{e['published']}</pubDate>",
                f"<enclosure url={q('podcast/' + e['file'])} length=\"{e['bytes']}\" type=\"audio/mpeg\"/>",
                f"<itunes:duration>{round(e['duration'])}</itunes:duration>",
                "<itunes:explicit>false</itunes:explicit>", "<itunes:episodeType>full</itunes:episodeType>", "</item>"]
    return "\n".join(out + ["</channel>", "</rss>", ""])


def add(date, root=ROOT, now=None):
    """Add the published edition to the feed. Returns the feed path, or None when the edition may not go there."""
    cfg = config("editorial.json")["podcast"]
    d = load_json(root / "demo" / f"{date}-daily.json")
    if d is None or not any(AI_WORDS in t for seg in d["segments"] if seg["kind"] == "outro" for t in seg["text"]):
        return None
    folder = root / "podcast"
    folder.mkdir(exist_ok=True)
    episodes = load_json(folder / "episodes.json", []) or []
    old = next((e for e in episodes if e["date"] == date), None)
    y, m, day = (int(x) for x in date.split("-"))
    name = f"brief-{date}-{d['script_sha256'][:8]}.mp3"  # a corrected edition gets a new address, the same guid
    shutil.copyfile(root / d["audio"], folder / name)
    episodes = [e for e in episodes if e["date"] != date] + [{
        "date": date, "title": f"Новини: {day} {MONTHS_GEN[m - 1]} {y} року", "file": name,
        "bytes": (folder / name).stat().st_size, "duration": d["duration_sec"],
        "published": old["published"] if old else format_datetime((now or now_utc()).astimezone(dt.timezone.utc)),
        "description": _description(d, cfg)}]
    episodes = sorted(episodes, key=lambda e: e["date"], reverse=True)[:cfg["keep"]]
    for f in folder.glob("brief-*.mp3"):
        if f.name not in {e["file"] for e in episodes}:
            f.unlink()
    write_json(folder / "episodes.json", episodes)
    path = folder / "feed.xml"
    path.write_text(feed_xml(episodes, cfg), encoding="utf-8")
    return path
