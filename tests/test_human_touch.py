"""Owner, 2027-01-01: fact check before voicing, «США» declined, greetings, a good story at the end."""
import json

import pytest

from brief import calendar_days, factcheck_llm, spoken, strikes
from brief.speech import speech_text
from test_audio import approved  # noqa: F401  (fixture)
from test_spoken import DATE, _claude, _stories, root  # noqa: F401  (fixture)


@pytest.mark.parametrize("text,said", [
    ("Президент США підписав закон.", "Президент Сполучених Штатів підписав"),
    ("США продовжили захист.", "Сполучені Штати продовжили"),
    ("Заборонили продаж у США автомобілів.", "у Сполучених Штатах автомобілів"),
    ("Переговори з США тривають.", "з Сполученими Штатами"),
    ("Літак прибув із США.", "із Сполучених Штатів"),
    ("Делегація прибула в США.", "в Сполучені Штати"),
    ("Угода між Україною та США.", "та Сполученими Штатами"),
    ("Зеленський подякував США.", "подякував Сполученим Штатам"),
    ("Про це заявили США.", "заявили Сполучені Штати"),
    ("Командування Збройних сил США не отримувало повідомлень.", "сил Сполучених Штатів"),
])
def test_usa_is_declined(text, said):
    assert said in speech_text(text)


def test_case_named_by_claude_must_fit_the_preposition():
    assert "з Сполученими Штатами" in speech_text("Він працює з США.", cases=["ins"])
    assert "до Сполучених Штатів" in speech_text("Він їде до США.", cases=["loc"])


def _seg(i, title, srcs):
    return {"id": i, "title": title, "sentences": [{"text": title}], "regions": [],
            "sources": [{"item_id": k, "published_at": "2026-12-31T13:00:00+00:00", "name": k, "url": k} for k in srcs]}


def _it(seg, line, rank):
    return {"ids": [seg["id"]], "title": seg["title"], "lines": [line], "sources": seg["sources"], "rank": rank, "retold": True}


def test_victims_told_apart_are_not_counted_again():
    ev = {"big": "Унаслідок російського удару по Харкову загинула дитина",
          "dup": "Російська армія вдарила дроном по автівці в Харкові, унаслідок чого загинула дитина",
          "her": "На Херсонщині через російські обстріли загинула людина, 16 людей поранені",
          "sum": "На Сумщині через російський удар дроном загинула людина",
          "off": "СБУ затримала в Харкові офіцера бригади безпілотних систем, підозрюваного в роботі на росіян"}
    apart = _seg("a", "Удар по Харкову", ["big"])
    apart.update(score_breakdown={"impact": 1}, coverage=20)
    segs = [apart, _seg("h", "Обстріли Херсонщини: загинула людина", ["her"]),
            _seg("s", "Удар по Сумщині: загинула людина", ["sum", "dup"]), _seg("o", "Затримання", ["off", "dup"])]
    items = [_it(segs[0], "Російський дрон убив хлопця в Харкові.", 0), _it(segs[1], ev["her"] + ".", 1),
             _it(segs[2], ev["sum"] + ".", 2), _it(segs[3], ev["off"] + ".", 3)]
    out, log = strikes.build_digest(items, {s["id"]: s for s in segs}, ev, "2027-01-01")
    assert log["merged"] and log["killed"] == 2 and log["injured"] == 16  # Kherson and Sumy, not the boy
    assert any(it["ids"] == ["o"] for it in out)  # the arrest stays a story of its own


def _check(text, ev):
    return spoken.check_text(text, ev)


def test_factcheck_corrects_removes_and_checks_again(monkeypatch):
    a = {"ids": ["a"], "title": "А", "lines": ["Уряд виділив 5 млн гривень.", "Гроші вже витратили."]}
    b = {"ids": ["b"], "title": "Б", "lines": ["Суд визнав його винним.", "Ще речення."]}
    d = {"ids": ["d"], "title": "Удари", "digest": {"killed": 2, "injured": 0, "regions": {}},
         "lines": ["Унаслідок російських ударів за добу в Україні загинули щонайменше 2 людини.",
                   "Найбільше постраждалих на Харківщині.", "У Сумах поранено людину."]}
    rounds = [[{"n": 1, "kind": "meaning", "why": "", "fix": "Уряд планує виділити 5 млн гривень."},
               {"n": 2, "kind": "unsupported", "why": "", "fix": ""},
               {"n": 3, "kind": "meaning", "why": "", "fix": "Суд призначив 99 засідань."},  # invented: not used
               {"n": 5, "kind": "double_count", "why": "", "fix": ""}], []]
    monkeypatch.setattr(factcheck_llm, "ask_factcheck", lambda *x: rounds.pop(0))
    items, teaser, log = factcheck_llm.review([a, b, d], "гроші", lambda r: {"s": "Уряд планує виділити 5 млн гривень"}, _check, "m")
    assert [r["lines"] for r in items] == [["Уряд планує виділити 5 млн гривень."], ["У Сумах поранено людину."]]
    assert log["clean"] and log["rounds"] == 2 and teaser == "гроші" and "digest" not in items[1]
    assert len(a["lines"]) == 2


