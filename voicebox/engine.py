"""Chatterbox engine wrapper. In testing (v0.1) — not yet proven on
Trenton's PC. If the engine is not installed the app still opens and
Generate explains the install step instead of faking audio.

Verified against PyPI (chatterbox-tts): pip install chatterbox-tts;
from chatterbox.tts import ChatterboxTTS;
model = ChatterboxTTS.from_pretrained(device="cuda" or "cpu");
wav = model.generate(text, audio_prompt_path="ref.wav").
The exaggeration kwarg is tried and dropped if this version rejects it.
"""
import importlib.util
import os

from . import core

INSTALL_STEP = ("Voice engine is not installed yet.\n\n"
                "Run setup_windows.bat in the Sandys Voice Box folder and say "
                "yes to the engine, or run:\n"
                "    pip install -r requirements-engine.txt\n\n"
                "That downloads Chatterbox + PyTorch (big, several GB, one time). "
                "Python 3.11 is what Chatterbox is tested on upstream.")


class EngineMissing(Exception):
    pass


def installed():
    return importlib.util.find_spec("chatterbox") is not None


def device_name():
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def status():
    if not installed():
        return "Engine not installed yet (in testing)"
    return "GPU ready" if device_name() == "cuda" else "CPU mode (slower)"


_model = None


def _load():
    global _model
    if _model is None:
        if not installed():
            raise EngineMissing(INSTALL_STEP)
        from chatterbox.tts import ChatterboxTTS
        _model = ChatterboxTTS.from_pretrained(device=device_name())
    return _model


def generate(text, reference_path, out_path, exaggeration=0.5, speed=1.0):
    """Generate one WAV. Raises EngineMissing with plain install steps."""
    if not reference_path or not os.path.isfile(reference_path):
        raise ValueError("Pick a voice with a sample first (Voices tab).")
    if not reference_path.lower().endswith(".wav"):
        raise ValueError("That voice's sample is not a WAV. Convert it to WAV and re-import it (picker needs WAV in v0.1).")
    model = _load()
    try:
        wav = model.generate(text, audio_prompt_path=reference_path, exaggeration=exaggeration)
    except TypeError:
        wav = model.generate(text, audio_prompt_path=reference_path)
    rate = int(getattr(model, "sr", 24000))
    samples = _to_float_list(wav)
    if abs(speed - 1.0) >= 0.01:
        samples = core.time_stretch(samples, rate, speed)
    core.write_wav(out_path, rate, samples)
    return out_path


def _to_float_list(wav):
    # torch tensor shape (1, N) or (N,); avoid importing torch here.
    try:
        data = wav.detach().cpu().float().numpy()
        flat = data.reshape(-1)
        return [float(x) for x in flat]
    except Exception:
        return [float(x) for x in wav]
