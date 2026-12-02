"""CS2 Highlight Maker - desktop app (tkinter). Pick a demo, a player, start/end delay, then record with CS Demo Manager."""
import glob, os, queue, shutil, subprocess, sys, threading, webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):  # installed (PyInstaller) build: keep user files in Documents, not Program Files
    ROOT = os.path.join(os.path.expanduser("~"), "Documents", "CS2 Highlight Maker")
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
else:
    ROOT = os.path.abspath(os.path.join(HERE, ".."))
LOG = os.path.join(ROOT, "app.log")
if getattr(sys, "frozen", False):  # a windowed exe has no console: send stray output to the log instead of nowhere
    try:
        if sys.stderr is None: sys.stderr = open(LOG, "a", encoding="utf-8")
        if sys.stdout is None: sys.stdout = open(LOG, "a", encoding="utf-8")
    except Exception: pass


def log_exc(where):
    try:
        import time, traceback
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{time.ctime()}] {where}\n{traceback.format_exc()}\n")
    except Exception: pass


sys.path.insert(0, HERE)
import core  # noqa: E402
import deps  # noqa: E402
import installers  # noqa: E402

TOOLS = os.path.join(ROOT, "tools")

ASPECTS = {
    "16:9": ["1280x720", "1366x768", "1600x900", "1920x1080", "2560x1440", "3840x2160"],
    "16:10": ["1280x800", "1440x900", "1680x1050", "1920x1200", "2560x1600"],
    "4:3": ["800x600", "1024x768", "1280x960", "1440x1080", "1600x1200"],
    "21:9": ["2560x1080", "3440x1440"],
    "9:16 vertical (experimental)": ["1080x1920", "720x1280"],
}
DEFAULT_RES = {"16:9": "1920x1080", "16:10": "1920x1200", "4:3": "1280x960", "21:9": "2560x1080",
               "9:16 vertical (experimental)": "1080x1920"}
