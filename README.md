# Sandys Voice Box

> **⚠️ IN TESTING — v0.1.** This is a first version. The app opens and
> the tools around the voice engine work, but the Chatterbox engine has
> **not yet been proven on Trenton's PC** — install, GPU speed, and
> clone quality still have to be checked there. Expect rough edges.

*Your voices. Your computer. No tokens, ever.*

A local Windows app for voice cloning. Import voice samples, name the
voice, type anything, hear it spoken back, export the audio. Unlimited
voices — a voice is just a folder of clean samples, not a subscription
slot. After the one-time model download it works offline and costs
nothing per use.

![Mockup](mockup.png)

Full thinking: [plan.md](plan.md)

## Download and run (Windows)

1. Green **Code** button on GitHub → **Download ZIP** → unzip it
   (or `git clone https://github.com/sandybpatterson/sandys-voice-box`).
2. Install **Python 3.11** from python.org if you don't have it
   (tick "Add python.exe to PATH"). Python 3.11 is what the Chatterbox
   engine is tested on upstream.
3. Double-click **`setup_windows.bat`**. Say yes to the voice engine —
   that part is a big one-time download (Chatterbox + PyTorch, several
   GB). Say no and the app still opens, but Generate will explain that
   the engine is missing instead of faking audio.
4. Double-click **`run_windows.bat`** to start the app.

## What v0.1 does

- **Voices tab** — unlimited named voices. Import samples; WAV files go
  through the smart sample picker (chops by silence, scores chunks for
  noise/hum/clipping/silence, keeps the cleanest ~30 seconds, grades
  A/B/C). Non-WAV files are stored as-is with a plain note — the picker
  needs WAV for now. Recording inside the app is not built yet; record
  with any app, then import.
- **Speak tab** — pick a voice, type, speed + emotion controls,
  Generate, Play, Export WAV.
- **Script tab** — big **Paste Script** / **Import Script File**
  buttons. Format: `SANDY: line of dialogue`, `[pause 2s]` for a beat.
  Assign a voice to each character in the cast list, plain **Play** /
  **Redo** per line, emotion picker per line, pause-gap slider,
  labeled timeline, background music/SFX track (WAV) with volume and
  "quieter under voices" ducking, export one scene WAV or numbered
  per-line files. Takes are kept on disk, so a crash loses nothing;
  editing a line or swapping a cast voice marks only affected lines
  stale.
- **Fix a word…** pronunciation dictionary on Speak and Script —
  teach it once ("Moody" → "MOO-dee"), it remembers.
- **History tab** — every generation kept on this PC, replay/export.
- First-run hint banner (dismissible) and an "in testing" warning in
  the window, because it is.

## Engine

[Chatterbox](https://github.com/resemble-ai/chatterbox) (Resemble AI),
MIT licensed — free for anything, even selling what it makes.
Installed with `pip install chatterbox-tts` (see
`requirements-engine.txt`); the app core itself is Python stdlib only.
Model download is several GB once. An NVIDIA GPU should run it much
faster than CPU; exact speed on any given PC is unproven until tested
there — that's the next step.

## Not proven / not built yet (honest list)

- Chatterbox install + first clone + speed on Trenton's PC.
- MP3 export (WAV only in v0.1), in-app recording, non-WAV samples,
  non-WAV music tracks.
- Speed control is a simple time-stretch, marked experimental by
  results, not by label — judge it by ear.
- Packaging: no installer yet, it's the ZIP + two .bat files above.

## Tests

```
python -m unittest discover -s tests -v
```

Script parser, pronunciation, sample-picker scoring on synthetic WAVs,
scene stitch/pause timing, voice import.

Clone only your own voice or voices of people who agree.
