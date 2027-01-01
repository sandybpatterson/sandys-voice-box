"""Sandys Voice Box desktop app (Tkinter). In testing — v0.1.

Dark #121217 / panels #1a1a22 / gold, sharp corners, plain-word buttons.
Tabs: Speak | Script | Voices | History.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__, core, engine

BG, PANEL, GOLD, TEXT, MUTED = "#121217", "#1a1a22", "#e3ac1e", "#f2f2f2", "#9a9aa5"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def play_file(path):
    if not path or not os.path.isfile(path):
        return
    if sys.platform.startswith("win"):
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
    elif sys.platform == "darwin":
        subprocess.Popen(["afplay", path])
    else:
        subprocess.Popen(["xdg-open", path])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Sandys Voice Box v{__version__} — in testing")
        self.geometry("1180x860")
        self.configure(bg=BG)
        self.store = core.Store(ROOT)
        self.settings = self.store.settings()
        self.jobs = queue.Queue()
        self.last_speak = None
        self.script_lines = []
        self.cast = {}          # speaker -> voice slug
        self.line_emotion = {}  # index -> emotion name
        self.music_path = None
        self._style()
        self._build()
        self.refresh_voices()
        self.refresh_history()
        self.after(150, self._poll)

    # ---------- styling / helpers ----------
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=PANEL,
                    bordercolor="#2c2c38", font=("Segoe UI", 11))
        s.configure("TButton", background=PANEL, foreground=TEXT, relief="flat", padding=8)
        s.map("TButton", background=[("active", "#262633")])
        s.configure("Gold.TButton", background=GOLD, foreground="#121217",
                    font=("Segoe UI", 12, "bold"), relief="flat", padding=10)
        s.map("Gold.TButton", background=[("active", "#f0bc35")])
        s.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=TEXT)
        s.configure("TScale", background=BG, troughcolor=PANEL)
        s.configure("TCheckbutton", background=BG, foreground=TEXT)

    def label(self, parent, text, **kw):
        return tk.Label(parent, text=text, bg=kw.pop("bg", BG), fg=kw.pop("fg", TEXT),
                        font=kw.pop("font", ("Segoe UI", 11)), **kw)

    def status(self, text):
        self.status_var.set(text)

    def run_job(self, fn, done):
        """Run fn() in a thread; done(result_or_exception) on the UI thread."""
        def work():
            try:
                self.jobs.put((done, fn()))
            except Exception as exc:  # surfaced plainly in UI
                self.jobs.put((done, exc))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                done, result = self.jobs.get_nowait()
                done(result)
        except queue.Empty:
            pass
        self.after(150, self._poll)

    def fail(self, exc):
        if isinstance(exc, engine.EngineMissing):
            messagebox.showwarning("Engine not installed yet", str(exc))
        else:
            messagebox.showerror("Something went wrong", str(exc))
        self.status("Ready")

    # ---------- layout ----------
    def _build(self):
        top = tk.Frame(self, bg=BG); top.pack(fill="x", padx=12, pady=(10, 4))
        self.label(top, "Sandys Voice Box", fg=GOLD, font=("Segoe UI", 20, "bold")).pack(side="left")
        self.label(top, "  IN TESTING — v0.1", fg="#ffcf5c", font=("Segoe UI", 11, "bold")).pack(side="left")
        self.engine_label = self.label(top, engine.status(), fg=MUTED)
        self.engine_label.pack(side="right")

        if not self.settings.get("hint_dismissed"):
            hint = tk.Frame(self, bg="#26220f", highlightbackground=GOLD, highlightthickness=1)
            hint.pack(fill="x", padx=12, pady=4)
            self.label(hint, "New here?  1  Add a voice (Voices tab, WAV sample)   "
                             "2  Type or paste a script   3  Press Generate.   "
                             "This is a testing version — the voice engine still has to be "
                             "proven on this PC.", bg="#26220f", wraplength=1000,
                       justify="left").pack(side="left", padx=10, pady=8)
            ttk.Button(hint, text="Got it", command=lambda: self._dismiss_hint(hint)).pack(side="right", padx=10)

        tabs = tk.Frame(self, bg=BG); tabs.pack(fill="x", padx=12, pady=6)
        self.pages = {}
        for name in ("Speak", "Script", "Voices", "History"):
            ttk.Button(tabs, text=name, command=lambda n=name: self.show(n)).pack(side="left", padx=(0, 6))
        body = tk.Frame(self, bg=BG); body.pack(fill="both", expand=True, padx=12)
        for name in ("Speak", "Script", "Voices", "History"):
            page = tk.Frame(body, bg=BG)
            page.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.pages[name] = page
        self._build_speak(self.pages["Speak"])
        self._build_script(self.pages["Script"])
        self._build_voices(self.pages["Voices"])
        self._build_history(self.pages["History"])
        self.show("Speak")

        foot = tk.Frame(self, bg=PANEL); foot.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="Ready")
        self.label(foot, "", bg=PANEL).pack(side="left")  # spacer
        tk.Label(foot, textvariable=self.status_var, bg=PANEL, fg=MUTED).pack(side="left", pady=6)
        self.label(foot, "In testing — v0.1 · Chatterbox (MIT) · OFFLINE · $0 per use",
                   bg=PANEL, fg=MUTED).pack(side="right", padx=12)

    def _dismiss_hint(self, hint):
        self.settings["hint_dismissed"] = True
        self.store.save_settings(self.settings)
        hint.destroy()

    def show(self, name):
        self.pages[name].lift()

    # ---------- Speak ----------
    def _build_speak(self, page):
        left = tk.Frame(page, bg=PANEL, width=280); left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)
        self.label(left, "Voices", bg=PANEL, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=10, pady=8)
        self.speak_voices = tk.Listbox(left, bg=PANEL, fg=TEXT, selectbackground=GOLD,
                                       selectforeground="#121217", relief="flat", height=14)
        self.speak_voices.pack(fill="both", expand=True, padx=10)
        ttk.Button(left, text="Preview voice", command=self.preview_voice).pack(fill="x", padx=10, pady=6)
        ttk.Button(left, text="+ New Voice", command=lambda: self.show("Voices")).pack(fill="x", padx=10, pady=(0, 10))

        right = tk.Frame(page, bg=BG); right.pack(side="left", fill="both", expand=True)
        self.label(right, "Type what it should say:").pack(anchor="w")
        self.speak_text = tk.Text(right, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                  relief="flat", font=("Segoe UI", 13), wrap="word")
        self.speak_text.pack(fill="x", pady=6)
        row = tk.Frame(right, bg=BG); row.pack(fill="x")
        self.label(row, "Speed").pack(side="left")
        self.speed = tk.DoubleVar(value=1.0)
        ttk.Scale(row, from_=0.7, to=1.4, variable=self.speed, length=180).pack(side="left", padx=8)
        self.label(row, "Emotion").pack(side="left", padx=(16, 0))
        self.speak_emotion = ttk.Combobox(row, values=list(core.EMOTIONS), state="readonly", width=12)
        self.speak_emotion.set("Normal"); self.speak_emotion.pack(side="left", padx=8)
        ttk.Button(row, text="Fix a word…", command=self.fix_word).pack(side="left", padx=8)
        ttk.Button(right, text="GENERATE", style="Gold.TButton",
                   command=self.generate_speak).pack(fill="x", pady=12)
        row2 = tk.Frame(right, bg=BG); row2.pack(fill="x")
        ttk.Button(row2, text="Play", command=lambda: play_file(self.last_speak)).pack(side="left", padx=(0, 6))
        ttk.Button(row2, text="Export WAV", command=self.export_speak).pack(side="left")

    def selected_voice(self):
        voices = self.store.list_voices()
        sel = self.speak_voices.curselection()
        if sel and sel[0] < len(voices):
            return voices[sel[0]]
        return voices[0] if voices else None

    def preview_voice(self):
        voice = self.selected_voice()
        if voice:
            play_file(voice["reference_path"])

    def generate_speak(self):
        voice = self.selected_voice()
        text = self.speak_text.get("1.0", "end").strip()
        if not voice:
            messagebox.showinfo("No voice yet", "Add a voice first (Voices tab). A clean 10–30 second WAV works best.")
            return
        if not text:
            messagebox.showinfo("No text", "Type something for it to say.")
            return
        spoken = core.apply_pronunciation(text, self.settings.get("pronunciation", {}))
        out = os.path.join(self.store.output_dir, f"speak-{int(time.time())}.wav")
        self.status("Generating… (first run downloads/loads the model, can take a while)")
        self.run_job(
            lambda: engine.generate(spoken, voice["reference_path"], out,
                                    core.EMOTIONS[self.speak_emotion.get()], self.speed.get()),
            lambda r: self._speak_done(r, voice, text, out))

    def _speak_done(self, result, voice, text, out):
        if isinstance(result, Exception):
            return self.fail(result)
        self.last_speak = out
        self.store.add_history({"kind": "speak", "voice": voice["name"], "text": text,
                                "file": out, "when": time.strftime("%Y-%m-%d %H:%M")})
        self.refresh_history(); self.status(f"Done — {os.path.basename(out)}")
        play_file(out)

    def export_speak(self):
        if not self.last_speak or not os.path.isfile(self.last_speak):
            messagebox.showinfo("Nothing yet", "Generate something first.")
            return
        dst = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
        if dst:
            shutil.copyfile(self.last_speak, dst); self.status(f"Saved {dst}")

    # ---------- Voices ----------
    def _build_voices(self, page):
        self.label(page, "Voice library — unlimited. Clone only your own voice or people who agree.",
                   font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(4, 8))
        self.voice_list = tk.Listbox(page, bg=PANEL, fg=TEXT, selectbackground=GOLD,
                                     selectforeground="#121217", relief="flat", height=12)
        self.voice_list.pack(fill="both", expand=True)
        row = tk.Frame(page, bg=BG); row.pack(fill="x", pady=10)
        self.label(row, "New voice name:").pack(side="left")
        self.new_voice_name = tk.Entry(row, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", width=24)
        self.new_voice_name.pack(side="left", padx=8)
        ttk.Button(row, text="+ New Voice — import samples…", style="Gold.TButton",
                   command=self.new_voice).pack(side="left")
        ttk.Button(row, text="Preview selected", command=self.preview_voice).pack(side="left", padx=8)
        self.label(page, "WAV samples get the smart picker: it chops by silence, throws out noisy/clipped "
                         "chunks, keeps the cleanest ~30 seconds and grades it A/B/C. "
                         "Other formats are stored as-is for now (picker needs WAV in v0.1). "
                         "Recording inside the app is not built yet — record with any app, then import.",
                   fg=MUTED, wraplength=1100, justify="left").pack(anchor="w")

    def new_voice(self):
        name = self.new_voice_name.get().strip()
        if not name:
            messagebox.showinfo("Name it", "Type a name for the new voice first.")
            return
        files = filedialog.askopenfilenames(
            title="Pick voice samples (WAV best)",
            filetypes=[("Audio", "*.wav *.mp3 *.m4a *.flac *.ogg"), ("All files", "*.*")])
        if not files:
            return
        try:
            meta = self.store.create_voice(name, list(files))
        except Exception as exc:
            return self.fail(exc)
        self.refresh_voices()
        notes = "\n".join(meta.get("notes", []))
        messagebox.showinfo("Voice saved",
                            f"{meta['name']} — quality grade {meta['grade']}"
                            + (f" ({meta['score']}/100, {meta['sample_seconds']}s kept)" if meta.get("score") else "")
                            + ("\n" + notes if notes else "")
                            + ("\nGrade C means weak sample — a quieter, closer recording will clone better."
                               if meta["grade"] == "C" else ""))
        self.status(f"Voice saved: {meta['name']} (grade {meta['grade']})")

    def refresh_voices(self):
        voices = self.store.list_voices()
        for box in (getattr(self, "speak_voices", None), getattr(self, "voice_list", None)):
            if box is None:
                continue
            box.delete(0, "end")
            for v in voices:
                box.insert("end", f"{v['name']}  ·  grade {v.get('grade', '?')}  ·  {v.get('sample_seconds', 0)}s sample")
        if hasattr(self, "cast_frame"):
            self._build_cast()

    # ---------- Script ----------
    def _build_script(self, page):
        top = tk.Frame(page, bg=BG); top.pack(fill="x", pady=(4, 8))
        ttk.Button(top, text="PASTE SCRIPT", style="Gold.TButton", command=self.paste_script).pack(side="left", padx=(0, 8))
        ttk.Button(top, text="IMPORT SCRIPT FILE", command=self.import_script).pack(side="left", padx=(0, 8))
        ttk.Button(top, text="Fix a word…", command=self.fix_word).pack(side="left")
        self.label(top, "Format:  SANDY: line of dialogue   ·   [pause 2s] for a beat",
                   fg=MUTED).pack(side="left", padx=12)

        left = tk.Frame(page, bg=PANEL, width=320); left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)
        self.label(left, "Cast — pick a voice each", bg=PANEL, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=10, pady=8)
        self.cast_frame = tk.Frame(left, bg=PANEL); self.cast_frame.pack(fill="x", padx=10)
        self.label(left, "Pause between lines (seconds)", bg=PANEL).pack(anchor="w", padx=10, pady=(14, 2))
        self.gap = tk.DoubleVar(value=0.4)
        ttk.Scale(left, from_=0.0, to=2.0, variable=self.gap, length=260).pack(padx=10, anchor="w")
        self.label(left, "Background music / sound effects", bg=PANEL,
                   font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=10, pady=(16, 4))
        self.music_label = self.label(left, "No track chosen", bg=PANEL, fg=MUTED, wraplength=280, justify="left")
        self.music_label.pack(anchor="w", padx=10)
        ttk.Button(left, text="Choose track (WAV)…", command=self.choose_music).pack(anchor="w", padx=10, pady=6)
        self.label(left, "Track volume", bg=PANEL).pack(anchor="w", padx=10)
        self.music_vol = tk.DoubleVar(value=0.25)
        ttk.Scale(left, from_=0.0, to=1.0, variable=self.music_vol, length=260).pack(padx=10, anchor="w")
        self.duck = tk.BooleanVar(value=True)
        ttk.Checkbutton(left, text="Quieter under voices", variable=self.duck).pack(anchor="w", padx=10, pady=6)

        right = tk.Frame(page, bg=BG); right.pack(side="left", fill="both", expand=True)
        canvas = tk.Canvas(right, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(right, orient="vertical", command=canvas.yview)
        self.lines_frame = tk.Frame(canvas, bg=BG)
        self.lines_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.lines_frame, anchor="nw", width=760)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        self.label(self.lines_frame, "Paste or import a script to start.", fg=MUTED).pack(anchor="w", pady=10)

        bottom = tk.Frame(page, bg=BG); bottom.pack(side="bottom", fill="x", pady=8)
        self.timeline = self.label(bottom, "Timeline: —", fg=MUTED, wraplength=1150, justify="left")
        self.timeline.pack(anchor="w")
        row = tk.Frame(bottom, bg=BG); row.pack(fill="x", pady=6)
        ttk.Button(row, text="GENERATE SCENE", style="Gold.TButton", command=self.generate_scene).pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Play scene", command=lambda: play_file(getattr(self, "last_scene", None))).pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Export scene WAV", command=self.export_scene).pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Export per-line files", command=self.export_lines).pack(side="left")

    def paste_script(self):
        win = tk.Toplevel(self); win.title("Paste script"); win.configure(bg=BG); win.geometry("720x520")
        self.label(win, "Paste the whole script, then press Use this script.").pack(anchor="w", padx=12, pady=8)
        box = tk.Text(win, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word")
        box.pack(fill="both", expand=True, padx=12)
        box.insert("1.0", "NARRATOR: It was a quiet morning.\nSANDY: [pause 1s] Let's go.\n")
        def use():
            self.set_script(box.get("1.0", "end")); win.destroy()
        ttk.Button(win, text="Use this script", style="Gold.TButton", command=use).pack(pady=10)

    def import_script(self):
        path = filedialog.askopenfilename(filetypes=[("Text script", "*.txt *.md"), ("All files", "*.*")])
        if path:
            with open(path, encoding="utf-8", errors="replace") as f:
                self.set_script(f.read())

    def set_script(self, text):
        self.script_lines = core.parse_script(text)
        self.line_emotion = {i: "Normal" for i in range(len(self.script_lines))}
        voices = self.store.list_voices()
        for speaker in core.script_characters(self.script_lines):
            match = next((v for v in voices if v["name"].lower() == speaker.lower()), None)
            self.cast.setdefault(speaker, (match or (voices[0] if voices else {"slug": ""}))["slug"])
        self._build_cast(); self._build_lines()
        self.status(f"Script loaded: {len(self.script_lines)} lines, "
                    f"{len(core.script_characters(self.script_lines))} characters")

    def _build_cast(self):
        for child in self.cast_frame.winfo_children():
            child.destroy()
        voices = self.store.list_voices()
        names = [v["name"] for v in voices]
        for speaker in core.script_characters(self.script_lines):
            row = tk.Frame(self.cast_frame, bg=PANEL); row.pack(fill="x", pady=4)
            self.label(row, speaker, bg=PANEL, font=("Segoe UI", 12, "bold"), width=14).pack(side="left")
            combo = ttk.Combobox(row, values=names, state="readonly", width=18)
            current = next((v["name"] for v in voices if v["slug"] == self.cast.get(speaker)), "")
            combo.set(current); combo.pack(side="left")
            def changed(_e, sp=speaker, cb=combo):
                voice = next((v for v in self.store.list_voices() if v["name"] == cb.get()), None)
                if voice:
                    self.cast[sp] = voice["slug"]; self._build_lines()  # stale marks update
            combo.bind("<<ComboboxSelected>>", changed)
        if not self.script_lines:
            self.label(self.cast_frame, "Characters appear here after you paste a script.",
                       bg=PANEL, fg=MUTED, wraplength=280, justify="left").pack(anchor="w")

    # takes are crash-safe: output/script_takes/line_NNN_<key>.wav + manifest
    def _take_path(self, index):
        line = self.script_lines[index]
        key = core.take_key(line["speaker"], line["text"], self.cast.get(line["speaker"], ""),
                            self.line_emotion.get(index, "Normal"))
        folder = os.path.join(self.store.output_dir, "script_takes")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, f"line_{index + 1:03d}_{key}.wav")

    def _build_lines(self):
        for child in self.lines_frame.winfo_children():
            child.destroy()
        for i, line in enumerate(self.script_lines):
            row = tk.Frame(self.lines_frame, bg=PANEL); row.pack(fill="x", pady=3, padx=2)
            take = self._take_path(i)
            ready = os.path.isfile(take)
            self.label(row, line["speaker"], bg=PANEL, fg=GOLD, font=("Segoe UI", 11, "bold"),
                       width=13).pack(side="left", padx=8, pady=8)
            self.label(row, line["text"] + (f"  [pause {line['pause_after']:g}s after]" if line["pause_after"] else ""),
                       bg=PANEL, wraplength=330, justify="left").pack(side="left", padx=4)
            self.label(row, "Ready" if ready else "Not made yet / stale", bg=PANEL,
                       fg="#7dd87d" if ready else MUTED, width=16).pack(side="left")
            emotion = ttk.Combobox(row, values=list(core.EMOTIONS), state="readonly", width=11)
            emotion.set(self.line_emotion.get(i, "Normal")); emotion.pack(side="left", padx=4)
            emotion.bind("<<ComboboxSelected>>",
                         lambda _e, idx=i, cb=emotion: (self.line_emotion.__setitem__(idx, cb.get()),
                                                        self._build_lines()))
            ttk.Button(row, text="Play", command=lambda p=take: play_file(p)).pack(side="left", padx=2)
            ttk.Button(row, text="Redo", command=lambda idx=i: self.generate_line(idx, force=True)).pack(side="left", padx=2)
        blocks = []
        for i, line in enumerate(self.script_lines):
            blocks.append(line["speaker"] + ("" if os.path.isfile(self._take_path(i)) else " (not made)"))
            if i < len(self.script_lines) - 1:
                blocks.append(f"pause {self.gap.get() + line['pause_after']:.1f}s")
        self.timeline.config(text="Timeline: " + (" → ".join(blocks) if blocks else "—"))

    def _voice_for(self, speaker):
        return next((v for v in self.store.list_voices() if v["slug"] == self.cast.get(speaker)), None)

    def generate_line(self, index, force=False, then=None):
        line = self.script_lines[index]
        voice = self._voice_for(line["speaker"])
        if not voice:
            messagebox.showinfo("No voice for " + line["speaker"],
                                "Add a voice (Voices tab) and pick it in the cast list.")
            return
        out = self._take_path(index)
        if os.path.isfile(out) and not force:
            if then: then(None)
            return
        spoken = core.apply_pronunciation(line["text"], self.settings.get("pronunciation", {}))
        self.status(f"Generating line {index + 1} ({line['speaker']})…")
        def done(result):
            if isinstance(result, Exception):
                self.fail(result)
            else:
                self._build_lines(); self.status(f"Line {index + 1} ready")
            if then: then(result)
        self.run_job(lambda: engine.generate(spoken, voice["reference_path"], out,
                                             core.EMOTIONS[self.line_emotion.get(index, "Normal")]), done)

    def generate_scene(self):
        if not self.script_lines:
            messagebox.showinfo("No script", "Paste or import a script first.")
            return
        todo = [i for i in range(len(self.script_lines)) if not os.path.isfile(self._take_path(i))]
        def step(pos=0):
            if pos >= len(todo):
                self._stitch_and_report(); return
            self.generate_line(todo[pos], then=lambda r: step(pos + 1) if not isinstance(r, Exception) else None)
        if todo:
            step()
        else:
            self._stitch_and_report()

    def _stitch_and_report(self):
        takes = [self._take_path(i) for i in range(len(self.script_lines))]
        if not all(os.path.isfile(t) for t in takes):
            self.status("Some lines are not made yet — Generate Scene fills the missing ones.")
            return
        pauses = [self.gap.get() + l["pause_after"] for l in self.script_lines]
        out = os.path.join(self.store.output_dir, f"scene-{int(time.time())}.wav")
        try:
            info = core.stitch_scene(takes, pauses, out, self.music_path,
                                     self.music_vol.get(), self.duck.get())
        except Exception as exc:
            return self.fail(exc)
        self.last_scene = out
        self.store.add_history({"kind": "scene", "voice": ", ".join(core.script_characters(self.script_lines)),
                                "text": f"{len(takes)} lines", "file": out,
                                "when": time.strftime("%Y-%m-%d %H:%M")})
        self.refresh_history(); self._build_lines()
        self.status(f"Scene ready — {info['seconds']}s, {os.path.basename(out)}")
        play_file(out)

    def choose_music(self):
        path = filedialog.askopenfilename(filetypes=[("WAV audio", "*.wav"), ("All files", "*.*")])
        if path:
            self.music_path = path
            self.music_label.config(text=os.path.basename(path) + " (WAV only in v0.1)")

    def export_scene(self):
        scene = getattr(self, "last_scene", None)
        if not scene or not os.path.isfile(scene):
            messagebox.showinfo("No scene yet", "Press Generate Scene first.")
            return
        dst = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
        if dst:
            shutil.copyfile(scene, dst); self.status(f"Saved {dst}")

    def export_lines(self):
        folder = filedialog.askdirectory(title="Folder for per-line files")
        if not folder:
            return
        made = 0
        for i, line in enumerate(self.script_lines):
            take = self._take_path(i)
            if os.path.isfile(take):
                shutil.copyfile(take, os.path.join(
                    folder, f"{i + 1:03d}_{line['speaker'].lower()}.wav"))
                made += 1
        self.status(f"Exported {made} line files to {folder}")

    # ---------- Fix a word ----------
    def fix_word(self):
        win = tk.Toplevel(self); win.title("Fix a word"); win.configure(bg=BG); win.geometry("460x360")
        self.label(win, "Teach it once, it remembers. Example: Moody → MOO-dee",
                   wraplength=420, justify="left").pack(anchor="w", padx=12, pady=8)
        row = tk.Frame(win, bg=BG); row.pack(fill="x", padx=12)
        word = tk.Entry(row, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", width=16)
        respell = tk.Entry(row, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", width=16)
        word.pack(side="left"); self.label(row, " sounds like ").pack(side="left"); respell.pack(side="left")
        listing = tk.Listbox(win, bg=PANEL, fg=TEXT, relief="flat")
        listing.pack(fill="both", expand=True, padx=12, pady=10)
        def refresh():
            listing.delete(0, "end")
            for w, r in sorted(self.settings.get("pronunciation", {}).items()):
                listing.insert("end", f"{w} → {r}")
        def save():
            if word.get().strip() and respell.get().strip():
                self.settings.setdefault("pronunciation", {})[word.get().strip()] = respell.get().strip()
                self.store.save_settings(self.settings); refresh()
        def delete():
            sel = listing.curselection()
            if sel:
                key = listing.get(sel[0]).split(" → ")[0]
                self.settings.get("pronunciation", {}).pop(key, None)
                self.store.save_settings(self.settings); refresh()
        btns = tk.Frame(win, bg=BG); btns.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(btns, text="Save word", style="Gold.TButton", command=save).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Delete selected", command=delete).pack(side="left")
        refresh()

    # ---------- History ----------
    def _build_history(self, page):
        self.label(page, "History — every generation, kept on this PC",
                   font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(4, 8))
        self.history_list = tk.Listbox(page, bg=PANEL, fg=TEXT, selectbackground=GOLD,
                                       selectforeground="#121217", relief="flat", height=16)
        self.history_list.pack(fill="both", expand=True)
        row = tk.Frame(page, bg=BG); row.pack(fill="x", pady=10)
        ttk.Button(row, text="Play selected", command=self.play_history).pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Export selected WAV", command=self.export_history).pack(side="left")

    def refresh_history(self):
        if not hasattr(self, "history_list"):
            return
        self.history_list.delete(0, "end")
        for h in self.store.history():
            self.history_list.insert("end", f"{h.get('when', '')}  ·  {h.get('kind', '')}  ·  "
                                            f"{h.get('voice', '')}  ·  {str(h.get('text', ''))[:70]}")

    def _history_file(self):
        sel = self.history_list.curselection()
        hist = self.store.history()
        return hist[sel[0]].get("file") if sel and sel[0] < len(hist) else None

    def play_history(self):
        play_file(self._history_file())

    def export_history(self):
        src = self._history_file()
        if not src or not os.path.isfile(src):
            messagebox.showinfo("Nothing selected", "Pick a history item whose file still exists.")
            return
        dst = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
        if dst:
            shutil.copyfile(src, dst); self.status(f"Saved {dst}")


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
