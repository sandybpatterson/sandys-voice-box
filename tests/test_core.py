import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from voicebox import core  # noqa: E402


def tone(rate, seconds, freq=220, amp=0.5):
    return [amp * math.sin(2 * math.pi * freq * i / rate) for i in range(int(rate * seconds))]


class ScriptTests(unittest.TestCase):
    def test_parse_cast_and_pauses(self):
        lines = core.parse_script(
            "NARRATOR: It was quiet.\nSANDY: [pause 1s] Let's go.\n"
            "still Sandy talking\nDOCTOR: Wait. [pause 2s]\n[pause 0.5s]\n")
        self.assertEqual(core.script_characters(lines), ["NARRATOR", "SANDY", "DOCTOR"])
        self.assertEqual(lines[1]["text"], "Let's go. still Sandy talking")
        self.assertEqual(lines[1]["pause_after"], 1.0)
        self.assertEqual(lines[2]["pause_after"], 2.5)

    def test_unnamed_becomes_narrator(self):
        lines = core.parse_script("Once upon a time.\nSANDY: Hi.")
        self.assertEqual(lines[0]["speaker"], "NARRATOR")


class PronunciationTests(unittest.TestCase):
    def test_whole_word_only(self):
        d = {"Moody": "MOO-dee", "Ark": "ARK"}
        self.assertEqual(core.apply_pronunciation("moody went to the Ark, moodily", d),
                         "MOO-dee went to the ARK, moodily")


class PickerTests(unittest.TestCase):
    def test_clean_beats_noisy_and_clipped(self):
        rate = 16000
        clean = tone(rate, 4, amp=0.5)
        silence = [0.0] * rate
        noisy = [0.3 * math.sin(2 * math.pi * 50 * i / rate) + 0.05 * ((i % 7) / 7 - 0.5)
                 for i in range(rate * 4)]
        clipped = [1.0 if math.sin(2 * math.pi * 220 * i / rate) >= 0 else -1.0
                   for i in range(rate * 4)]
        samples = noisy + silence + clean + silence + clipped
        result = core.pick_samples(samples, rate, keep_seconds=5)
        self.assertGreaterEqual(result["chunks_total"], 3)
        best = max(result["kept"], key=lambda c: c[2])
        # clean chunk sits at 5s..9s
        self.assertGreaterEqual(best[0], 4.5)
        self.assertLessEqual(best[1], 9.5)
        self.assertIn(result["grade"], "ABC")

    def test_build_reference_writes_wav(self):
        rate = 16000
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.wav")
            core.write_wav(src, rate, tone(rate, 3) + [0.0] * rate + tone(rate, 3, 330))
            out = os.path.join(tmp, "ref.wav")
            info = core.build_reference([src], out)
            self.assertTrue(os.path.isfile(out))
            self.assertGreater(info["seconds_kept"], 3)


class StitchTests(unittest.TestCase):
    def test_pause_timing_and_music_ducking(self):
        rate = 16000
        with tempfile.TemporaryDirectory() as tmp:
            a, b, music, out = (os.path.join(tmp, n) for n in ("a.wav", "b.wav", "m.wav", "o.wav"))
            core.write_wav(a, rate, tone(rate, 1.0))
            core.write_wav(b, rate, tone(rate, 1.0, 330))
            core.write_wav(music, rate, tone(rate, 1.0, 110, amp=0.2))
            info = core.stitch_scene([a, b], [0.5, 9.9], out, music, 0.5, duck=True)
            self.assertAlmostEqual(info["seconds"], 2.5, delta=0.05)
            _r, samples = core.read_wav(out)
            pause = samples[int(rate * 1.1):int(rate * 1.4)]
            self.assertTrue(any(abs(s) > 0.01 for s in pause))  # music fills pause

    def test_time_stretch_shortens(self):
        rate = 16000
        out = core.time_stretch(tone(rate, 2.0), rate, 1.4)
        self.assertLess(len(out), rate * 1.8)
        self.assertGreater(len(out), rate * 1.0)


class StoreTests(unittest.TestCase):
    def test_create_voice_wav_and_non_wav_note(self):
        rate = 16000
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "me.wav")
            core.write_wav(src, rate, tone(rate, 4))
            mp3 = os.path.join(tmp, "me.mp3")
            with open(mp3, "wb") as f:
                f.write(b"not really mp3")
            store = core.Store(tmp)
            meta = store.create_voice("Sandy Test", [src, mp3])
            self.assertTrue(os.path.isfile(meta["reference_path"]))
            self.assertTrue(any("picker needs WAV" in n for n in meta["notes"]))
            self.assertEqual([v["name"] for v in store.list_voices()], ["Sandy Test"])


if __name__ == "__main__":
    unittest.main()
