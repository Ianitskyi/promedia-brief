"""Owner's remarks on the edition of 02.01.2027."""
from brief import aired, phonetics
from brief.speech import load_stress, speech_text


def test_sumy_stress():
    assert "Су\u0301мах" in speech_text("удар по багатоповерхівці в Сумах", stress=load_stress())


class Voice:
    def __init__(self):
        self.said = []

    def synthesize(self, text, path):
        self.said.append(text)
        path.write_bytes(text.encode())


def test_theme_line_is_voiced_until_hard(tmp_path):
    out, v, f2 = tmp_path / "a.mp3", Voice(), iter([2830, 2700, 1900])
    log = phonetics.synthesize(v, "[neutral] Тема дня.", out, measure=lambda p: next(f2))
    assert log["hard"] and len(v.said) == 3 and out.read_bytes() == v.said[-1].encode()
    assert all(t.startswith("[neutral] ") and t.endswith("ма дня.") for t in v.said)
    f2 = iter([2800, 2500, 2700, 2800, 2800, 2800])
    log = phonetics.synthesize(v, "Тема дня.", out, measure=lambda p: next(f2))
    assert log["hard"] is False and out.read_bytes() == "Тэма дня.".encode()  # the hardest take
    assert phonetics.is_line("[x] Тема дня.") and not phonetics.is_line("Тема дня — перемир'я.")


def test_previous_editions_are_named_to_the_editor(tmp_path, monkeypatch):
    monkeypatch.setattr(aired, "STORE", tmp_path / "aired.json")
    seg = [{"kind": "story", "title": "Харків", "sentences": [{"text": "У Харкові загинув хлопець."}]}]
    for d in ("2026-12-20", "2027-01-01", "2027-01-02"):
        aired.record(d, seg)
    assert list(aired.before("2027-01-02")) == ["2027-01-01"]  # neither the same day nor an old one
    assert "загинув хлопець" in aired.note("2027-01-02") and aired.note("2026-12-01") == ""


def test_elevenlabs_name():
    assert "Еле\u0301вен Лабс" in speech_text("учасниця програми ElevenLabs Impact")
