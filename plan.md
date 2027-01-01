# Sandys Voice Box — the best version of the idea

*Your voices. Your computer. No tokens, ever.*

## What it is

A Windows app that lives on Trenton's PC. Record or drop in voice samples,
name the voice, type anything, hear it spoken back, export the audio.
Unlimited voices, because a "voice" is just a folder of clean samples —
not a subscription slot. After the one-time model download, it works
offline and costs nothing per use.

The magic trick that makes it feel like a product instead of a science
project: **the app does the fussy work itself.** You throw it a messy
3-minute recording with a fan running and a dog barking; it chops it into
sentences, throws out the noisy ones, keeps the cleanest 10–30 seconds,
and that's the voice. Quality lives or dies on the sample, so the app's
whole job is picking a great sample without making you think about it.

## The model choice (the engine under the hood)

We don't train a model from scratch — that's the months-of-work trap.
Free, already-built clone models do the talking; we build the app around one.

| Model | License | Clone sample | GPU need | Verdict |
|---|---|---|---|---|
| **Chatterbox** (Resemble AI) | **MIT — free for anything, even selling** | 5–10 sec | ~2–6 GB VRAM, CPU works slower | **Pick this one** |
| F5-TTS | Code MIT, but **weights CC-BY-NC — no commercial use** | 5–15 sec | ~4 GB VRAM | Good quality, license handcuffs |
| XTTS-v2 (Coqui) | **CPML — non-commercial only**, company shut down | 6 sec | ~4 GB VRAM | Dead end legally, no updates coming |

**Chatterbox wins on the one thing that matters long-term: the license.**
MIT means if Sandys Voice Box ever becomes something other people use —
or anything it makes gets sold — nobody can come knocking. F5 and XTTS
both quietly forbid commercial use. Quality is comparable across all
three; Chatterbox has beaten ElevenLabs in blind listening tests.

Install size: model ~3.2 GB, whole app with Python ~5–8 GB on disk.
GPU: any NVIDIA card with 6 GB+ VRAM runs it faster than real time.
No GPU: CPU still works, just slower (a sentence might take 30–60 sec
instead of 3). The app checks the PC on first run and says plainly
which mode you're in.

## Features, ranked by what actually matters

**Tier 1 — the app is pointless without these**
1. **Smart sample picker.** Import long/multiple recordings → auto-chop
   into sentences → score each chunk (background noise, clipping, echo,
   silence) → keep the best, show you a simple quality grade (A/B/C)
   with a "record more like this" hint if it's weak. This is the feature
   that makes clones sound like the person instead of a robot cousin.
2. **Generate fast, play instantly, export easy.** Type → Generate →
   play button → save WAV/MP3. No menus between you and the sound.
3. **Voice library.** Unlimited named voices, each a folder. Pick from a
   list with a little preview button so you hear who it is before using it.
4. **Long text without crashing.** Paste a page; app splits into
   sentences, generates chunk by chunk, stitches into one file, shows
   progress. A crash at sentence 40 of 50 shouldn't lose the first 39 —
   finished chunks are kept.
5. **Full script, multiple voices (Script tab).** Paste a whole script
   like a play — `NARRATOR: ...` / `SANDY: ...` / `DOCTOR: ...` — and
   assign a library voice to each character once (the cast list). The
   app finds every character name itself, generates line by line in the
   right voice, and stitches one scene. Details that make it usable:
   - **Per-line regenerate:** every line is its own take. One line sounds
     wrong? Hit ↻ on just that line — the rest of the scene is untouched,
     no regenerating 40 good lines to fix one bad one.
   - **Pauses you control:** a default gap between lines (slider, e.g.
     0.4s), per-line pause-after you can bump, and `[pause 2s]` written
     right in the script for a dramatic beat.
   - **Crash-safe like long text:** finished lines are kept on disk, so a
     crash at line 40 of 50 loses nothing; reopen and it resumes.
   - **Export both ways:** one stitched scene WAV/MP3, *and* a folder of
     numbered per-line files (`001_narrator.wav`, `002_sandy.wav`, ...)
     for editing elsewhere. Same takes, no re-generating.
   - Editing a line's text or swapping a character's voice marks only
     the affected lines stale — regenerate just those.

**Tier 2 — makes it feel pro**
6. **Delivery sliders:** speed, and Chatterbox's emotion/exaggeration
   control (calm narration ↔ big dramatic read) from the same sample —
   per voice, and overridable per script line for one big moment.
7. **Pronunciation dictionary.** Teach it once that a name is said
   "tren-TON," it remembers forever, per voice or global.
