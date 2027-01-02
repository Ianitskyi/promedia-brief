"""What the last editions said, so that a story is not told twice (owner, 02.01.2027: the boy killed in
Kharkiv opened the edition a day after he had opened the previous one). demo/ keeps only the newest edition."""
import datetime as dt

from .util import ROOT, load_json, write_json

STORE = ROOT / "data" / "aired.json"
DAYS = 3


def record(date, segments):
    store = load_json(STORE) or {}
    store[date] = [{"title": s.get("title"), "text": " ".join(x["text"] for x in s["sentences"])}
                   for s in segments if s["kind"] == "story" and s["sentences"]]
    write_json(STORE, {d: store[d] for d in sorted(store)[-DAYS - 1:]})


def before(date):
    """{date: stories} of the editions of the DAYS days before this one."""
    first = (dt.date.fromisoformat(date) - dt.timedelta(days=DAYS)).isoformat()
    return {d: v for d, v in sorted((load_json(STORE) or {}).items()) if first <= d < date}


def note(date):
    lines = [f"- {d}: {s['text']}" for d, stories in before(date).items() for s in stories]
    return "" if not lines else (
        "\n\nУже прозвучало в попередніх випусках (це не джерело фактів):\n" + "\n".join(lines)
        + "\nНе розповідай про ці події вдруге, навіть іншими словами, як сцену чи приклад у темі дня. Виняток — "
          "справді нове: тоді кажи лише про нове, без переказу старого.")
