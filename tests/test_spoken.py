"""Daily spoken edition: Claude's retelling is checked claim by claim; budget; one player."""
import json
import shutil

import pytest

from brief import featured, review, spoken

from test_audio import approved  # noqa: F401  (fixture)

DATE = "2026-10-20"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@pytest.fixture
def root(approved, monkeypatch):  # noqa: F811
    monkeypatch.setattr(review, "EDITIONS", approved / "editions")
    monkeypatch.setattr(spoken, "EDITIONS", approved / "editions")
    monkeypatch.setattr(spoken, "USAGE", approved / "data" / "tts-usage.json")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(spoken, "ask_proofreader", lambda *a, **k: [])
    monkeypatch.setattr(spoken.factcheck_llm, "ask_factcheck", lambda *a: [])
    monkeypatch.setattr(spoken, "ask_cases", lambda *a: [])
    return approved


def _stories(root):
    a = json.loads((root / "editions" / DATE / "approved.json").read_text())
    return [s for s in a["segments"] if s["kind"] == "story" and s["block"] in ("national", "regional")]


def _claude(answer):
    return lambda *a, **k: (answer, {"model": "test"})


def test_checked_retelling_is_used_and_invented_facts_fall_back(root, monkeypatch):
    nat, reg = _stories(root)[:2]
    monkeypatch.setattr(spoken, "ask_claude", _claude({
        "teaser": "компенсації за зруйноване житло",
        "stories": [
            {"story_ids": [nat["id"]], "title": "Компенсації",
             "text": "Уряд виділив 2,5 млрд гривень на компенсації за зруйноване житло. Рішення ухвалили на засіданні."},
            # 400 children is not in the source: this retelling must not be read
            {"story_ids": [reg["id"]], "title": "Садок", "text": "У Луцьку відкрили підземний садок на 400 дітей."},
        ]}))
    s = spoken.build(DATE, budget=5000)
    stories = [seg for seg in s["segments"] if seg["kind"] == "story"]
    assert stories[0]["retold"] and stories[0]["sentences"][0]["text"].startswith("Уряд виділив 2,5 млрд")
    assert stories[0]["sources"] == nat["sources"]
    bad = next(seg for seg in stories if seg["from_stories"] == [reg["id"]])
    assert not bad["retold"] and [x["text"] for x in bad["sentences"]] == [x["text"] for x in reg["sentences"]]
    assert any("«400»" in p for r in s["log"]["rejected"] for p in r["problems"])
    left = [seg["id"] for seg in _stories(root)[2:]]
    assert s["log"]["left_out"] == left and len(stories) == 2  # what Claude left out stays out
    assert s["segments"][0]["sentences"][0]["text"] == \
        "Це BRIEF. Головне за добу станом на ранок вівторка двадцятого жовтня: компенсації за зруйноване житло."
    assert "сайті BRIEF" in s["segments"][-1]["sentences"][0]["text"]
    assert review.load_script(DATE, "spoken")["script_sha256"] == s["script_sha256"]


@pytest.mark.parametrize("text,problem", [
    ("Сьогодні уряд виділив 2,5 млрд гривень на компенсації.", "відносне слово часу"),
    ("Уряд Франції виділив 2,5 млрд гривень на компенсації.", "Франції"),
    ("Прем'єр сказав: «це історичне рішення».", "quote"),
])
def test_check_rejects_relative_time_new_names_and_quotes(text, problem):
    ev = {"a": "Уряд виділив 2,5 млрд гривень на компенсації. Рішення ухвалили на засіданні уряду."}
    assert any(problem in p for p in spoken.check_text(text, ev))
    assert spoken.check_text("Уряд виділив 2,5 млрд гривень на компенсації.", ev) == []


def test_merged_stories_may_not_add_up_figures():
    ev = {"a": "У Дніпрі загинули 3 людини.", "b": "У Харкові загинули 3 людини."}
    assert spoken.check_text("Загалом загинули 3 людини в Дніпрі та 3 у Харкові.", ev, merged=True)
    assert not spoken.check_text("У Дніпрі загинули 3 людини. У Харкові — теж 3.", ev, merged=True)