RATIOS = {"16:9": 16 / 9, "16:10": 16 / 10, "4:3": 4 / 3, "21:9": 21 / 9}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CS2 Highlight Maker  v1.0.1-alpha")
        self.geometry("900x760")
        self.q = queue.Queue()
        self.players, self.map_name, self.rounds_cache, self.clips = [], "", {}, []
        self.proc = None; self._load_token = None
        self._build()
        self.cs2_dir = deps.find_cs2_dir()
        self.replays_dir = deps.find_replays_dir()
        first = deps.newest_demo(self.replays_dir) or next(iter(glob.glob(os.path.join(ROOT, "dem file", "*.dem"))), None)
        if first:
            self.demo_var.set(os.path.normpath(first))
        if self.cs2_dir:
            self.say(f"Counter-Strike 2 found: {self.cs2_dir}")
        else:
            self.say("Counter-Strike 2 folder not found automatically. Use Browse... to pick your .dem file.")
        if self.replays_dir:
            n = len(glob.glob(os.path.join(self.replays_dir, "*.dem")))
            self.say(f"Demo folder found: {self.replays_dir}  ({n} demos). Newest one is selected.", "hint")
        elif self.cs2_dir:
            self.say("No demo folder yet. In CS2 use Watch > Your Matches > Download, then reopen this app.")
        self.out_var.set(os.path.join(ROOT, "output", "video"))
        self.after(100, self._poll)
        self.after(700, lambda: self.check_requirements(auto=True))

    # ---------- UI ----------
    def _build(self):
        pad = dict(padx=6, pady=4)
        f = ttk.Frame(self, padding=10); f.pack(fill="both", expand=True)
        f.columnconfigure(1, weight=1)

        self.demo_var = tk.StringVar(); self.out_var = tk.StringVar()
        ttk.Label(f, text="Demo file (.dem)").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.demo_var).grid(row=0, column=1, sticky="ew", **pad)
        ttk.Button(f, text="Browse...", command=self.pick_demo).grid(row=0, column=2, **pad)
        ttk.Button(f, text="Load demo", command=self.load_demo).grid(row=0, column=3, **pad)

        ttk.Label(f, text="Player (camera + kills)").grid(row=1, column=0, sticky="w", **pad)
        self.player_var = tk.StringVar()
        self.player_cb = ttk.Combobox(f, textvariable=self.player_var, state="readonly", values=[])
        self.player_cb.grid(row=1, column=1, columnspan=3, sticky="ew", **pad)
        self.player_cb.bind("<<ComboboxSelected>>", lambda e: self.on_player())

        opts = ttk.LabelFrame(f, text="Clip timing", padding=8); opts.grid(row=2, column=0, columnspan=4, sticky="ew", **pad)
        self.pre_var = tk.DoubleVar(value=4.0); self.post_var = tk.DoubleVar(value=4.0)
        ttk.Label(opts, text="Seconds BEFORE first kill").grid(row=0, column=0, sticky="w", **pad)
        ttk.Spinbox(opts, from_=0, to=30, increment=0.5, width=6, textvariable=self.pre_var).grid(row=0, column=1, **pad)
        ttk.Label(opts, text="Seconds AFTER last kill").grid(row=0, column=2, sticky="w", **pad)
        ttk.Spinbox(opts, from_=0, to=30, increment=0.5, width=6, textvariable=self.post_var).grid(row=0, column=3, **pad)
        self.cont_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="One continuous clip per round (nothing cut between kills)",
                        variable=self.cont_var).grid(row=1, column=0, columnspan=4, sticky="w", **pad)

        vid = ttk.LabelFrame(f, text="Video", padding=8); vid.grid(row=3, column=0, columnspan=4, sticky="ew", **pad)
        self.aspect_var = tk.StringVar(value="16:9"); self.res_var = tk.StringVar(value="1920x1080")
        self.cw_var = tk.StringVar(value="1920"); self.ch_var = tk.StringVar(value="1080")
        self.fps_var = tk.StringVar(value="60"); self.crf_var = tk.IntVar(value=18); self.rec_var = tk.StringVar(value="HLAE")
        ttk.Label(vid, text="Aspect ratio").grid(row=0, column=0, sticky="w", **pad)
        self.aspect_cb = ttk.Combobox(vid, textvariable=self.aspect_var, values=list(ASPECTS), width=26, state="readonly")
        self.aspect_cb.grid(row=0, column=1, columnspan=2, sticky="w", **pad)
        self.aspect_cb.bind("<<ComboboxSelected>>", lambda e: self.on_aspect())
        ttk.Label(vid, text="Resolution").grid(row=0, column=3, sticky="w", **pad)
        self.res_cb = ttk.Combobox(vid, textvariable=self.res_var, values=ASPECTS["16:9"] + ["Custom"], width=12, state="readonly")
        self.res_cb.grid(row=0, column=4, sticky="w", **pad)
        self.res_cb.bind("<<ComboboxSelected>>", lambda e: self.on_res())
        self.custom_fr = ttk.Frame(vid)
        ttk.Label(self.custom_fr, text="Width").pack(side="left", padx=4)
        ttk.Entry(self.custom_fr, textvariable=self.cw_var, width=6).pack(side="left")
        ttk.Label(self.custom_fr, text="x  Height").pack(side="left", padx=4)
        ttk.Entry(self.custom_fr, textvariable=self.ch_var, width=6).pack(side="left")
        self.custom_fr.grid(row=0, column=5, **pad); self.custom_fr.grid_remove()
        self.cs2_res = core.detect_cs2_resolution()
        if self.cs2_res:
            ttk.Button(vid, text=f"Use my CS2 setting ({self.cs2_res[0]}x{self.cs2_res[1]})",
                       command=self.use_cs2_res).grid(row=1, column=0, columnspan=3, sticky="w", **pad)
        else:
            ttk.Label(vid, text="(Could not read your CS2 video setting - pick manually)").grid(row=1, column=0, columnspan=4, sticky="w", **pad)
        ttk.Label(vid, text="FPS").grid(row=2, column=0, sticky="w", **pad)
        ttk.Combobox(vid, textvariable=self.fps_var, values=["30", "60", "120"], width=5, state="readonly").grid(row=2, column=1, sticky="w", **pad)
        ttk.Label(vid, text="Quality (CRF, lower = better)").grid(row=2, column=2, sticky="w", **pad)
        ttk.Spinbox(vid, from_=0, to=51, width=5, textvariable=self.crf_var).grid(row=2, column=3, sticky="w", **pad)
        ttk.Label(vid, text="Recorder").grid(row=2, column=4, sticky="e", **pad)
        ttk.Combobox(vid, textvariable=self.rec_var, values=["HLAE", "CS"], width=8, state="readonly").grid(row=2, column=5, sticky="w", **pad)
        self.hud_var = tk.BooleanVar(value=True); self.audio_var = tk.BooleanVar(value=True); self.close_var = tk.BooleanVar(value=True)
        self.allkills_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(vid, text="Hide HUD (killfeed only)", variable=self.hud_var).grid(row=3, column=0, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(vid, text="Record game audio", variable=self.audio_var).grid(row=3, column=2, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(vid, text="Close CS2 when done", variable=self.close_var).grid(row=3, column=4, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(vid, text="Show everyone's kills in the killfeed", variable=self.allkills_var).grid(row=4, column=0, columnspan=4, sticky="w", **pad)

        ttk.Label(f, text="Output folder").grid(row=4, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.out_var).grid(row=4, column=1, sticky="ew", **pad)
        ttk.Button(f, text="Browse...", command=self.pick_out).grid(row=4, column=2, **pad)
        ttk.Button(f, text="Open folder", command=self.open_out).grid(row=4, column=3, **pad)

        bt = ttk.Frame(f); bt.grid(row=5, column=0, columnspan=4, sticky="w", **pad)
        ttk.Button(bt, text="1. Preview clips", command=self.preview).pack(side="left", padx=4)
        ttk.Button(bt, text="2. Save config only", command=lambda: self.generate(run=False)).pack(side="left", padx=4)
        rec = tk.Button(bt, text="\u25B6  RECORD VIDEOS", command=lambda: self.generate(run=True),
                        bg="#16a34a", fg="white", activebackground="#15803d", activeforeground="white",
                        font=("Segoe UI", 12, "bold"), relief="flat", bd=0, padx=22, pady=8, cursor="hand2")
        rec.pack(side="left", padx=(14, 6))
        rec.bind("<Enter>", lambda e: rec.config(bg="#15803d"))
        rec.bind("<Leave>", lambda e: rec.config(bg="#16a34a"))
        ttk.Button(bt, text="Stop", command=self.stop).pack(side="left", padx=4)
        ttk.Button(bt, text="Check requirements", command=self.check_requirements).pack(side="right", padx=4)
        self.total_var = tk.StringVar(value="")
        ttk.Label(bt, textvariable=self.total_var).pack(side="left", padx=12)

        sc = ttk.Frame(f); sc.grid(row=6, column=0, columnspan=4, sticky="ew", **pad)
        ttk.Button(sc, text="Record single clip", command=self.record_selected).pack(side="left", padx=4)
        ttk.Label(sc, text="Click a row in the table below, then press this button.", foreground="#555").pack(side="left", padx=8)

        cols = ("id", "label", "time", "start", "end", "secs")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=8)
        for c, w in zip(cols, (40, 230, 80, 100, 100, 70)):
            self.tree.heading(c, text=c.capitalize()); self.tree.column(c, width=w, anchor="w")
        self.tree.grid(row=7, column=0, columnspan=4, sticky="nsew", **pad)
        f.rowconfigure(7, weight=1); f.rowconfigure(8, weight=2)
        self.log = tk.Text(f, height=10, wrap="word")
        self.log.grid(row=8, column=0, columnspan=4, sticky="nsew", **pad)
        self.log.tag_configure("hint", foreground="#15803d", font=("Segoe UI", 10, "bold"))
        self.say("Pick a demo, click 'Load demo', choose your player, then Preview clips.")

    # ---------- aspect ratio / resolution ----------
    def on_aspect(self):
        asp = self.aspect_var.get()
        self.res_cb["values"] = ASPECTS[asp] + ["Custom"]
        self.res_var.set(DEFAULT_RES[asp]); self.on_res()

    def on_res(self):
        if self.res_var.get() == "Custom": self.custom_fr.grid()
        else: self.custom_fr.grid_remove()

    def use_cs2_res(self):
        w, h = self.cs2_res
        asp = min(RATIOS, key=lambda k: abs(RATIOS[k] - w / h))
        self.aspect_var.set(asp); self.res_cb["values"] = ASPECTS[asp] + ["Custom"]
        if f"{w}x{h}" in ASPECTS[asp]: self.res_var.set(f"{w}x{h}")
        else: self.res_var.set("Custom"); self.cw_var.set(str(w)); self.ch_var.set(str(h))
        self.on_res(); self.say(f"Using your CS2 resolution {w}x{h} ({asp}).")

    def get_resolution(self):
        if self.res_var.get() == "Custom":
            w, h = int(self.cw_var.get()), int(self.ch_var.get())
        else:
            w, h = map(int, self.res_var.get().split("x"))
        if w < 800 or h < 600 or w % 2 or h % 2:
            raise ValueError("Width must be at least 800, height at least 600, and both even numbers.")
        return w, h

    # ---------- requirements ----------
    def check_requirements(self, auto=False):
        res = deps.check_all(self.out_var.get() or ROOT, TOOLS)
        missing = [r for r in res if r["required"] and r["status"] != "ok"]
        if auto and not missing:
            self.say("All required software found.", "hint"); return
        win = tk.Toplevel(self); win.title("Requirements"); win.geometry("720x470"); win.transient(self)
        self.req_win = win
        head = "Everything required is installed." if not missing else "Some required software is missing:"
        ttk.Label(win, text=head, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(12, 6))
        marks = {"ok": ("\u2714", "#15803d"), "warn": ("!", "#b45309"), "missing": ("\u2718", "#b91c1c")}
        for r in res:
            row = ttk.Frame(win); row.pack(fill="x", padx=14, pady=5)
            sym, col = marks[r["status"]]
            tk.Label(row, text=sym, fg=col, font=("Segoe UI", 14, "bold"), width=2).pack(side="left")
            txt = ttk.Frame(row); txt.pack(side="left", fill="x", expand=True)
            ttk.Label(txt, text=r["name"] + ("" if r["required"] else "  (optional)"), font=("Segoe UI", 10, "bold")).pack(anchor="w")
            ttk.Label(txt, text=r["detail"], foreground="#555", wraplength=430).pack(anchor="w")
            if r["status"] != "ok":
                bx = ttk.Frame(row); bx.pack(side="right")
                if r.get("action"):
                    ttk.Button(bx, text="Download && install", command=lambda a=r["action"]: self.auto_install(a)).pack(fill="x", pady=1)
                if r.get("url"):
                    ttk.Button(bx, text="Open website", command=lambda u=r["url"]: webbrowser.open(u)).pack(fill="x", pady=1)
        self.dl_text = tk.StringVar(value="")
        ttk.Label(win, textvariable=self.dl_text, foreground="#15803d").pack(anchor="w", padx=14, pady=(8, 0))
        self.dl_bar = ttk.Progressbar(win, mode="determinate", maximum=100); self.dl_bar.pack(fill="x", padx=14, pady=4)
        bar = ttk.Frame(win); bar.pack(side="bottom", fill="x", padx=14, pady=12)
        ttk.Button(bar, text="Close", command=win.destroy).pack(side="right")
        ttk.Button(bar, text="Check again", command=lambda: (win.destroy(), self.check_requirements())).pack(side="right", padx=6)

    def auto_install(self, action):
        self.dl_text.set("Starting download..."); self.dl_bar["value"] = 0
        threading.Thread(target=self._t_install, args=(action,), daemon=True).start()

    def _t_install(self, action):
        try:
            prog = lambda d, t: self.q.put(("dl", (d, t)))  # noqa: E731
            if action == "csdm": installers.install_csdm(prog)
            else: installers.install_ffmpeg(TOOLS, prog)
            self.q.put(("dl_done", action))
        except BaseException as e:
            log_exc("install " + action)
            self.q.put(("dl_error", (action, str(e) or type(e).__name__)))

    def _require_csdm(self):
        if shutil.which("csdm"): return True
        messagebox.showerror("CS Demo Manager needed", "CS Demo Manager is required to record videos.\n\n"
                             "Install it (the next window has a one-click option), then close and reopen this app.")
        self.check_requirements()
        return False

    # ---------- helpers ----------
    def say(self, text, tag=None):
        self.log.insert("end", text.rstrip("\n") + "\n", tag or ()); self.log.see("end")

    def pick_demo(self):
        p = filedialog.askopenfilename(filetypes=[("CS2 demo", "*.dem")], initialdir=(os.path.dirname(self.demo_var.get()) if os.path.isdir(os.path.dirname(self.demo_var.get() or "")) else (self.replays_dir or (os.path.join(ROOT, "dem file") if os.path.isdir(os.path.join(ROOT, "dem file")) else os.path.expanduser("~")))))
        if p: self.demo_var.set(os.path.normpath(p))

    def pick_out(self):
        p = filedialog.askdirectory(initialdir=self.out_var.get() or ROOT)
        if p: self.out_var.set(os.path.normpath(p))

    def open_out(self):
        os.makedirs(self.out_var.get(), exist_ok=True)
        if hasattr(os, "startfile"): os.startfile(self.out_var.get())

    def clips_clear(self):
        self.clips = []; self.tree.delete(*self.tree.get_children()); self.total_var.set("")

    def on_player(self):
        self.clips_clear()
        pl = self.selected_player()
        if pl: self.say(f"Camera will follow: {pl['name']}  |  Steam ID {pl['steamid']}  |  spectator slot {pl.get('slot', '?')}", "hint")

    def selected_player(self):
        i = self.player_cb.current()
        return self.players[i] if i >= 0 else None

    # ---------- actions ----------
    def load_demo(self):
        demo = self.demo_var.get()
        if not os.path.isfile(demo):
            messagebox.showerror("Demo", "Pick a valid .dem file first."); return
        self.say(f"Reading demo ({os.path.getsize(demo) / 1e6:.0f} MB, usually under a minute)...")
        self.clips_clear(); self.rounds_cache = {}
        self._load_token = tok = object()
        self.after(60000, lambda: self.say("Still reading... If this never finishes, the details are in " + LOG)
                   if self._load_token is tok else None)
        threading.Thread(target=self._t_load, args=(demo,), daemon=True).start()

    def _t_load(self, demo):
        try: self.q.put(("players", core.list_players(demo)))
        except BaseException as e:
            log_exc("load demo " + demo)
            self.q.put(("error", f"Could not read this demo ({type(e).__name__}: {e}).\nDetails: {LOG}"))

    def preview(self):
        pl = self.selected_player()
        if not pl: messagebox.showinfo("Player", "Load a demo and choose a player first."); return
        self.say(f"Finding kills for {pl['name']}...")
        threading.Thread(target=self._t_extract, args=(self.demo_var.get(), pl["steamid"]), daemon=True).start()

    def _t_extract(self, demo, sid):
        try:
            if sid not in self.rounds_cache: self.rounds_cache[sid] = core.extract_player(demo, sid)
            self.q.put(("rounds", sid))
        except BaseException as e:
            log_exc("extract kills " + demo)
            self.q.put(("error", f"Could not read kills ({type(e).__name__}: {e}).\nDetails: {LOG}"))

    def _plan(self, sid):
        return core.plan_clips(self.rounds_cache[sid], self.pre_var.get(), self.post_var.get(), continuous=self.cont_var.get())

    def _show_clips(self, sid):
        self.clips = self._plan(sid); self.tree.delete(*self.tree.get_children())
        for c in self.clips:
            self.tree.insert("", "end", values=(c["id"], c["label"], core.fmt_time(c["start_tick"]), c["start_tick"], c["end_tick"], c["duration_s"]))
        nk = sum(len(c["kills"]) for c in self.clips); tot = sum(c["duration_s"] for c in self.clips)
        self.total_var.set(f"{nk} kills -> {len(self.clips)} clips, {tot:.0f}s ({tot/60:.1f} min)")

    def _config_for(self, clips, name):
        pl = self.selected_player()
        try: w, h = self.get_resolution()
        except ValueError as e:
            messagebox.showerror("Resolution", str(e)); return None
        cfg = core.build_config(os.path.abspath(self.demo_var.get()), pl["steamid"], pl["name"], self.players, clips,
                                os.path.abspath(self.out_var.get()), w, h, int(self.fps_var.get()), int(self.crf_var.get()),
                                self.rec_var.get(), only_death_notices=self.hud_var.get(), close_game=self.close_var.get(),
                                record_audio=self.audio_var.get(), show_all_kills=self.allkills_var.get(),
                                ffmpeg_path=(os.path.join(TOOLS, "ffmpeg", "ffmpeg.exe") if os.path.isfile(os.path.join(TOOLS, "ffmpeg", "ffmpeg.exe")) else None))
        path = core.save_config(cfg, os.path.join(ROOT, "output", name))
        os.makedirs(self.out_var.get(), exist_ok=True)
        self.say(f"Saved config: {path}")
        return path

    def _start(self, path):
        self.say("Close CS Demo Manager and CS2 first. Starting recording - do not touch the game window...")
        cfg = None
        pl = self.selected_player()
        if pl and pl.get("slot"):  # explicit camera command for the chosen player, independent of CS Demo Manager's database
            cfg = core.camera_cmd(pl["slot"])
            self.say(f"Recording camera: {pl['name']} (Steam ID {pl['steamid']}, slot {pl['slot']})")
            self.say("If the video shows the wrong player, open this demo in CS Demo Manager and click Analyze, then record again.")
        threading.Thread(target=self._t_run, args=(path, cfg), daemon=True).start()

    def generate(self, run):
        pl = self.selected_player()
        if not pl: messagebox.showinfo("Player", "Load a demo and choose a player first."); return
        sid = pl["steamid"]
        if sid not in self.rounds_cache:
            messagebox.showinfo("Preview", "Click 'Preview clips' first."); return
        if run and not self._require_csdm(): return
        self._show_clips(sid)
        if not self.clips: messagebox.showinfo("Clips", "This player has no kills in the demo."); return
        path = self._config_for(self.clips, "video_config.json")
        if path and run: self._start(path)

    def record_selected(self):
        if not self.selected_player(): messagebox.showinfo("Player", "Load a demo and choose a player first."); return
        if not self._require_csdm(): return
        ids = {int(self.tree.item(i, "values")[0]) for i in self.tree.selection()}
        chosen = [c for c in self.clips if c["id"] in ids]
        if not chosen:
            messagebox.showinfo("Select", "Click Preview clips, then click a row in the table."); return
        chosen = [dict(c, id=n) for n, c in enumerate(chosen, 1)]
        path = self._config_for(chosen, "video_config_selected.json")
        if path: self._start(path)

    def _t_run(self, path, cfg=None):
        try:
            flags = 0x08000000 if os.name == "nt" else 0
            cmd = f'csdm video --config-file "{path}"' + (f' --cfg "{cfg}"' if cfg else "")
            self.proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=flags)
            for line in self.proc.stdout: self.q.put(("log", line))
            code = self.proc.wait(); self.q.put(("log", f"csdm finished with exit code {code}"))
        except BaseException as e:
            log_exc("run csdm")
            self.q.put(("error", f"Could not run csdm: {e}"))

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate(); self.say("Stopped.")

    def _poll(self):
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind in ("players", "error"): self._load_token = None
                if kind == "players":
                    self.players, self.map_name = data["players"], data["map"]
                    self.player_cb["values"] = [f"{p['name']}  ({p['team']} start)  -  Steam ID {p['steamid']}" for p in self.players]
                    self.say(f"Loaded {self.map_name}: {len(self.players)} players. Choose yours in the list.", "hint")
                elif kind == "rounds": self._show_clips(data); self.say("Preview ready.")
                elif kind == "dl":
                    d, t = data
                    try:
                        self.dl_bar["value"] = (100 * d / t) if t else 0
                        self.dl_text.set(f"Downloading... {d / 1e6:.0f}" + (f" / {t / 1e6:.0f} MB" if t else " MB"))
                    except Exception: pass
                elif kind == "dl_done":
                    if data == "csdm":
                        messagebox.showinfo("CS Demo Manager", "The CS Demo Manager installer has opened.\nFinish it, then close and reopen CS2 Highlight Maker.")
                    else:
                        self.say("FFmpeg downloaded and ready.", "hint")
                        try: self.req_win.destroy()
                        except Exception: pass
                        self.check_requirements()
                elif kind == "dl_error":
                    act, msg = data
                    self.say(f"ERROR: automatic download failed: {msg}")
                    messagebox.showerror("Download failed", f"{msg}\n\nOpening the website so you can download it manually.")
                    webbrowser.open(installers.CSDM_PAGE if act == "csdm" else installers.FFMPEG_PAGE)
                elif kind == "log": self.say(data)
                elif kind == "error": self.say("ERROR: " + data); messagebox.showerror("Error", data)
        except queue.Empty: pass
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()
