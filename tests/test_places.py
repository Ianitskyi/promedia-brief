"""Stress of village names from Ukrainian Wikipedia (owner, 2026-11-17: «Садо́ве», not «Са́дове»)."""
import json

from brief import places
from brief.speech import apply_stress


def fake_wiki(url, **kw):
    if "list=search" in url:
        return json.dumps({"query": {"search": [{"title": "Садове (Херсонський район)"},
                                                {"title": "Садове (Генічеський район)"},
                                                {"title": "Садове (Сумський район)"}]}}).encode()
    return json.dumps({"query": {"pages": [
        {"title": "Садове (Херсонський район)",
         "extract": "Садо́ве (в минулому — Фалєєвка) — село в Україні, у Херсонській міській громаді Херсонського району Херсонської області."},
        {"title": "Садове (Генічеський район)",
         "extract": "Садо́ве — село в Україні, у Новотроїцькій селищній громаді Генічеського району Херсонської області."},
        {"title": "Садове (Сумський район)", "extract": "Са́дове — село в Україні, Сумської області."},
    ]}}).encode()


def test_settlements_are_found_in_the_nominative():
    assert places.settlements("Поблизу села Садове на Херсонщині дрон атакував мопед; у місті Сміла") == \
        ["Садове", "Сміла"]


def test_stress_comes_from_articles_about_the_same_region():
    stressed, source = places.lookup("Садове", "kherson", get=fake_wiki)
    assert stressed == "Садо́ве" and "wikipedia" in source


def test_the_entry_covers_the_case_forms():
    e = places.entry("Садо́ве")
    marked = apply_stress("біля Садового, у Садовому, село Садове", [e])
    assert marked.count("Садо́в") == 3


def test_only_articles_about_the_region_count():
    stressed, why = places.lookup("Садове", "sumy", get=fake_wiki)
    assert stressed == "Са́дове"
    assert places.lookup("Садове", "lviv", get=fake_wiki)[0] is None


def test_sadovyi_stress():
    """Мер Львова — Садови́й (власник, 21.11.2026); село Садове лишається Садо́ве."""
    from brief.speech import STRESS, load_stress
    a = "\u0301"
    out = apply_stress("Андрій Садовий заявив. Мер Львова Садовий. Слова Андрія Садового. Біля села Садове.",
                       load_stress())
    assert "Садови" + a + "й" in out and "Садо" + a + "ви" not in out
    assert "Садово" + a + "го" in out
    assert out.count(STRESS) == 4


def test_sources_without_item_id_do_not_stop_the_check(tmp_path, monkeypatch):
    """Погода й курс НБУ (сегмент morning) мають джерела без item_id — перевірка наголосів не падає (06.12.2026)."""
    monkeypatch.setattr(places, "STORE", tmp_path / "place-stress.json")
    spoken = {"segments": [
        {"id": "story-1", "from_stories": ["s1"], "sources": [{"item_id": "a", "url": "u"}],
         "sentences": [{"text": "Поблизу села Садове дрон атакував мопед."}]},
        {"id": "morning", "sources": [{"name": "НБУ", "title": "Курс", "url": "https://bank.gov.ua"}],
         "sentences": [{"text": "Офіційний курс долара — сорок одна гривня."}]},
    ]}
    approved = {"segments": [{"id": "s1", "regions": ["kherson"]}], "evidence": {"a": "село Садове"}}
    log = places.check(spoken, approved, get=fake_wiki)
    assert log["checked"][0]["stressed"] == "Садо́ве"
