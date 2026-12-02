"""Owner's remarks on the edition of 2 December 2026."""
import datetime as dt
import json

from brief import morning
from brief.classify import detect_places
from brief.cluster import gazetteer_from_config
from brief.speech import spell_numbers
from brief.util import config


def test_number_at_the_end_of_a_phrase_takes_the_case_of_its_preposition():
    assert spell_numbers("Загинув чоловік, кількість поранених зросла до 5.") == \
        "Загинув чоловік, кількість поранених зросла до п'яти."
    assert spell_numbers("кількість зросла з 3 до 21, а") == "кількість зросла з трьох до двадцяти одного, а"
    assert spell_numbers("о 7:41") == "о сім:сорок один"  # times are not touched here


def test_odesa_city_is_odesa_region():
    gaz = gazetteer_from_config(config("regions.json"))
    assert detect_places("Росія атакувала житловий сектор Одеси", gaz) == {"odesa"}
    assert detect_places("В Одесі загорілася будівля", gaz) == {"odesa"}
    assert detect_places("дронами по центру Сум", gaz) == {"sumy"}


def _get(url):
    if "open-meteo" in url:
        return json.dumps({"hourly": {"time": [f"2026-12-02T{h:02d}:00" for h in range(24)],
                                      "temperature_2m": [-1.6] * 24, "weather_code": [3] * 24}}).encode()
    return json.dumps([{"rate": 41.5236 if "USD" in url else 48.1}]).encode()


def test_weather_and_rate_close_the_edition():
    lines, sources, _ = morning.lines("2026-12-02", dt.datetime(2026, 12, 2, 5, 41, tzinfo=dt.timezone.utc), "08:00", _get)
    assert lines == ["О сьомій ранку в Києві — мінус 2 градуси, хмарно.",
                     "Офіційний курс Нацбанку: долар — 41 гривня 52 копійки, євро — 48 гривень 10 копійок."]
    assert len(sources) == 2
    assert spell_numbers(lines[1]).endswith("сорок одна гривня п'ятдесят дві копійки, євро — сорок вісім гривень десять копійок.")


def test_no_forecast_passed_off_as_the_morning_weather():
    lines, _, log = morning.lines("2026-12-02", dt.datetime(2026, 12, 2, 0, 20, tzinfo=dt.timezone.utc), "08:00", _get)
    assert not any("Києві" in l for l in lines) and log["weather"] == "skipped"


def test_a_failing_source_only_drops_its_line():
    def get(url):
        if "bank.gov.ua" in url:
            raise OSError("down")
        return _get(url)
    lines, _, log = morning.lines("2026-12-02", dt.datetime(2026, 12, 2, 5, 41, tzinfo=dt.timezone.utc), "08:00", get)
    assert len(lines) == 1 and "OSError" in log["rates"]