def test_teaser_with_numbers_or_unknown_names_is_dropped(root, monkeypatch):
    nat = _stories(root)[0]
    monkeypatch.setattr(spoken, "ask_claude", _claude({"teaser": "2,5 млрд на житло", "stories": [
        {"story_ids": [nat["id"]], "title": "Компенсації", "text": "Уряд виділив 2,5 млрд гривень на компенсації."}]}))
    s = spoken.build(DATE, budget=5000)
    assert s["segments"][0]["sentences"][0]["text"] == "Це BRIEF. Головне за добу станом на ранок вівторка двадцятого жовтня."
    # Owner, 18.11.2026: the outro says "as of the morning" too, not just "BRIEF for the 20th".
    assert s["segments"][-1]["sentences"][0]["text"].startswith("Це був BRIEF станом на ранок вівторка двадцятого жовтня.")
    assert not spoken.check_teaser("рішення Нацбанку", {"a": "Уряд виділив гроші."})


def test_without_api_key_the_approved_sentences_are_read(root, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    s = spoken.build(DATE, budget=5000)
    assert s["retold"] == 0 and s["stories"] == len(_stories(root))
    assert s["log"]["llm_error"] == "no ANTHROPIC_API_KEY"
    p = root / "editions" / DATE / "approved.json"
    a = json.loads(p.read_text())
    story = next(seg for seg in a["segments"] if seg["kind"] == "story")
    story["sentences"][0]["text"] = "Сьогодні " + story["sentences"][0]["text"]
    a["script_sha256"] = review.script_hash({"segments": a["segments"]})
    p.write_text(json.dumps(a, ensure_ascii=False))
    s = spoken.build(DATE, budget=5000)
    assert s["log"]["dropped_relative_time"] == [story["id"]]  # «сьогодні» is wrong when heard later


def test_budget_shares_the_rest_of_the_month_and_cuts_the_least_important(root, monkeypatch):
    cfg = {"monthly_credits": 30000, "reserve": 0.1, "credits_per_char": 1.0}
    assert spoken.day_budget("2026-11-01", cfg, {}) == 900  # 27 000 / 30 days
    assert spoken.day_budget("2026-11-30", cfg, {"2026-11": {"characters": 26000}}) == 1000
    assert spoken.day_budget("2026-11-30", cfg, {"2026-11": {"characters": 30000}}) == 0
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    full = spoken.build(DATE, budget=100000)
    short = spoken.build(DATE, budget=1)
    assert short["stories"] == 2 < full["stories"]  # min_stories keeps an edition audible
    assert short["log"]["cut_for_budget"]
    # Lesson 10.12.2026: over budget with min_stories left, the stories are shortened, not sent to the free voice
    two = short
    leads = sum(len(seg["sentences"]) for seg in two["segments"] if seg["kind"] == "story")
    assert leads == two["stories"] and two["log"]["trimmed_for_budget"]
    assert spoken.record_usage(DATE, 800, "elevenlabs") == 800
    assert spoken.record_usage(DATE, 900, "elevenlabs") == 900  # a re-render replaces the day's count


def test_tampered_spoken_script_is_refused(root, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    spoken.build(DATE, budget=5000)
    p = root / "editions" / DATE / "spoken.json"
    d = json.loads(p.read_text())
    d["segments"][1]["sentences"][0]["text"] = "Вигадана новина."
    p.write_text(json.dumps(d, ensure_ascii=False))
    with pytest.raises(review.ApprovalError, match="modified"):
        review.load_script(DATE, "spoken")


@needs_ffmpeg
def test_daily_edition_replaces_the_one_player(root, cli, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    cli(root, "spoken", "--date", DATE, "--no-llm", "--budget", "5000")
    cli(root, "render", "--date", DATE, "--provider", "mock", "--script", "spoken", "--variant", "daily")
    m = json.loads((root / "editions" / DATE / "render-daily.json").read_text())
    assert m["script"] == "spoken"
    monkeypatch.setattr(featured, "EDITIONS", root / "editions")
    monkeypatch.setattr(featured, "DEMO", root / "demo")
    monkeypatch.setattr(featured.aired, "STORE", root / "aired.json")
    monkeypatch.setattr(featured, "ROOT", root)
    with pytest.raises(featured.FeatureError, match="mock"):
        featured.feature(DATE)
    m.update(provider="elevenlabs")
    (root / "editions" / DATE / "render-daily.json").write_text(json.dumps(m))
    with pytest.raises(featured.FeatureError, match="audio check"):
        featured.feature(DATE)
    m["asr"] = {"mean_cer": 0.05, "failed": []}
    (root / "editions" / DATE / "render-daily.json").write_text(json.dumps(m))
    (root / "demo").mkdir(exist_ok=True)
    (root / "demo" / "2026-10-19-daily.mp3").write_bytes(b"old")
    (root / "demo" / "2026-10-19-daily").mkdir()
    (root / "demo" / "2026-10-29-demo-elevenlabs.json").write_text("{}")
    featured.feature(DATE)
    idx = json.loads((root / "demo" / "index.json").read_text())
    assert [d["id"] for d in idx["demos"]] == [f"{DATE}-daily"]
    d = json.loads((root / idx["demos"][0]["file"]).read_text())
    assert (root / d["audio"]).exists() and d["segments"][0]["kind"] == "intro" and d["asr_mean_cer"] == 0.05
    assert not (root / "demo" / "2026-10-19-daily.mp3").exists()  # yesterday's daily audio is gone
    assert not (root / "demo" / "2026-10-19-daily").exists()
    stories = [x for x in d["segments"] if x["kind"] == "story"]
    assert all((root / x["audio"]).is_file() and x["duration_sec"] > 0 for x in d["segments"])
    assert stories[0]["topics"] and "regions" in stories[0]  # the site orders stories by these
    assert (root / "demo" / "2026-10-29-demo-elevenlabs.json").exists()  # hand-made demos stay


def test_intro_date_in_genitive():
    from brief.speech import date_words_gen
    assert date_words_gen("2026-11-17") == "сімнадцятого листопада"
    assert date_words_gen("2026-11-23") == "двадцять третього листопада"
    assert date_words_gen("2026-11-03") == "третього листопада"
    assert date_words_gen("2026-11-30") == "тридцятого листопада"


def test_kerch_bridge_name():
    """Owner, 2026-11-20: say «Керченський міст», not «Кримський міст», in every case."""
    from brief.spoken import apply_terms, check_text
    assert apply_terms("Кримський міст закрили.") == "Керченський міст закрили."
    assert apply_terms("Рух Кримським мостом перекрито, черга до Кримського мосту.") == \
        "Рух Керченським мостом перекрито, черга до Керченського мосту."
    assert apply_terms("Вибухи біля кримського мосту") == "Вибухи біля керченського мосту"
    assert apply_terms("Кримський півострів") == "Кримський півострів"
    # the retelling may use our name even though the source says «Кримський»
    ev = {"a": "Сили оборони уразили Кримський міст 20 листопада."}
    assert check_text("Сили оборони уразили Керченський міст 20 листопада.", ev) == []


def test_weekday_in_intro_and_outro_date():
    # Owner, 27.11.2026: «станом на ранок п'ятниці 27 листопада», not just the date.
    from brief.speech import weekday_gen
    assert weekday_gen("2026-11-27") == "п'ятниці"
    assert weekday_gen("2026-11-23") == "понеділка"
    assert weekday_gen("2026-11-25") == "середи"
    assert weekday_gen("2026-11-29") == "неділі"
    import json
    daily = json.load(open("config/editorial.json", encoding="utf-8"))["daily"]
    assert "{weekday_gen} {date_words_gen}" in daily["intro"]
    assert "{weekday_gen} {date_words_gen}" in daily["outro"]


def test_proofreader_fixes_typos_but_not_facts(monkeypatch):
    # owner, 26.12.2026: both broken lines came word for word from the sources
    lines = ["САП повідомиили про нові підозри двом учасникам.",
             "Їх звинувачують, які привласнили понад 21,5 млн грн на закупівлі вугілля для військових частин.",
             "Поранені 5 людей, повідомила поліція.",
             "Влада не вважає інцидент навмисною атакою."]
    item = {"ids": ["a"], "lines": list(lines)}
    good = ["САП повідомили про нові підозри двом учасникам.",
            "Їх звинувачують у тому, що вони привласнили понад 21,5 млн грн на закупівлі вугілля для військових частин."]
    monkeypatch.setattr(spoken, "ask_proofreader", lambda *a: [
        {"n": 0, "text": good[0]}, {"n": 1, "text": good[1]},
        {"n": 2, "text": "Поранені 6 людей, повідомила поліція."},
        {"n": 3, "text": "Влада вважає інцидент навмисною атакою."}, {"n": 99, "text": "зайве"}])
    log = spoken.proofread([item], lambda r: {"src": " ".join(lines)}, "test")
    assert item["lines"] == good + lines[2:]
    assert len(log["fixed"]) == 2 and len(log["refused"]) == 2

    def down(*a):
        raise RuntimeError("no network")
    monkeypatch.setattr(spoken, "ask_proofreader", down)
    assert "error" in spoken.proofread([item], lambda r: {}, "test") and item["lines"][0] == good[0]


def test_among_is_not_wednesday_and_a_sentence_may_end_after_a_quote():
    # 26.12.2026: two good retellings were rejected for these, and the broken source lines were read
    ev = {"a": "НАБУ повідомило про підозри у справі «Карфаген». Підозрюють посадовця і двох представників фірми."}
    assert spoken.check_text("НАБУ повідомило про підозри у справі «Карфаген». Ідеться про посадовця.", ev) == []
    assert spoken.check_text("Підозрюють трьох. Серед них посадовець. Є травмовані.", ev) == []
    assert spoken.check_text("Підозрюють посадовця, засідання в середу.", ev)
    assert spoken.check_text("Підозрюють посадовця, суд у травні.", ev)


def _item(section, n, size, digest=None):
    return {"ids": [f"{section}{n}"], "section": section, "lines": ["а" * size], **({"digest": digest} if digest else {})}


def test_blocks_are_balanced_and_the_strike_summary_stays():
    # owner, 26.12.2026: Ukraine and the world of about the same length
    items = [_item("ukraine", n, 400) for n in range(6)] + [_item("ukraine", 6, 400, {"killed": 1})] \
        + [_item("world", n, 400) for n in range(4)]
    out = spoken.balance(items, 1.35)
    ids = [r["ids"][0] for r in out]
    assert "ukraine6" in ids and "ukraine5" not in ids and ids[:2] == ["ukraine0", "ukraine1"]
    size = spoken.longer_block(out)[1]
    assert size["world"] == 1600 and size["ukraine"] <= 1.35 * size["world"]
    assert spoken.balance(items, 1.35, floor=4400) == items  # not at the price of a too short edition
    only = [r for r in items if r["section"] == "ukraine"]
    assert spoken.balance(only, 1.35) == only  # a day without world news


@needs_ffmpeg
def test_two_named_blocks_with_jingles(root, cli, monkeypatch):
    first, second = _stories(root)[:2]
    monkeypatch.setattr(spoken, "ask_claude", _claude({"teaser": "", "teaser_parts": [], "stories": [
        {"story_ids": [first["id"]], "section": "world", "title": "А", "text": first["sentences"][0]["text"]},
        {"story_ids": [second["id"]], "section": "ukraine", "title": "Б", "text": second["sentences"][0]["text"]}]}))
    s = spoken.build(DATE, budget=5000)
    assert [x["id"] for x in s["segments"]] == ["intro", "section-ukraine", "story-1", "promo", "section-world", "story-2", "outro"]  # a Tuesday: promo
    assert s["segments"][1]["sentences"][0]["text"] == "Новини України."
    assert s["segments"][2]["from_stories"] == [second["id"]]
    cli(root, "render", "--date", DATE, "--provider", "mock", "--script", "spoken", "--variant", "daily")
    m = json.loads((root / "editions" / DATE / "render-daily.json").read_text())
    from brief import audio
    jingles = {k: audio.duration(root / "audio" / f"{k}.mp3") for k in ("intro", "bumper", "outro")}
    want = sum(x["duration_sec"] for x in m["segments"]) + jingles["intro"] + jingles["outro"] + 3 * (jingles["bumper"] + 0.25)
    assert abs(m["full"]["duration_sec"] - want) < 1  # before each block and before the sign-off


@pytest.mark.parametrize("title,world", [
    ("Трамп пообіцяв нові ракети Patriot для України через союзників по НАТО", True),
    ("Фінляндія збила російську ракету Х-101", True),
    ("Литва заборонила росіянам купувати нерухомість", True),  # pressure on Russia
    ("Японія виділить рекордні 78,5 млрд доларів на оборону", False),  # does not concern Ukraine
    ("У Києві 11 постраждалих через російську атаку", False),
])
def test_world_candidates_concern_ukraine(title, world):
    from brief.world import is_world
    assert is_world([title]) is world


def test_editions_every_day():
    # owner, 26.12.2026: weekends too; the settings and the schedule must agree
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    daily = json.loads((root / "config" / "editorial.json").read_text(encoding="utf-8"))["daily"]
    assert daily["edition_weekdays"] == list(range(7))
    assert '- cron: "41 5 * * *"' in (root / ".github" / "workflows" / "daily-edition.yml").read_text(encoding="utf-8")
