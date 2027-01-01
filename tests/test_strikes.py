"""Strike digest: one summary story with a verified, never-inflated sum (brief/strikes.py)."""
from brief import strikes
from brief.strikes import clause_figure, lead_sentences, pick

DATE = "2026-11-15"
T = "2026-11-15T05:30:00+00:00"


def test_clause_counts():
    assert clause_figure("Одна людина загинула") == ("killed", 1)
    assert clause_figure("14 постраждали") == ("injured", 14)
    assert clause_figure("шестеро людей дістали поранення") == ("injured", 6)
    assert clause_figure("Внаслідок атаки двоє чоловіків 42 і 45 років загинули") == ("killed", 2)
    assert clause_figure("Жінка віком 55 років перебуває у важкому стані, її госпіталізували") is None or \
        clause_figure("Жінка віком 55 років перебуває у важкому стані, її госпіталізували")[1] != 55


def test_doubtful_clauses_are_skipped():
    assert clause_figure("загинули двоє і поранені п'ятеро") is None          # both kinds: can't tell
    assert clause_figure("з початку року загинули 120 цивільних") is None      # longer period
    assert clause_figure("загинули троє військових") is None                   # not civilians
    assert clause_figure("ударили 90 дронами по 14 населених пунктах") is None  # no casualties
    assert clause_figure("поранені 3 або 4 людини") is None                    # two numbers


def test_pick_takes_confirmed_largest_or_smallest():
    f = lambda n, i: {"n": n, "item_id": i}
    assert pick([f(13, "a"), f(32, "b"), f(32, "c")])[0]["n"] == 32  # 32 confirmed twice
    assert pick([f(3, "a"), f(14, "b")])[0]["n"] == 3                 # disagree, none confirmed
    assert pick([f(5, "a")])[0]["n"] == 5


def seg(sid, sentence, items):
    return {"id": sid, "title": sentence, "sentences": [{"text": sentence}],
            "sources": [{"item_id": i, "name": "Медіа", "url": f"https://x/{i}", "published_at": T} for i in items]}


def test_digest_merges_and_never_adds_within_a_region():
    evidence = {
        "a": "Росіяни атакували Харків дронами. Одна людина загинула, 14 постраждали, серед них четверо дітей.",
        "b": "Через російські обстріли на Харківщині постраждали 14 людей.",  # same people again
        "c": "РФ вдарила по Запоріжжю: 32 людини поранені.",
        "d": "Російський удар по Запоріжжю 15 листопада: поранені 32 людини.",
        "e": "Ворог атакував Ізраїль, загинули 5 людей.",  # not a region of Ukraine
    }
    stories = [seg("s1", "Удар по Харкову.", ["a", "b"]), seg("s2", "Удар по Запоріжжю.", ["c", "d"]),
               seg("s3", "Новина про економіку.", []), seg("s4", "Удар по Ізраїлю.", ["e"])]
    by_id = {s["id"]: s for s in stories}
    items = [{"ids": [s["id"]], "title": s["title"], "lines": [s["sentences"][0]["text"]],
              "sources": s["sources"], "rank": n, "retold": False} for n, s in enumerate(stories)]
    out, log = strikes.build_digest(items, by_id, evidence, DATE)
    assert log["merged"] and log["killed"] == 1 and log["injured"] == 14 + 32
    digest = out[0]
    assert digest["lines"][0] == ("Унаслідок російських ударів за добу в Україні загинула щонайменше 1 людина, "
                                  "ще щонайменше 46 людей поранено.")
    assert "s3" not in digest["ids"] and any(it["ids"] == ["s3"] for it in out)


def test_old_reports_are_not_counted():
    evidence = {"a": "Росіяни вдарили по Сумах 3 листопада: загинули двоє людей.",
                "b": "Росіяни атакували Херсон, двоє людей поранені."}
    stories = [seg("s1", "x", ["a"]), seg("s2", "y", ["b"])]
    result, log = strikes.tally(stories, evidence, DATE)
    assert result["killed"] == 0 and result["injured"] == 2
    assert any("інша дата" in x["skipped"] for x in log)


def test_no_digest_for_a_single_strike_story():
    evidence = {"a": "Росіяни атакували Харків. Одна людина загинула."}
    s = seg("s1", "Удар по Харкову.", ["a"])
    items = [{"ids": ["s1"], "title": "x", "lines": ["x"], "sources": s["sources"], "rank": 0, "retold": False}]
    assert strikes.build_digest(items, {"s1": s}, evidence, DATE) == (items, None)