def test_factcheck_down_means_no_computed_sum(monkeypatch):
    def down(*a):
        raise RuntimeError("no network")
    monkeypatch.setattr(factcheck_llm, "ask_factcheck", down)
    d = {"ids": ["d"], "title": "", "digest": {"regions": {}},
         "lines": ["Унаслідок російських ударів за добу в Україні загинули щонайменше 2 людини.", "У Сумах поранено людину."]}
    items, _, log = factcheck_llm.review([d], None, lambda r: {}, _check, "m")
    assert items[0]["lines"] == ["У Сумах поранено людину."] and "error" in log


def test_greetings():
    g = calendar_days.greeting
    assert g("2027-01-01")[0] == "Вітаємо вас із Новим роком. Дякуємо, що слухаєте випуски новин від «ПроМедіа»."
    assert g("2027-01-01", heavy=True)[0] is None
    assert g("2027-05-02")[0] == "Християни східного обряду святкують Великдень. Вітаємо всіх, хто святкує."
    assert "ітаємо" not in g("2027-05-02", heavy=True)[0]
    assert "ітаємо" not in g("2027-11-27")[0]  # a day of mourning
    assert g("2027-03-09")[0] is None  # the moon decides: not without news of it
    assert g("2027-01-02") == (None, [])


def test_promo_on_some_days_only():
    cfg = {"weekdays": [1, 4], "lines": ["а", "б"]}
    assert calendar_days.promo("2027-01-02", cfg) is None
    assert {calendar_days.promo("2027-01-05", cfg), calendar_days.promo("2027-01-08", cfg)} == {"а", "б"}


def test_good_story_ends_the_news(root, monkeypatch):  # noqa: F811
    st = _stories(root)
    assert len(st) >= 3
    monkeypatch.setattr(spoken, "ask_claude", _claude({"teaser": "", "teaser_parts": [], "closing_story": 1, "stories": [
        {"story_ids": [s["id"]], "section": "ukraine", "title": "Т", "text": s["sentences"][0]["text"]} for s in st[:3]]}))
    monkeypatch.setattr(strikes, "tells_strike", lambda r: False)
    monkeypatch.setattr(factcheck_llm, "ask_factcheck", lambda *a: [])
    s = spoken.build(DATE, budget=5000)
    ids = [x["id"] for x in s["segments"]]
    assert ids[-3:] == ["closing", "story-3", "outro"]
    assert s["segments"][-2]["from_stories"] == [st[1]["id"]]
    assert s["log"]["factcheck"]["clean"]
    assert "ElevenLabs Impact" in s["segments"][-1]["sentences"][0]["text"]


def test_closing_story_is_not_cut_for_length():
    items = [{"ids": [str(n)], "section": "world", "lines": ["а"]} for n in range(3)]
    items[2]["closing"] = True
    assert [r["ids"] for r in spoken.shorten_block(items, "world")] == [["0"], ["2"]]


def test_greetings_do_not_name_a_newsroom():
    # owner, 01.01.2027: the edition is generated, there is no newsroom behind it
    from brief.util import config
    cal = config("calendar.json")
    said = [cal["greeting"]] + [d.get(k, "") for d in cal["days"] for k in ("fact", "greeting")]
    assert not any("редакці" in t.lower() for t in said)


def test_theme_of_the_day_opens_the_edition(root, monkeypatch):  # noqa: F811
    st = _stories(root)[:3]
    say = [dict(story_ids=[s["id"]], section=sec, title="Т", text=s["sentences"][0]["text"])
           for s, sec in zip(st, ("world", "ukraine", "world"))]
    calls = []

    def claude(*a):
        calls.append(a)
        bad = [dict(say[0], text="Уряд Франції виділив 999 млн.")] + say[1:]
        return {"teaser": "", "teaser_parts": [], "closing_story": -1, "theme": "компенсації за житло",
                "stories": bad if len(calls) == 1 else say}, {}
    monkeypatch.setattr(spoken, "ask_claude", claude)
    s = spoken.build(DATE, budget=5000)
    assert len(calls) == 2 and "Франції" in calls[1][-1] and s["log"]["theme_retry"]
    ids = [x["id"] for x in s["segments"] if x["id"] != "promo"]
    assert ids == ["intro", "section-theme", "story-1", "section-ukraine", "story-2", "section-world", "story-3", "outro"]
    assert s["segments"][0]["sentences"][0]["text"].endswith("двадцятого жовтня. Тема дня — компенсації за житло.")
    assert s["segments"][2]["from_stories"] == [st[0]["id"]]


def test_only_stories_on_air_make_a_heavy_day(root, monkeypatch):  # noqa: F811
    from brief import calendar_days as cd
    monkeypatch.setattr(cd, "greeting", lambda date, heavy=False: (None if heavy else "Вітаємо вас.", ["x"]))
    st = _stories(root)[:3]
    for dead, said in ((0, True), (20, False)):
        monkeypatch.setattr(strikes, "_figures", lambda t, n=dead: {"killed": n} if t == st[2]["sentences"][0]["text"] else {})
        monkeypatch.setattr(spoken, "ask_claude", _claude({"teaser": "", "stories": [
            {"story_ids": [s["id"]], "section": "ukraine", "title": "Т", "text": s["sentences"][0]["text"]} for s in st]}))
        s = spoken.build(DATE, budget=5000)
        assert ("Вітаємо" in s["segments"][0]["sentences"][0]["text"]) is said
        short = spoken.build(DATE, budget=1)  # only the first two stories are left
        assert "Вітаємо" in short["segments"][0]["sentences"][0]["text"]
