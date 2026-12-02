"""The last word of every daily edition (owner, 2026-12-02): the weather in Kyiv as of the morning and the
National Bank's official hryvnia rate.

«Давай ми візьмемо за правило казати щось в кінці про погоду і про курс… погода в Києві була станом на
ранок така-то, стільки-то градусів тепла, морозу, а курс гривні до євро такий-то за Нацбанком.»

Both come straight from the primary source (Open-Meteo, the NBU's open API), not from a retelling, so no
figure is invented. If a source does not answer, its line is left out and the edition goes on without it.
"""
import datetime as dt
import json
from zoneinfo import ZoneInfo

from .http import fetch

KYIV = ZoneInfo("Europe/Kyiv")
KYIV_LAT, KYIV_LON = 50.45, 30.52
WEATHER_URL = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
               "&hourly=temperature_2m,weather_code&timezone=Europe%2FKyiv&start_date={d}&end_date={d}")
WEATHER_PAGE = "https://open-meteo.com/"
NBU_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode={code}&date={d}&json"
NBU_PAGE = "https://bank.gov.ua/ua/markets/exchangerates"

# WMO weather codes (Open-Meteo) in the words of a radio forecast
SKY = {0: "ясно", 1: "переважно ясно", 2: "мінлива хмарність", 3: "хмарно", 45: "туман", 48: "туман з памороззю",
       51: "мряка", 53: "мряка", 55: "густа мряка", 56: "крижана мряка", 57: "крижана мряка",
       61: "невеликий дощ", 63: "дощ", 65: "сильний дощ", 66: "крижаний дощ", 67: "крижаний дощ",
       71: "невеликий сніг", 73: "сніг", 75: "сильний сніг", 77: "сніжна крупа",
       80: "короткочасний дощ", 81: "зливи", 82: "сильні зливи", 85: "снігопад", 86: "сильний снігопад",
       95: "гроза", 96: "гроза з градом", 99: "гроза з градом"}
HOUR_WORDS = {5: "п'ятій", 6: "шостій", 7: "сьомій", 8: "восьмій", 9: "дев'ятій"}


def plural(n, one, few, many):
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def weather_line(date, now, cutoff="08:00", get=fetch):
    """«О сьомій ранку в Києві — мінус 2 градуси, хмарно.» Only an hour that has already passed is
    reported (a run at night must not present a forecast as the morning's weather)."""
    h, m = (int(x) for x in cutoff.split(":"))
    end = min(now.astimezone(KYIV), dt.datetime.fromisoformat(date).replace(hour=h, minute=m, tzinfo=KYIV))
    if end.date().isoformat() != date or end.hour not in HOUR_WORDS:
        return None, None
    data = json.loads(get(WEATHER_URL.format(lat=KYIV_LAT, lon=KYIV_LON, d=date)))
    hourly = data["hourly"]
    stamp = f"{date}T{end.hour:02d}:00"
    i = hourly["time"].index(stamp)
    t, code = hourly["temperature_2m"][i], hourly["weather_code"][i]
    if t is None:
        return None, None
    deg = int(round(t)) or 0
    sign = "мінус " if deg < 0 else ("плюс " if deg > 0 else "")
    temp = f"{sign}{abs(deg)} {plural(deg, 'градус', 'градуси', 'градусів')}"
    sky = SKY.get(code)
    line = f"О {HOUR_WORDS[end.hour]} ранку в Києві — {temp}" + (f", {sky}." if sky else ".")
    return line, {"temperature_c": t, "weather_code": code, "hour": stamp}


def hryvnias(rate):
    uah, kop = divmod(int(round(rate * 100)), 100)
    out = f"{uah} {plural(uah, 'гривня', 'гривні', 'гривень')}"
    if kop:
        out += f" {kop} {plural(kop, 'копійка', 'копійки', 'копійок')}"
    return out


def rates_line(date, get=fetch):
    """«Офіційний курс Нацбанку: долар — 41 гривня 52 копійки, євро — 48 гривень 10 копійок.»"""
    d = date.replace("-", "")
    rates = {}
    for code in ("USD", "EUR"):
        rows = json.loads(get(NBU_URL.format(code=code, d=d)))
        if rows and rows[0].get("rate"):
            rates[code] = rows[0]["rate"]
    if not rates:
        return None, None
    names = {"USD": "долар", "EUR": "євро"}
    parts = [f"{names[c]} — {hryvnias(r)}" for c, r in rates.items()]
    return "Офіційний курс Нацбанку: " + ", ".join(parts) + ".", rates


def lines(date, now, cutoff="08:00", get=fetch):
    """The closing lines, their sources and what went wrong (for the log)."""
    out, sources, log = [], [], {}
    for name, make, page in (("weather", lambda: weather_line(date, now, cutoff, get), WEATHER_PAGE),
                             ("rates", lambda: rates_line(date, get), NBU_PAGE)):
        try:
            line, data = make()
        except Exception as e:  # the edition goes on without this line
            log[name] = f"{type(e).__name__}: {e}"
            continue
        if line:
            out.append(line)
            sources.append({"name": "Open-Meteo" if name == "weather" else "Національний банк України",
                            "url": page, "title": line})
            log[name] = data
        else:
            log[name] = "skipped"
    return out, sources, log
