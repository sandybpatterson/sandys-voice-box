"""Core logic for Sandys Voice Box. Stdlib only, no UI, fully testable.

In testing (v0.1).
"""
import array
import hashlib
import json
import math
import os
import re
import shutil
import struct
import wave

EMOTIONS = {"Calm": 0.3, "Normal": 0.5, "Cheerful": 0.65, "Proud": 0.7, "Amazed": 0.9, "Dramatic": 1.0}
PAUSE_RE = re.compile(r"\[\s*pause\s+([0-9]*\.?[0-9]+)\s*s?\s*\]", re.I)
SPEAKER_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 _\-]{0,30}?)\s*:\s*(.*)$")


# ---------------- script parsing ----------------

def parse_script(text):
    """Parse 'NAME: line' script text.

    Returns list of dicts: speaker, text, pause_after (extra seconds from
    [pause Ns] tokens). Lines without a speaker continue the previous line;
    leading unnamed text becomes NARRATOR. Standalone [pause 2s] adds to the
    previous line's pause_after.
    """
    lines = []
    for raw in (text or "").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        m = SPEAKER_RE.match(raw)
        # A speaker name is short and has no sentence punctuation before ':'
        if m and len(m.group(1).split()) <= 3 and not any(c in m.group(1) for c in ".!?"):
            speaker, body = m.group(1).strip().upper(), m.group(2).strip()
            pause = sum(float(x) for x in PAUSE_RE.findall(body))
            body = PAUSE_RE.sub("", body).strip()
            if body or pause:
                lines.append({"speaker": speaker, "text": body, "pause_after": pause})
        else:
            pause = sum(float(x) for x in PAUSE_RE.findall(raw))
            body = PAUSE_RE.sub("", raw).strip()
            if not body:
                if lines and pause:
                    lines[-1]["pause_after"] += pause
                continue
            if lines:
                lines[-1]["text"] = (lines[-1]["text"] + " " + body).strip()
                lines[-1]["pause_after"] += pause
            else:
                lines.append({"speaker": "NARRATOR", "text": body, "pause_after": pause})
    return [l for l in lines if l["text"]]


def script_characters(lines):
    seen = []
    for l in lines:
        if l["speaker"] not in seen:
            seen.append(l["speaker"])
    return seen


# ---------------- pronunciation ----------------

def apply_pronunciation(text, dictionary):
    """Replace whole words (case-insensitive) with their respelling."""
    if not dictionary:
        return text
    out = text
    for word in sorted(dictionary, key=len, reverse=True):
        respell = dictionary[word]
        if not word or not respell:
            continue
        out = re.sub(r"(?i)(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])",
                     lambda _m, r=respell: r, out)
    return out


# ---------------- WAV io (stdlib) ----------------

