"""Podcast feed, AI note in the audio, clock times (owner, 2027-01-01)."""
import json
import xml.etree.ElementTree as ET

import pytest

from brief import podcast
from brief.speech import speech_text
from brief.util import config


@pytest.mark.parametrize("text,said", [
    ("Перемир'я почалося о 23:01 30 грудня.", "о двадцять третій нуль одна, 30 грудня"),
    ("Удар стався близько 13:40.", "близько тринадцятої сорок."),
    ("Станом на 12:00 воду відновили.", "на дванадцяту воду"),
    ("Потяг прибув о 11:05.", "об одинадцятій нуль п'ять."),
    ("Триває до 03:00.", "до третьої."),
])
def test_clock_times(text, said):
    assert said in speech_text(text)


def _edition(root, date, outro):
    (root / "demo").mkdir(exist_ok=True)
    (root / "demo" / f"{date}-daily.mp3").write_bytes(b"x" * 100)
    (root / "demo" / f"{date}-daily.json").write_text(json.dumps({
        "audio": f"demo/{date}-daily.mp3", "script_sha256": date.replace("-", "") * 4, "duration_sec": 300.4, "segments": [
            {"kind": "story", "title": "А & Б", "text": ["т"], "sources": [{"name": "НВ", "url": "https://x.ua/?a=1&b=2"}]},
            {"kind": "outro", "text": [outro]}]}))


def test_feed(tmp_path, monkeypatch):
    daily = config("editorial.json")["daily"]
    assert podcast.AI_WORDS in daily["outro"] and "ElevenLabs Impact" in daily["outro"]
    _edition(tmp_path, "2027-01-01", "Це був BRIEF.")
    assert podcast.add("2027-01-01", tmp_path) is None  # no AI note in the audio: not for the platforms
    for day in range(2, 34):
        date = f"2027-{1 + (day > 31):02d}-{day if day < 32 else day - 31:02d}"
        _edition(tmp_path, date, daily["outro"])
        path = podcast.add(date, tmp_path)
    podcast.add(date, tmp_path)  # the same day again replaces its episode
    channel = ET.parse(path).getroot().find("channel")
    items = channel.findall("item")
    assert len(items) == 30 == len(list((tmp_path / "podcast").glob("*.mp3")))
    assert items[0].find("guid").text == f"brief-{date}" and items[0].find("enclosure").get("length") == "100"
    assert podcast.AI_WORDS in items[0].find("description").text and podcast.AI_WORDS in channel.find("description").text