def test_lead_grammar():
    r = lambda k, i: {"killed": k, "injured": i, "regions": {}}
    assert lead_sentences(r(3, 0)) == ["Унаслідок російських ударів за добу в Україні загинули щонайменше 3 людини."]
    assert lead_sentences(r(0, 21)) == ["Унаслідок російських ударів за добу в Україні поранено щонайменше 21 людину."]
    assert lead_sentences(r(0, 0)) == []


def _items(stories):
    return [{"ids": [s["id"]], "title": s["title"], "lines": [s["sentences"][0]["text"]],
             "sources": s["sources"], "rank": n, "retold": False} for n, s in enumerate(stories)]


def test_one_event_is_not_counted_in_two_regions():
    """17.11.2026: a round-up line about Komyshuvakha and the Crimean bridge added the same 72 for Crimea."""
    evidence = {
        "a": "Удар РФ по школі у Комишувасі Запорізької області: 72 загинули.",
        "b": "У Комишувасі через російську атаку загинули 72 людини, а окупанти заявили про удар по Кримському "
             "мосту — головне за 15 листопада.",
        "c": "Російські окупанти обстріляли Крим, троє загиблих.",
        "d": "Росіяни атакували Харків, загинули 5 людей.",
        "e": "Удар РФ по Павлограду на Дніпропетровщині: загинули 5 людей.",
    }
    stories = [seg("s1", "x", ["a"]), seg("s2", "y", ["b"]), seg("s3", "z", ["c"]), seg("s4", "w", ["d"]),
               seg("s5", "v", ["e"])]
    result, log = strikes.tally(stories, evidence, DATE)
    assert "crimea" not in result["regions"]
    assert result["killed"] == 72 + 5  # the second 5 is very likely the same people
    reasons = " ".join(x["skipped"] for x in log)
    assert "огляд" in reasons and "Крим" in reasons and "та сама цифра" in reasons


def test_a_very_large_figure_is_told_apart_and_the_rest_is_summed():
    """Owner, 17.11.2026: Komyshuvakha's 72 (final toll of an earlier attack) is its own story;
    the other strikes are still one summary, which then starts with «Крім того»."""
    evidence = {"a": "Удар РФ по Запоріжжю: 72 загинули.", "b": "Росіяни атакували Миколаїв, двоє загиблих.",
                "c": "Росіяни атакували Харків, троє поранені."}
    stories = [seg("s1", "Удар x", ["a"]), seg("s2", "Удар y", ["b"]), seg("s3", "Удар z", ["c"])]
    items = _items(stories)
    out, log = strikes.build_digest(items, {s["id"]: s for s in stories}, evidence, DATE, max_region_killed=20)
    assert log["merged"] and log["killed"] == 2 and log["injured"] == 3 and log["apart"] == ["s1"]
    assert out[0]["ids"] == ["s1"]
    assert out[1]["lines"][0].startswith("Крім того, унаслідок інших російських ударів за добу в Україні загинули "
                                         "щонайменше 2 людини")


def test_older_figure_in_a_lead_gives_way_to_the_headline():
    it = {"ids": ["s1"], "lines": ["Росіяни вдарили КАБами по школі в Комишувасі Запорізької області: наразі "
                                   "відомо про 31 загиблого і 5 поранених.", "Тривають пошуки."],
          "sources": [{"item_id": "a", "title": "У Комишувасі завершили пошуково-рятувальні роботи - кількість "
                                                "загиблих зросла до 72"}]}
    log = strikes.freshen([it])
    assert it["lines"] == ["У Комишувасі завершили пошуково-рятувальні роботи — кількість загиблих зросла до 72.",
                           "Тривають пошуки."]
    assert len(log) == 1


def test_a_headline_about_another_place_does_not_replace_a_line():
    it = {"ids": ["s1"], "lines": ["Окупанти вдарили по Запоріжжю, загинув водій та ще одну людину поранено."],
          "sources": [{"item_id": "a", "title": "Шестеро людей травмовані: війська РФ атакували Черкащину балістикою"}]}
    assert strikes.freshen([it]) == [] and it["lines"][0].startswith("Окупанти вдарили по Запоріжжю")


def test_freshen_keeps_a_second_strike_in_the_same_city():
    # Lesson 12.12.2026: the 6 dead in a minibus are another strike, not an old count of the bus with 20
    it = {"ids": ["z"], "sources": [{"title": "Через російський удар по автобусу у Запоріжжі загинули 20 людей - головне"}],
          "lines": ["У Запоріжжі під час удару по автобусу загинули 20 людей.",
                    "У Запоріжжі через удар по маршрутці загинули 6 людей."]}
    strikes.freshen([it])
    assert it["lines"][1].endswith("загинули 6 людей.")
    assert strikes.TAIL.sub("", "Загинули 20 людей — головне") == "Загинули 20 людей"