8. **History.** Every generation saved with its text and voice, so a good
   take is never lost and can be re-exported. Scripts save as projects:
   cast, lines, takes, and pauses, reopenable any time.

**Tier 3 — nice later, don't build first**
9. Fine-tune mode: feed 10+ minutes of clean audio for a closer likeness
   than zero-shot cloning (overnight GPU job, optional per voice).
10. Batch mode: a spreadsheet of lines → a folder of numbered audio files.
11. Voice mixing: blend two voices into a new character.

## How it feels to use (UX flow)

Four tabs, dark with gold accents, sharp corners — same family as the bot.

- **Voices tab:** grid of voice cards (name, quality grade, sample length,
  ▶ preview). Big "+ New Voice" button → record right there or drag files
  in → watch it pick the best chunks → name it → done. Two minutes, tops.
- **Speak tab (home):** voice picker up top, big text box, delivery
  sliders, one gold Generate button, player + Export under it. One voice,
  one take — the quick tool.
- **Script tab:** paste a full script, cast list on the left assigns a
  voice to each character, lines on the right each with ▶ play, ↻
  regenerate-just-this-line, and pause-after. Gold "Generate scene"
  fills every missing/stale line; export the whole scene as one file or
  as numbered per-line files. This is where a whole scene with a cast
  gets made, not line by line by hand.
- **History tab:** list of past generations, replay / re-export / delete.

First run: one setup screen that downloads the model once (with a real
progress bar and size shown up front — no surprises), checks GPU vs CPU,
and says what to expect. After that, it just opens ready.

## Build plan, hardest first

1. **Prove the engine on his PC.** Install Chatterbox, clone from a
   15-second sample, generate a sentence, measure speed on his actual
   hardware. If this step disappoints, everything else is moot — so it
   goes first, in one evening.
2. **Smart sample picker.** Sentence chopping + noise/clipping scoring +
   quality grade. The hardest original code, and the quality-maker.
3. **Core app shell.** Voices + Speak tabs, generate/play/export,
   long-text chunking with crash-safe stitching.
4. **Script tab** (cast assignment, per-line takes/regenerate, pauses,
   scene + per-line export) **+ pronunciation dictionary + history.**
5. **Packaging.** One installer, model download on first run, updates
   that don't wipe the voice library.

Honest timeline: step 1 is an evening. A usable app (steps 1–3) is a
few focused sessions. Polished (all five) is weeks of spare-time work —
still nowhere near the Food Street bot's 3,093 commits over 2½ months,
because the model already exists; we're building the box around it.

## Risks, said plainly

- **His GPU decides the experience.** Unknown card = unknown speed.
  Step 1 answers this before any real building.
- **Sample quality ceiling.** Zero-shot cloning from seconds of audio is
  very good, not ElevenLabs-professional-clone perfect. Fine-tune mode
  (Tier 3) is the upgrade path if a voice really matters.
- **Consent.** Cloning is for his voice and people who agree. The app
  should say so on the New Voice screen — one plain line, no lecture.
- **Model downloads are big.** ~3.2 GB once. Fine on home internet,
  painful on a hotspot — say the size before downloading.
- **Windows Python packaging** is the classic swamp (PyTorch is huge).
  Installer will be chunky; that's normal for local AI, not a failure.

## Mockup spec (for the first visual)

One window, 1100×750, dark `#121217` background, panels `#1a1a22`,
gold accents, sharp outer corners, rounding only on inner controls —
matching the bot.

- Top bar: "Sandys Voice Box" in gold, small status dot (GPU ready /
  CPU mode), tabs: Speak | Script | Voices | History.
- Speak tab: left column = voice cards list with ▶ previews, selected
  card gold-outlined. Right = big text box with character count,
  sliders (Speed, Emotion), gold Generate button, waveform player with
  Export WAV / MP3 buttons.
- Script tab (the mockup view): left column = cast list, each character
  with a voice dropdown (SANDY → Sandy, DOCTOR → Doctor, NARRATOR →
  Narrator) plus pause-between-lines slider. Right = the script as line
  rows: character chip, line text, take status, ▶ play, ↻ regenerate
  this line, pause-after. Bottom: scene waveform with a colored segment
  per voice, Play scene, Export scene WAV, Export per-line files.
- Voices tab: card grid + dashed "+ New Voice" card; New Voice opens a
  panel: Record / Drop files here → chunk list with quality grades →
  name field → Save Voice.
- Footer strip: model name, offline badge, generations count — proof
  it's local and free, right where he can see it.
