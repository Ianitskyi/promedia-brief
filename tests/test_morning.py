"""Weather and NBU rate close every edition (owner, 02–03.12.2026)."""
import json

from brief import morning
from brief.spoken import add_glosses
from brief.strikes import pick


def fake_get(url):
    if "open-meteo" in url:
        return json.dumps({"hourly": {"time": ["2026-12-03T07:00", "2026-12-03T08:00"],
                                      "temperature_2m": [-5.4, -4.6], "weather_code": [3, 71]},
                           "daily": {"temperature_2m_max": [-1.6], "temperature_2m_min": [-6.0]}}).encode()
    rate = 45.2112 if "USD" in url else 49.1101
    return json.dumps([{"rate": rate, "cc": "X"}]).encode()


def test_weather_and_rate_lines():
    lines, sources, log = morning.lines("2026-12-03", get=fake_get)
    assert lines == [
        "Погода в Києві: зранку мінус п'ять градусів, удень до мінус двох градусів, невеликий сніг.",
        "Офіційний курс Національного банку: долар — сорок п'ять гривень двадцять одна копійка, "
        "євро — сорок дев'ять гривень одинадцять копійок.",
    ]
    assert [s["item_id"] for s in sources] == ["service:weather", "service:nbu"] and not log


def test_service_down_leaves_line_out():
    def down(url):
        raise OSError("no network")
    lines, sources, log = morning.lines("2026-12-03", get=down)
    assert lines == [] and set(log) == {"weather", "rate"}


def test_degree_forms():
    assert morning.degrees(1) == "плюс один градус"
    assert morning.degrees(0) == "нуль градусів"
    assert morning.degrees_gen(21) == "плюс двадцяти одного градуса"
    assert morning.hryvnias(41.0) == "сорок одна гривня"


def test_banderol_gloss():
    items = [{"lines": ["Загинули щонайменше 7 людей.", "Російська «Бандероль» влучила в автовокзал."]},
             {"lines": ["Ще одна «Бандероль» упала на поле."]}]
    assert add_glosses(items) == ["banderol"]
    assert items[0]["lines"][2].startswith("«Бандероль» — це нова російська малогабаритна крилата ракета")
    assert len(items[1]["lines"]) == 1  # once per edition
    explained = [{"lines": ["Росія вдарила ракетою «Бандероль»."]}]
    assert add_glosses(explained) == []


def test_pick_at_least():
    # Kyiv 03.12.2026: two reports about one victim (the Opera's artist) must not outweigh 9 and 10
    figs = [{"n": 1, "item_id": "a"}, {"n": 1, "item_id": "b"}, {"n": 4, "item_id": "c"},
            {"n": 9, "item_id": "d"}, {"n": 10, "item_id": "e"}]
    chosen, values = pick(figs)
    assert chosen["n"] == 9 and values == [1, 4, 9, 10]
    # reports that disagree with no confirmation still give the smallest
    assert pick([{"n": 6, "item_id": "a"}])[0]["n"] == 6


def test_budget_shared_by_weekdays_only():
    # owner, 03.12.2026: no weekend editions — 20 weekdays from 4 to 31 December share the credits
    from brief.spoken import day_budget
    cfg = {"monthly_credits": 30000, "reserve": 0.1, "edition_weekdays": [0, 1, 2, 3, 4]}
    usage = {"2026-12": {"characters": 2429}}
    assert day_budget("2026-12-04", cfg, usage) == int((27000 - 2429) / 20)
    every_day = dict(cfg, edition_weekdays=list(range(7)))
    assert day_budget("2026-12-04", every_day, usage) == int((27000 - 2429) / 28)
