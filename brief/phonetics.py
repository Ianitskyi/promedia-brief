"""«Тема дня» with the Ukrainian hard «т» (owner, 02.01.2027: «тема — це російською, а не українською»).

Said alone, the two words are spelled the same in Russian, and ElevenLabs read them with a soft «т'». A soft
consonant leaves a clear trace: the vowel after it starts like «і» (second formant ≈2800 Hz in the first
hundredth of a second, against ≈1900 Hz after the hard «т» of the same voice). render.py measures each take of
the line and asks for another one, spelled differently, until the «т» is hard.
"""
import pathlib
import statistics
import subprocess
import tempfile

LINE = "Тема дня"
SPELLINGS = ["Те\u0301ма дня", "Тэма дня", "Те\u0301ма дня", "Тэ\u0301ма дня", "Тэма дня", "Тема дня"]
SOFT_F2 = 2300  # Hz; measured for the service voice (Yaroslava) in the edition of 02.01.2027


def is_line(chunk):
    """Only the block name itself, with or without a tone tag: inside a sentence the language is clear."""
    return chunk.rsplit("]", 1)[-1].strip(" .") == LINE


def onset_f2(path):
    """Second formant (Hz) 20–60 ms after the voice starts, or None if it can't be measured."""
    try:
        import parselmouth
    except ImportError:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        wav = pathlib.Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", str(wav)], check=True)
        sound = parselmouth.Sound(str(wav))
    pitch = sound.to_pitch()
    start = next((t for t in pitch.xs() if pitch.get_value_at_time(t) == pitch.get_value_at_time(t)), None)
    if start is None:
        return None
    formants = sound.to_formant_burg(time_step=0.005, max_number_of_formants=5, maximum_formant=5500)
    values = [formants.get_value_at_time(2, start + ms / 1000) for ms in range(20, 61, 5)]
    values = [v for v in values if v == v]
    return statistics.median(values) if values else None


def synthesize(provider, chunk, path, measure=onset_f2):
    """Voice the line until its «т» is hard; the hardest take is kept. Returns a log for the render manifest."""
    takes, best = [], None
    for spelling in SPELLINGS:
        provider.synthesize(chunk.replace(LINE, spelling), path)
        f2 = measure(path)
        takes.append({"spelling": spelling, "f2": round(f2) if f2 else None})
        if f2 is None or f2 < SOFT_F2:
            return {"takes": takes, "hard": None if f2 is None else True}
        if best is None or f2 < best[0]:
            best = (f2, path.read_bytes())
    path.write_bytes(best[1])
    return {"takes": takes, "hard": False}
