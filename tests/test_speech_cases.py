"""Numbers agree with the preposition and the word after them (owner, 2026-11-17)."""
import pytest

from brief.speech import spell_numbers


@pytest.mark.parametrize("text, spoken", [
    ("наразі відомо про 31 загиблого", "наразі відомо про тридцять одного загиблого"),
    ("про 2 загиблих", "про двох загиблих"),
    ("з 21 пораненим", "з двадцятьма одним пораненим"),
    ("з 5 областей", "з п'яти областей"),
    ("у 3 областях", "у трьох областях"),
    ("до 12 людей", "до дванадцяти людей"),
    ("серед 4 загиблих", "серед чотирьох загиблих"),
    ("із 172 поранених", "із ста сімдесяти двох поранених"),
    ("про 21 жінку", "про двадцять одну жінку"),
    ("від 14 до 20 листопада", "від чотирнадцятого до двадцятого листопада"),
    ("з 2 до 4 градусів", "з двох до чотирьох градусів"),
    ("загинули 72 людини", "загинули сімдесят дві людини"),
    ("31 людину поранено", "тридцять одну людину поранено"),
    ("у 2026 році", "у дві тисячі двадцять шостому році"),
    # owner, 03.12.2026: «за сорок маршрутами»
    ("автобуси за 40 маршрутами", "автобуси за сорока маршрутами"),
    ("під 3 мостами", "під трьома мостами"),
    ("за 2 тижні", "за два тижні"),
    ("за 5 днів", "за п'ять днів"),
])
def test_number_case(text, spoken):
    assert spell_numbers(text) == spoken


def test_brovarskyi_stress():
    # owner, 04.12.2026: Броварськи́й — stress on the ending in every form
    from brief import speech
    st = speech.load_stress()
    assert "Броварсько\u0301му" in speech.apply_stress("у Броварському районі", st)
    assert "Броварськи\u0301й" in speech.apply_stress("Броварський район", st)
    assert "Броварсько\u0301го" in speech.apply_stress("з Броварського району", st)


def test_number_word_in_source_confirms_digit():
    # owner, 04.12.2026: «четверо загиблих» in the source, «4 людини загинули» in the retelling
    from brief.factcheck import _found
    src = "У Києві загинули щонайменше четверо людей, серед поранених двоє дітей."
    assert _found({"type": "number", "value": "4"}, src)
    assert _found({"type": "number", "value": "2"}, src)
    assert not _found({"type": "number", "value": "5"}, src)


@pytest.mark.parametrize("text, spoken", [
    # owner, 26.12.2026: «Х-101» sounded as «хі»; it must be «ікс»
    ("збила ракету Х-101, яка летіла", "збила ракету ікс сто один, яка летіла"),
    ("збила ракету X-101.", "збила ракету ікс сто один."),  # Latin X
    ("ракети Kh-22", "ракети ікс двадцять два"),
    ("ракетами Х-59/69", "ракетами ікс п'ятдесят дев'ять, ікс шістдесят дев'ять"),
    ("Х-101/Х-555", "ікс сто один, ікс п'ятсот п'ятдесят п'ять"),
    ("до Х-101.", "до ікс сто один."),  # a name, not «до ста одного»
    ("5 ракет Х-101", "п'ять ракет ікс сто один"),
    ("на вулиці Хорива, 12", "на вулиці Хорива, дванадцять"),
])
def test_missile_x_is_read_iks(text, spoken):
    from brief.speech import speech_text
    assert speech_text(text, spell_digits=True) == spoken


def test_ova_is_one_word():
    # owner, 26.12.2026: newsreaders say «ова», not «о-ве-а»; КМВА and МВА stay letter by letter
    from brief import speech
    assert speech.speech_text("повідомила Херсонська ОВА.") == "повідомила Херсонська ова."
    assert "ова\u0301." in speech.speech_text("повідомила Херсонська ОВА.", stress=speech.load_stress())
    assert "ода\u0301." in speech.speech_text("повідомила Львівська ОДА.", stress=speech.load_stress())
    assert speech.speech_text("повідомили КМВА та МВА") == "повідомили ка-ем-ве-а та ем-ве-а"
