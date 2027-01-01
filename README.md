# Sandys Voice Box

*Your voices. Your computer. No tokens, ever.*

A local Windows app for voice cloning. Record or drop in voice samples,
name the voice, type anything, hear it spoken back, export the audio.
Unlimited voices — a voice is just a folder of clean samples, not a
subscription slot. After the one-time model download it works offline
and costs nothing per use.

## The idea

Throw it a messy 3-minute recording. The app chops it into sentences,
throws out the noisy ones, keeps the cleanest 10–30 seconds, and that's
the voice. The smart sample picker is the whole quality game.

## Engine

[Chatterbox](https://github.com/resemble-ai/chatterbox) (Resemble AI),
MIT licensed — free for anything, even selling what it makes.
Model ~3.2 GB, whole install ~5–8 GB. NVIDIA GPU 6 GB+ VRAM runs
faster than real time; CPU works, slower.

## Features (ranked)

1. Smart sample picker with quality grade
2. Type → generate → play → export WAV/MP3
3. Unlimited voice library with previews
4. Long text, chunked and crash-safe
5. **Script mode:** big Paste Script / Import Script File buttons,
   assign a voice to each character with large cast controls, generate
   the whole scene — plain Play / Redo buttons per line, emotion picker
   per line, controllable pauses, labeled scene timeline (who talks
   when), background music/SFX track with volume + ducking under
   voices, export one scene file or numbered per-line files
6. Speed / emotion sliders, "Fix a word…" pronunciation button right
   where you need it, history, dismissible first-run 3-step hint

Full thinking: [plan.md](plan.md)

## Status

Planning / mockup stage. Build order, hardest first: prove the engine
on the target PC, sample picker, app shell, script mode, packaging.

Clone only your own voice or voices of people who agree.