def read_wav(path):
    """Return (sample_rate, [float samples -1..1, mono]). PCM WAV only."""
    with wave.open(path, "rb") as w:
        nch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width == 1:
        vals = [(b - 128) / 128.0 for b in raw]
    elif width == 2:
        a = array.array("h"); a.frombytes(raw[: len(raw) // 2 * 2])
        vals = [v / 32768.0 for v in a]
    elif width == 3:
        vals = []
        for i in range(0, len(raw) - 2, 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v >= 1 << 23:
                v -= 1 << 24
            vals.append(v / 8388608.0)
    elif width == 4:
        a = array.array("i"); a.frombytes(raw[: len(raw) // 4 * 4])
        vals = [v / 2147483648.0 for v in a]
    else:
        raise ValueError(f"Unsupported WAV sample width: {width}")
    if nch > 1:
        vals = [sum(vals[i:i + nch]) / nch for i in range(0, len(vals) - nch + 1, nch)]
    return rate, vals


def write_wav(path, rate, samples):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    frames = array.array("h", (max(-32767, min(32767, int(s * 32767))) for s in samples))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(rate))
        w.writeframes(frames.tobytes())
    return path


def wav_seconds(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def resample(samples, src_rate, dst_rate):
    if src_rate == dst_rate or not samples:
        return list(samples)
    n = int(len(samples) * dst_rate / src_rate)
    out = []
    for i in range(n):
        pos = i * src_rate / dst_rate
        lo = int(pos); hi = min(lo + 1, len(samples) - 1); frac = pos - lo
        out.append(samples[lo] * (1 - frac) + samples[hi] * frac)
    return out


def time_stretch(samples, rate, speed):
    """Crude grain overlap-add stretch. speed>1 = faster/shorter."""
    if abs(speed - 1.0) < 0.01 or len(samples) < rate // 5:
        return list(samples)
    grain = max(256, int(rate * 0.05))
    hop_out = grain // 2
    hop_in = max(1, int(hop_out * speed))
    out = [0.0] * (int(len(samples) / speed) + grain)
    win = [0.5 - 0.5 * math.cos(2 * math.pi * i / (grain - 1)) for i in range(grain)]
    pos_in = pos_out = 0
    while pos_in + grain <= len(samples) and pos_out + grain <= len(out):
        for i in range(grain):
            out[pos_out + i] += samples[pos_in + i] * win[i]
        pos_in += hop_in; pos_out += hop_out
    peak = max((abs(s) for s in out), default=0)
    if peak > 0.99:
        out = [s * 0.99 / peak for s in out]
    return out[:pos_out + grain] if pos_out else out


# ---------------- smart sample picker v1 ----------------

def _frame_rms(samples, rate, frame_s=0.02):
    size = max(1, int(rate * frame_s))
    return [math.sqrt(sum(s * s for s in samples[i:i + size]) / max(1, len(samples[i:i + size])))
            for i in range(0, len(samples), size)], size


def score_chunk(samples, rate, noise_rms):
    """Score 0-100: loudness over noise, clipping, silence, duration."""
    if not samples:
        return 0.0
    dur = len(samples) / rate
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    clip = sum(1 for s in samples if abs(s) >= 0.999) / len(samples)
    frames, _ = _frame_rms(samples, rate)
    quiet = sum(1 for f in frames if f < max(0.01, noise_rms * 2)) / max(1, len(frames))
    snr = 20 * math.log10(rms / noise_rms) if noise_rms > 1e-6 and rms > 0 else 40.0
    score = 50.0
    score += max(-30.0, min(30.0, (snr - 15.0) * 1.5))     # clean over noisy
    score -= min(40.0, clip * 400.0)                        # clipping hurts fast
    # Mains hum / fan rumble: energy that survives a 10ms moving average
    # (notches ~100Hz voice fundamental, passes 50/60Hz hum).
    win = max(2, int(rate * 0.01))
    csum = [0.0]
    for s in samples:
        csum.append(csum[-1] + s)
    lp = [(csum[i + win] - csum[i]) / win for i in range(0, len(samples) - win, win)]
    if lp and rms > 0:
        hum_ratio = math.sqrt(sum(x * x for x in lp) / len(lp)) / rms
        score -= max(0.0, hum_ratio - 0.40) * 60.0
    score -= quiet * 25.0                                   # mostly silence = weak
    if dur < 1.0:
        score -= 20.0
    elif 3.0 <= dur <= 12.0:
        score += 10.0
    return max(0.0, min(100.0, score))


def grade_for(score):
    return "A" if score >= 75 else ("B" if score >= 50 else "C")


def pick_samples(samples, rate, keep_seconds=30.0):
    """Chop by silence, score chunks, keep cleanest up to keep_seconds.

    Returns dict: kept [(start_s, end_s, score)], grade, score (weighted),
    seconds_kept, chunks_total.
    """
    frames, size = _frame_rms(samples, rate)
    if not frames:
        return {"kept": [], "grade": "C", "score": 0.0, "seconds_kept": 0.0, "chunks_total": 0}
    sorted_rms = sorted(frames)
    noise = sorted_rms[max(0, int(len(sorted_rms) * 0.10) - 1)] or 1e-4
    peak = sorted_rms[-1]
    thresh = max(0.01, noise * 3.0, peak * 0.06)
    # speech segments: runs above threshold, gaps < 0.35s merged
    gap_frames = int(0.35 / 0.02)
    segments, start, gap = [], None, 0
    for i, f in enumerate(frames):
        if f >= thresh:
            if start is None:
                start = i
            gap = 0
        elif start is not None:
            gap += 1
            if gap > gap_frames:
                segments.append((start, i - gap)); start, gap = None, 0
    if start is not None:
        segments.append((start, len(frames)))
    chunks = []
    for a, b in segments:
        # split very long segments into <=12s pieces
        step = int(12.0 / 0.02)
        for s in range(a, b, step):
            e = min(b, s + step)
            if (e - s) * 0.02 < 0.8:
                continue
            seg = samples[s * size:e * size]
            chunks.append((s * 0.02, e * 0.02, score_chunk(seg, rate, noise)))
    if not chunks:  # all quiet/noisy: keep the loudest stretch rather than nothing
        chunks = [(0.0, len(samples) / rate, score_chunk(samples, rate, noise))]
    ranked = sorted(chunks, key=lambda c: c[2], reverse=True)
    kept, total = [], 0.0
    for c in ranked:
        if kept and total + (c[1] - c[0]) > keep_seconds:
            continue
        kept.append(c); total += c[1] - c[0]
        if total >= keep_seconds:
            break
    kept.sort()
    wscore = sum(c[2] * (c[1] - c[0]) for c in kept) / max(0.01, total)
    return {"kept": kept, "grade": grade_for(wscore), "score": round(wscore, 1),
            "seconds_kept": round(total, 2), "chunks_total": len(chunks)}


def build_reference(wav_paths, out_path, keep_seconds=30.0):
    """Pick cleanest chunks across WAV files, write one reference.wav."""
    all_kept, rate_out, report = [], None, []
    for path in wav_paths:
        rate, samples = read_wav(path)
        rate_out = rate_out or rate
        if rate != rate_out:
            samples = resample(samples, rate, rate_out)
        result = pick_samples(samples, rate_out, keep_seconds)
        report.append({"file": os.path.basename(path), **result})
        for a, b, sc in result["kept"]:
            all_kept.append((sc, samples[int(a * rate_out):int(b * rate_out)]))
    all_kept.sort(key=lambda x: x[0], reverse=True)
    chosen, total = [], 0.0
    for sc, seg in all_kept:
        if chosen and total + len(seg) / rate_out > keep_seconds:
            continue
        chosen.append((sc, seg)); total += len(seg) / rate_out
    silence = [0.0] * int(rate_out * 0.25)
    merged = []
    for _sc, seg in chosen:
        if merged:
            merged += silence
        merged += seg
    write_wav(out_path, rate_out, merged)
    wscore = sum(sc * len(seg) for sc, seg in chosen) / max(1, sum(len(s) for _c, s in chosen))
    return {"grade": grade_for(wscore), "score": round(wscore, 1),
            "seconds_kept": round(total, 2), "files": report}


# ---------------- scene stitching ----------------

def stitch_scene(take_paths, pauses, out_path, music_path=None, music_volume=0.25, duck=True):
    """Join takes with pause seconds after each. Optional music under all.

    pauses[i] = silence after take i (not added after the last take unless
    it is the only way a trailing [pause] shows; we skip trailing silence).
    """
    rate_out, voice, voice_spans = None, [], []
    for i, path in enumerate(take_paths):
        rate, samples = read_wav(path)
        rate_out = rate_out or rate
        if rate != rate_out:
            samples = resample(samples, rate, rate_out)
        start = len(voice)
        voice += samples
        voice_spans.append((start, len(voice)))
        if i < len(take_paths) - 1:
            voice += [0.0] * int(rate_out * max(0.0, pauses[i] if i < len(pauses) else 0.4))
    mixed = list(voice)
    if music_path:
        mrate, music = read_wav(music_path)
        if mrate != rate_out:
            music = resample(music, mrate, rate_out)
        if music:
            for i in range(len(mixed)):
                vol = music_volume
                if duck and any(a <= i < b for a, b in voice_spans):
                    vol *= 0.35
                mixed[i] += music[i % len(music)] * vol
    peak = max((abs(s) for s in mixed), default=0)
    if peak > 0.99:
        mixed = [s * 0.99 / peak for s in mixed]
    write_wav(out_path, rate_out or 24000, mixed)
    return {"seconds": round(len(mixed) / (rate_out or 24000), 2), "rate": rate_out or 24000}


# ---------------- storage: voices, history, settings ----------------

def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "voice"


class Store:
    def __init__(self, root):
        self.root = root
        self.voices_dir = os.path.join(root, "voices")
        self.output_dir = os.path.join(root, "output")
        os.makedirs(self.voices_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def _json(self, name, default):
        path = os.path.join(self.root, name)
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    def _save_json(self, name, data):
        path = os.path.join(self.root, name)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)

    def settings(self):
        return self._json("settings.json", {"hint_dismissed": False, "pronunciation": {}})

    def save_settings(self, data):
        self._save_json("settings.json", data)

    def history(self):
        return self._json("history.json", [])

    def add_history(self, entry):
        hist = self.history(); hist.insert(0, entry); self._save_json("history.json", hist[:500])

    def list_voices(self):
        voices = []
        for slug in sorted(os.listdir(self.voices_dir)):
            meta_path = os.path.join(self.voices_dir, slug, "voice.json")
            if os.path.isfile(meta_path):
                try:
                    with open(meta_path, encoding="utf-8") as f:
                        meta = json.load(f)
                    meta["dir"] = os.path.join(self.voices_dir, slug)
                    meta["reference_path"] = os.path.join(meta["dir"], meta.get("reference", "reference.wav"))
                    voices.append(meta)
                except Exception:
                    pass
        return voices

    def create_voice(self, name, sample_paths):
        """Import samples. WAVs go through the picker; other files stored
        as-is with a plain note (picker needs WAV in v0.1)."""
        slug, base, n = slugify(name), slugify(name), 2
        while os.path.exists(os.path.join(self.voices_dir, slug)):
            slug = f"{base}-{n}"; n += 1
        vdir = os.path.join(self.voices_dir, slug)
        sdir = os.path.join(vdir, "samples")
        os.makedirs(sdir)
        wavs, notes = [], []
        for src in sample_paths:
            dst = os.path.join(sdir, os.path.basename(src))
            shutil.copyfile(src, dst)
            if src.lower().endswith(".wav"):
                wavs.append(dst)
            else:
                notes.append(f"{os.path.basename(src)}: stored as-is — sample picker needs WAV for now, convert it to WAV to use it.")
        meta = {"name": name, "slug": slug, "reference": "reference.wav",
                "grade": "?", "score": None, "sample_seconds": 0, "notes": notes}
        if wavs:
            result = build_reference(wavs, os.path.join(vdir, "reference.wav"))
            meta.update(grade=result["grade"], score=result["score"],
                        sample_seconds=result["seconds_kept"], picker=result)
        elif sample_paths:
            # No WAV: point reference at first file; engine will likely refuse.
            meta["reference"] = os.path.join("samples", os.path.basename(sample_paths[0]))
        with open(os.path.join(vdir, "voice.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        meta["dir"] = vdir
        meta["reference_path"] = os.path.join(vdir, meta["reference"])
        return meta


def take_key(speaker, text, voice_slug, emotion):
    return hashlib.sha1(f"{speaker}|{text}|{voice_slug}|{emotion}".encode()).hexdigest()[:12]
