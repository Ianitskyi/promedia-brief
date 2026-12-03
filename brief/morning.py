"""The edition's closing service lines: Kyiv weather in the morning and the NBU official hryvnia rate.

Owner, 02.12.2026: every edition ends with them; 03.12.2026 they were still missing. The figures come
from public data services (Open-Meteo, the National Bank of Ukraine), never from Claude, and are spelled
out here so the voice reads them with the right gender and case. If a service does not answer, its line
is left out — a guessed temperature or rate is worse than none."""
import json

from .http import fetch
from .speech import cardinal, cardinal_case

KYIV = (50.4501, 30.5234)
WEATHER_URL = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
               "&hourly=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min"
               "&timezone=Europe%2FKyiv&start_date={date}&end_date={date}")
NBU_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode={code}&date={ymd}&json"
WEATHER_PAGE = "https://open-meteo.com/"
NBU_PAGE = "https://bank.gov.ua/ua/markets/exchangerates"

# WMO weather codes (Open-Meteo) → a short spoken phrase
SKY = {0: "ясно", 1: "переважно ясно", 2: "мінлива хмарність", 3: "хмарно", 45: "туман", 48: "туман",
       51: "мряка", 53: "мряка", 55: "мряка", 56: "мряка й ожеледь", 57: "мряка й ожеледь",
       61: "невеликий дощ", 63: "дощ", 65: "сильний дощ", 66: "дощ і ожеледь", 67: "дощ і ожеледь",
       71: "невеликий сніг", 73: "сніг", 75: "сильний сніг", 77: "сніг", 80: "злива", 81: "злива",
       82: "сильна злива", 85: "снігопад", 86: "сильний снігопад", 95: "гроза", 96: "гроза з градом",
       99: "гроза з градом"}


def plural(n, one, few, many):
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def degrees(t):
    n = round(t)
    sign = "мінус " if n < 0 else ("плюс " if n > 0 else "")
    return f"{sign}{cardinal(abs(n))} {plural(n, 'градус', 'градуси', 'градусів')}"


def degrees_gen(t):
    """After «до»: «до мінус двох градусів», «до плюс одного градуса», «до нуля»."""
    n = round(t)
    if n == 0:
        return "нуля"
    sign = "мінус " if n < 0 else "плюс "
    noun = "градуса" if abs(n) % 10 == 1 and abs(n) % 100 != 11 else "градусів"
    return f"{sign}{cardinal_case(abs(n), 'gen')} {noun}"


def hryvnias(rate):
    uah = int(rate)
    kop = round((rate - uah) * 100)
    if kop == 100:
        uah, kop = uah + 1, 0
    text = f"{cardinal(uah, feminine=True)} {plural(uah, 'гривня', 'гривні', 'гривень')}"
    if kop:
        text += f" {cardinal(kop, feminine=True)} {plural(kop, 'копійка', 'копійки', 'копійок')}"
    return text


def weather_line(data, hour=8):
    """«Погода в Києві: зранку мінус два градуси, удень до плюс одного градуса, хмарно.»"""
    hourly = data["hourly"]
    i = next(k for k, t in enumerate(hourly["time"]) if t.endswith(f"T{hour:02d}:00"))
    morning = hourly["temperature_2m"][i]
    code = hourly["weather_code"][i]
    t_max = data["daily"]["temperature_2m_max"][0]
    line = f"Погода в Києві: зранку {degrees(morning)}"
    if round(t_max) > round(morning):
        line += f", удень до {degrees_gen(t_max)}"
    sky = SKY.get(code)
    return line + (f", {sky}." if sky else ".")


def rate_line(usd, eur):
    """«Офіційний курс Національного банку: долар — сорок одна гривня …, євро — …»"""
    return f"Офіційний курс Національного банку: долар — {hryvnias(usd)}, євро — {hryvnias(eur)}."


def _nbu(code, date, get):
    rows = json.loads(get(NBU_URL.format(code=code, ymd=date.replace("-", ""))))
    return float(rows[0]["rate"])


def lines(date, get=fetch):
    """(spoken lines, sources, log). get(url) -> bytes; tests pass a fake."""
    out, sources, log = [], [], {}
    try:
        data = json.loads(get(WEATHER_URL.format(lat=KYIV[0], lon=KYIV[1], date=date)))
        out.append(weather_line(data))
        sources.append({"item_id": "service:weather", "name": "Open-Meteo", "url": WEATHER_PAGE,
                        "title": "Погода в Києві"})
    except Exception as e:  # noqa: BLE001 — a missing service line must not stop the edition
        log["weather"] = str(e)[:200]
    try:
        out.append(rate_line(_nbu("USD", date, get), _nbu("EUR", date, get)))
        sources.append({"item_id": "service:nbu", "name": "Національний банк України", "url": NBU_PAGE,
                        "title": "Офіційний курс гривні"})
    except Exception as e:  # noqa: BLE001
        log["rate"] = str(e)[:200]
    return out, sources, log
