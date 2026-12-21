from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_elevenlabs_impact_badge_on_pages():
    # Owner, 21.12.2026: ElevenLabs Impact Program asks for its logo and a link on the site.
    for name in ("index.html", "demo.html"):
        html = (ROOT / name).read_text(encoding="utf-8")
        assert html.count('class="impact-partner"') == 1
        assert "https://elevenlabs.io/impact-program" in html
        assert "elevenlabs-logo-black.svg" in html
