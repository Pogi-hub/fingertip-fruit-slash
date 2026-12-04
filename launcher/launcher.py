"""Fruit Slash launcher: a friendly window for starting the game.

Runs on any Python 3.9+ that has Tkinter, using only the standard library.
The game itself runs in the project's venv, which this window creates and
fills on first run, so nobody has to type commands.
"""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
VENV = os.environ.get("FRUITSLASH_VENV", os.path.join(PROJECT, "venv"))
VENV_PY = os.path.join(VENV, "bin", "python")
REQUIREMENTS = os.path.join(PROJECT, "requirements.txt")
READY_MARKER = os.path.join(VENV, ".fruitslash-ready")
HIGHSCORE_FILE = os.path.join(PROJECT, "highscore.txt")
GAME = os.path.join(PROJECT, "src", "main.py")

CAMERA_ERROR = 3  # matches src/main.py
SMOKE = "--smoke" in sys.argv  # testing: open, report the state reached, close
CAMERA_SETTINGS = "x-apple.systempreferences:com.apple.preference.security?Privacy_Camera"
PYTHON_DOWNLOAD = "https://www.python.org/downloads/release/python-31210/"
# The game's hand tracker needs mediapipe 0.10.21 (see requirements.txt): Python 3.9 to 3.12
GAME_PY_VERSIONS = [(3, 12), (3, 11), (3, 10), (3, 9)]
HEALTH_CHECK = "import cv2, numpy, pygame, mediapipe; mediapipe.solutions.hands"

# Colors and type (same walnut + saffron look as the game's web version)
BOARD = "#2a1a12"
PANEL = "#3b2519"
PANEL_HI = "#4a2f20"
SAFFRON = "#ffb000"
SAFFRON_HI = "#ffc640"
INK = "#2a1a12"
PAPER = "#fff4e0"
MUTED = "#c9a98c"
DANGER = "#ff6b5c"
GOOD = "#7ad97a"
FONT = "Avenir Next"


# --------------------------------------------------------------------- helpers

def load_highscores():
    try:
        with open(HIGHSCORE_FILE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if isinstance(data, int):
        return {"classic": data}
    return {k: int(v) for k, v in data.items()}


def requirements_hash():
    try:
        with open(REQUIREMENTS, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def python_version(py):
    """(major, minor) of a Python executable, or None if it can't run."""
    try:
        out = subprocess.run([py, "-c", "import sys, venv, ensurepip; print(sys.version_info[0], sys.version_info[1])"],
                             capture_output=True, text=True, timeout=20)
        if out.returncode == 0:
            major, minor = out.stdout.split()
            return int(major), int(minor)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def find_game_python():
    """A Python 3.9 to 3.12 that can make a venv, or None."""
    names = ["python%d.%d" % v for v in GAME_PY_VERSIONS]
    dirs = []
    for v in GAME_PY_VERSIONS:
        dirs.append("/Library/Frameworks/Python.framework/Versions/%d.%d/bin" % v)
    dirs += ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.pyenv/shims")]
    dirs += os.environ.get("PATH", "").split(os.pathsep)
    seen = set()
    candidates = []
    for name in names:
        for d in dirs:
            path = os.path.join(d, name)
            if path not in seen and os.access(path, os.X_OK):
                seen.add(path)
                candidates.append(path)
    # Last resort: Apple's Python 3.9, only when developer tools are installed
    if subprocess.run(["xcode-select", "-p"], capture_output=True).returncode == 0:
        candidates.append("/usr/bin/python3")
    for py in candidates:
        if python_version(py) in GAME_PY_VERSIONS:
            return py
    return None


def game_is_ready(deep=False):
    if not os.access(VENV_PY, os.X_OK):
        return False
    if not deep:
        try:
            with open(READY_MARKER) as f:
                return f.read().strip() == requirements_hash()
        except OSError:
            return False
    try:
        out = subprocess.run([VENV_PY, "-c", HEALTH_CHECK], capture_output=True, timeout=120, cwd=PROJECT)
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def mark_ready():
    with open(READY_MARKER, "w") as f:
        f.write(requirements_hash())


# --------------------------------------------------------------------- widgets

class BigButton(tk.Frame):
    """A large, colored, keyboard-friendly button (native macOS buttons ignore colors)."""

    def __init__(self, parent, title, subtitle="", command=None, primary=True, width=None):
        self.bg = SAFFRON if primary else PANEL_HI
        self.bg_hover = SAFFRON_HI if primary else "#5c3b29"
        self.fg = INK if primary else PAPER
        self.fg_sub = "#5a3200" if primary else MUTED
        super().__init__(parent, bg=self.bg, cursor="hand2", takefocus=1,
                         highlightthickness=3, highlightbackground=BOARD, highlightcolor=PAPER)
        self.command = command
        self.enabled = True
        pad_y = 14 if subtitle else 10
        self.title = tk.Label(self, text=title, bg=self.bg, fg=self.fg, font=(FONT, 22 if subtitle else 16, "bold"))
        self.title.pack(padx=22, pady=(pad_y, 0 if subtitle else pad_y))
        self.sub = None
        if subtitle:
            self.sub = tk.Label(self, text=subtitle, bg=self.bg, fg=self.fg_sub, font=(FONT, 14))
            self.sub.pack(padx=22, pady=(0, pad_y))
        if width:
            self.configure(width=width)
        for w in self._parts():
            w.bind("<Enter>", lambda e: self._paint(hover=True))
            w.bind("<Leave>", lambda e: self._paint(hover=False))
            w.bind("<ButtonRelease-1>", self._click)
        self.bind("<Return>", self._click)
        self.bind("<space>", self._click)

    def _parts(self):
        return [w for w in (self, self.title, self.sub) if w is not None]

    def _paint(self, hover=False):
        if not self.enabled:
            bg, fg, sub = PANEL, "#7d6656", "#7d6656"
        else:
            bg = self.bg_hover if hover else self.bg
            fg, sub = self.fg, self.fg_sub
        for w in self._parts():
            w.configure(bg=bg)
        self.title.configure(fg=fg)
        if self.sub:
            self.sub.configure(fg=sub)

    def _click(self, _event=None):
        if self.enabled and self.command:
            self.command()

    def set_subtitle(self, text):
        if self.sub:
            self.sub.configure(text=text)

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._paint()


class Toggle(tk.Frame):
    """A big checkbox with a label: [x] Play in full screen."""

    def __init__(self, parent, text, value=False):
        super().__init__(parent, bg=BOARD, cursor="hand2")
        self.value = value
        self.box = tk.Canvas(self, width=26, height=26, bg=BOARD, highlightthickness=0)
        self.box.pack(side="left")
        self.label = tk.Label(self, text=text, bg=BOARD, fg=PAPER, font=(FONT, 15))
        self.label.pack(side="left", padx=(8, 0))
        for w in (self, self.box, self.label):
            w.bind("<ButtonRelease-1>", self.flip)
        self._draw()

    def flip(self, _event=None):
        self.value = not self.value
        self._draw()

    def _draw(self):
        c = self.box
        c.delete("all")
        if self.value:
            c.create_rectangle(2, 2, 24, 24, fill=SAFFRON, outline=SAFFRON, width=2)
            c.create_line(7, 13, 11, 18, 19, 8, fill=INK, width=3, capstyle="round", joinstyle="round")
        else:
            c.create_rectangle(2, 2, 24, 24, outline=MUTED, width=2)


class ProgressBar(tk.Canvas):
    def __init__(self, parent, width=460, height=14):
        super().__init__(parent, width=width, height=height, bg=PANEL, highlightthickness=0)
        self.w, self.h = width, height
        self.fraction = 0.0
        self.draw()

    def set(self, fraction):
        self.fraction = max(self.fraction, min(1.0, fraction))
        self.draw()

    def reset(self):
        self.fraction = 0.0
        self.draw()

    def draw(self):
        self.delete("all")
        self.create_rectangle(0, 0, self.w, self.h, fill=PANEL_HI, outline="")
        fill = int(self.w * self.fraction)
        if fill > 0:
            self.create_rectangle(0, 0, fill, self.h, fill=SAFFRON, outline="")


def draw_logo(canvas, x, y, r):
    """Watermelon slice with a blade swipe, drawn with Tk shapes."""
    canvas.create_arc(x - r, y - r, x + r, y + r, start=180, extent=180, fill="#2f8f3a", outline="")
    r2 = r * 0.88
    canvas.create_arc(x - r2, y - r2, x + r2, y + r2, start=180, extent=180, fill="#e9f5d0", outline="")
    r3 = r * 0.80
    canvas.create_arc(x - r3, y - r3, x + r3, y + r3, start=180, extent=180, fill="#ff4d5e", outline="")
    for dx, dy in ((-0.45, 0.25), (0, 0.45), (0.45, 0.25), (-0.2, 0.15), (0.2, 0.15)):
        sx, sy = x + dx * r, y + dy * r
        canvas.create_oval(sx - 3, sy - 5, sx + 3, sy + 5, fill=BOARD, outline="")
    canvas.create_line(x - r * 1.1, y - r * 0.15, x + r * 1.1, y - r * 0.75, fill=SAFFRON, width=5, capstyle="round")


# --------------------------------------------------------------------- app

class Launcher:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.game = None
        self.busy = False
        self.scores_before = {}

        root.title("Fruit Slash")
        root.configure(bg=BOARD)
        root.resizable(False, False)
        try:
            self.icon = tk.PhotoImage(file=os.path.join(HERE, "icon.png"))
            root.iconphoto(True, self.icon)
        except tk.TclError:
            pass  # very old Tk can't read PNG; the window still works
        root.protocol("WM_DELETE_WINDOW", self.quit)

        outer = tk.Frame(root, bg=BOARD, padx=36, pady=26)
        outer.pack(fill="both", expand=True)

        # Header
        head = tk.Frame(outer, bg=BOARD)
        head.pack(fill="x")
        logo = tk.Canvas(head, width=84, height=64, bg=BOARD, highlightthickness=0)
        logo.pack(side="left")
        draw_logo(logo, 42, 26, 34)
        titles = tk.Frame(head, bg=BOARD)
        titles.pack(side="left", padx=(14, 0))
        tk.Label(titles, text="Fruit Slash", bg=BOARD, fg=SAFFRON, font=(FONT, 34, "bold")).pack(anchor="w")
        tk.Label(titles, text="Slice fruit by waving your finger at the camera.",
                 bg=BOARD, fg=MUTED, font=(FONT, 15)).pack(anchor="w")

        # The middle area swaps between: checking / setup / ready / playing / problem
        self.stage = tk.Frame(outer, bg=BOARD, height=260)
        self.stage.pack(fill="x", pady=(22, 18))
        self._build_setup()
        self._build_ready()
        self._build_playing()
        self._build_problem()

        # How to play (always visible)
        how = tk.Frame(outer, bg=PANEL, padx=22, pady=16)
        how.pack(fill="x")
        tk.Label(how, text="How to play", bg=PANEL, fg=PAPER, font=(FONT, 17, "bold")).pack(anchor="w", pady=(0, 6))
        steps = [
            "Sit about an arm's length from the screen so your hand shows on camera.",
            "Point with one finger and swipe it quickly through the fruit.",
            "Don't let fruit fall, and never slice a black bomb.",
            "To stop, press Q on the keyboard or close the game window.",
        ]
        for i, step in enumerate(steps, 1):
            row = tk.Frame(how, bg=PANEL)
            row.pack(anchor="w", fill="x", pady=2)
            tk.Label(row, text=str(i), bg=SAFFRON, fg=INK, font=(FONT, 13, "bold"), width=2).pack(side="left", anchor="n")
            tk.Label(row, text=step, bg=PANEL, fg=PAPER, font=(FONT, 14), wraplength=480,
                     justify="left").pack(side="left", padx=(10, 0))
        tk.Label(outer, text="While playing:  P pause    M sound on/off    F full screen    Q quit",
                 bg=BOARD, fg=MUTED, font=(FONT, 12)).pack(anchor="w", pady=(12, 0))

        self.show_checking()
        self.root.after(100, self._pump)
        self._run_bg(self._initial_check)

    # ------------------------------------------------------------ screens

    def _screen(self, frame):
        for child in self.stage.winfo_children():
            child.pack_forget()
        frame.pack(fill="x")

    def _build_setup(self):
        f = self.setup_frame = tk.Frame(self.stage, bg=PANEL, padx=22, pady=20)
        self.setup_title = tk.Label(f, text="", bg=PANEL, fg=PAPER, font=(FONT, 20, "bold"))
        self.setup_title.pack(anchor="w")
        self.setup_msg = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=(FONT, 14), wraplength=480, justify="left")
        self.setup_msg.pack(anchor="w", pady=(4, 14))
        self.bar = ProgressBar(f)
        self.bar.pack(anchor="w")
        self.setup_step = tk.Label(f, text="", bg=PANEL, fg=PAPER, font=(FONT, 13), wraplength=480, justify="left")
        self.setup_step.pack(anchor="w", pady=(8, 0))
        self.details_link = tk.Label(f, text="Show details", bg=PANEL, fg=SAFFRON, font=(FONT, 12, "underline"), cursor="hand2")
        self.details_link.pack(anchor="w", pady=(8, 0))
        self.details_link.bind("<ButtonRelease-1>", lambda e: self.toggle_details())
        self.details = tk.Text(f, height=8, width=64, bg=BOARD, fg=MUTED, font=("Menlo", 10),
                               relief="flat", highlightthickness=0, wrap="word")
        self.details_shown = False

    def _build_ready(self):
        f = self.ready_frame = tk.Frame(self.stage, bg=BOARD)
        self.ready_note = tk.Label(f, text="", bg=BOARD, fg=GOOD, font=(FONT, 16, "bold"))
        self.ready_note.pack(anchor="w")
        row = self.ready_row = tk.Frame(f, bg=BOARD)
        row.pack(fill="x")
        self.btn_classic = BigButton(row, "Play  -  One Finger", "", lambda: self.play("classic"))
        self.btn_classic.pack(side="left", expand=True, fill="x", padx=(0, 8))
        self.btn_rush = BigButton(row, "Play  -  Two Hands", "", lambda: self.play("rush"), primary=False)
        self.btn_rush.pack(side="left", expand=True, fill="x", padx=(8, 0))
        self.fullscreen = Toggle(f, "Fill the whole screen while playing", value=False)
        self.fullscreen.pack(anchor="w", pady=(16, 0))
        self.refresh_scores()

    def _build_playing(self):
        f = self.playing_frame = tk.Frame(self.stage, bg=PANEL, padx=22, pady=20)
        self.playing_title = tk.Label(f, text="", bg=PANEL, fg=PAPER, font=(FONT, 20, "bold"))
        self.playing_title.pack(anchor="w")
        self.playing_msg = tk.Label(f, text="", bg=PANEL, fg=MUTED, font=(FONT, 14), wraplength=480, justify="left")
        self.playing_msg.pack(anchor="w", pady=(6, 16))
        BigButton(f, "Stop the game", command=self.stop_game, primary=False).pack(anchor="w")

    def _build_problem(self):
        f = self.problem_frame = tk.Frame(self.stage, bg=PANEL, padx=22, pady=20,
                                          highlightthickness=2, highlightbackground=DANGER)
        self.problem_title = tk.Label(f, text="", bg=PANEL, fg=DANGER, font=(FONT, 20, "bold"))
        self.problem_title.pack(anchor="w")
        self.problem_msg = tk.Label(f, text="", bg=PANEL, fg=PAPER, font=(FONT, 14), wraplength=480, justify="left")
        self.problem_msg.pack(anchor="w", pady=(6, 16))
        self.problem_buttons = tk.Frame(f, bg=PANEL)
        self.problem_buttons.pack(anchor="w")

    def show_checking(self):
        self.setup_title.configure(text="Getting ready...")
        self.setup_msg.configure(text="Checking that everything the game needs is in place.")
        self.setup_step.configure(text="")
        self.bar.reset()
        self.bar.pack_forget()
        self.details_link.pack_forget()
        self._screen(self.setup_frame)

    def show_setup(self):
        self.setup_title.configure(text="Setting up (first time only)")
        self.setup_msg.configure(text="Fruit Slash is downloading the parts it needs, about 150 MB. "
                                      "This takes 2 to 10 minutes. Keep this window open and stay online.")
        self.bar.pack(anchor="w", before=self.setup_step)
        self.details_link.pack(anchor="w", pady=(8, 0), after=self.setup_step)
        self.bar.reset()
        self.details.delete("1.0", "end")
        self._screen(self.setup_frame)

    def show_ready(self, note=""):
        self.refresh_scores()
        self.ready_note.configure(text=note)
        if note:
            self.ready_note.pack(anchor="w", pady=(0, 10), before=self.ready_row)
        else:
            self.ready_note.pack_forget()
        self._screen(self.ready_frame)
        self.btn_classic.focus_set()

    def show_playing(self, mode):
        name = "One Finger" if mode == "classic" else "Two Hands"
        self.playing_title.configure(text="Starting %s..." % name)
        self.playing_msg.configure(text="The game opens in its own window in a few seconds. "
                                        "If your Mac asks to use the camera, click Allow.")
        self._screen(self.playing_frame)

    def show_problem(self, title, message, actions):
        """actions: list of (label, callback, primary)."""
        self.problem_title.configure(text=title)
        self.problem_msg.configure(text=message)
        for child in self.problem_buttons.winfo_children():
            child.destroy()
        for label, callback, primary in actions:
            BigButton(self.problem_buttons, label, command=callback, primary=primary).pack(side="left", padx=(0, 12))
        self._screen(self.problem_frame)
        self.root.lift()

    def toggle_details(self):
        self.details_shown = not self.details_shown
        if self.details_shown:
            self.details.pack(anchor="w", fill="x", pady=(8, 0))
            self.details_link.configure(text="Hide details")
            self.details.see("end")
        else:
            self.details.pack_forget()
            self.details_link.configure(text="Show details")

    def refresh_scores(self):
        scores = load_highscores()
        self.btn_classic.set_subtitle("3 lives    Best: %d" % scores.get("classic", 0))
        self.btn_rush.set_subtitle("Gets faster    Best: %d" % scores.get("rush", 0))

    # ------------------------------------------------------------ background work

    def _run_bg(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    def _post(self, *event):
        self.events.put(event)

    def _pump(self):
        try:
            while True:
                event = self.events.get_nowait()
                getattr(self, "on_" + event[0])(*event[1:])
                if SMOKE and event[0] in ("ready", "no_python", "setup_failed", "game_over"):
                    r = self.root
                    print("SMOKE state=%s window=%dx%d+%d+%d" % (event[0], r.winfo_width(), r.winfo_height(),
                                                                 r.winfo_rootx(), r.winfo_rooty()), flush=True)
                    r.after(int(os.environ.get("FRUITSLASH_SMOKE_HOLD_MS", "1500")), r.destroy)
        except queue.Empty:
            pass
        self.root.after(100, self._pump)

    def _initial_check(self):
        if game_is_ready():
            self._post("ready", "")
        elif game_is_ready(deep=True):
            mark_ready()
            self._post("ready", "")
        else:
            self._post("need_setup")

    def _setup(self):
        """Create the venv and install the game's packages. Runs on a thread."""
        log = lambda line: self._post("log", line)
        step = lambda text, frac: self._post("step", text, frac)
        try:
            venv_version = python_version(VENV_PY) if os.access(VENV_PY, os.X_OK) else None
            if venv_version not in GAME_PY_VERSIONS:
                step("Looking for Python on this Mac...", 0.03)
                base = find_game_python()
                if base is None:
                    self._post("no_python")
                    return
                log("Using %s" % base)
                if os.path.isdir(VENV) and os.path.exists(os.path.join(VENV, "pyvenv.cfg")):
                    log("Removing old, unusable game environment at %s" % VENV)
                    shutil.rmtree(VENV)
                step("Making a private space for the game...", 0.06)
                if not self._stream([base, "-m", "venv", VENV], log):
                    self._post("setup_failed", self.last_output)
                    return
            step("Updating the installer...", 0.12)
            self._stream([VENV_PY, "-m", "pip", "install", "--upgrade", "pip", "--disable-pip-version-check"], log)

            step("Downloading game parts...", 0.18)
            progress = [0.18]

            def watch(line):
                log(line)
                m = re.match(r"\s*(Collecting|Downloading|Using cached)\s+(\S+)", line)
                if m:
                    name = re.split(r"[=<>!~\[;-]\d|[=<>!~\[;]", os.path.basename(m.group(2)))[0]
                    progress[0] += (0.85 - progress[0]) * 0.12
                    step("Downloading %s..." % name, progress[0])
                elif line.startswith("Installing collected packages"):
                    step("Installing. Almost done...", 0.9)

            ok = self._stream([VENV_PY, "-m", "pip", "install", "--disable-pip-version-check",
                               "--progress-bar", "off", "-r", REQUIREMENTS], watch)
            if not ok:
                self._post("setup_failed", self.last_output)
                return
            step("Checking everything works...", 0.95)
            if not game_is_ready(deep=True):
                self._post("setup_failed", "")
                return
            mark_ready()
            step("Done!", 1.0)
            time.sleep(0.6)
            self._post("ready", "All set! Pick a game to start.")
        except Exception as e:  # never leave the window stuck on "setting up"
            log("Error: %r" % e)
            self._post("setup_failed", str(e))

    def _stream(self, cmd, on_line):
        """Run a command, feeding each output line to on_line. True if it worked."""
        self.last_output = ""
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1, cwd=PROJECT)
        except OSError as e:
            on_line("Could not run %s: %s" % (cmd[0], e))
            return False
        tail = []
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                on_line(line)
                tail = (tail + [line])[-40:]
        proc.wait()
        self.last_output = "\n".join(tail)
        return proc.returncode == 0

    # ------------------------------------------------------------ events (main thread)

    def on_ready(self, note):
        self.busy = False
        self.show_ready(note)
        autoplay = os.environ.pop("FRUITSLASH_AUTOPLAY", "")  # testing: press Play once
        if autoplay in ("classic", "rush"):
            self.play(autoplay)

    def on_need_setup(self):
        self.start_setup()

    def start_setup(self):
        self.busy = True
        self.show_setup()
        self._run_bg(self._setup)

    def on_step(self, text, fraction):
        self.setup_step.configure(text=text)
        self.bar.set(fraction)

    def on_log(self, line):
        self.details.insert("end", line + "\n")
        if self.details_shown:
            self.details.see("end")

    def on_no_python(self):
        self.busy = False
        self.show_problem(
            "Python 3.12 is needed",
            "The game needs Python 3.12, a free program from python.org. It isn't on this Mac yet.\n\n"
            "1. Click Get Python 3.12.\n"
            "2. Scroll down to Files and click \"macOS 64-bit universal2 installer\".\n"
            "3. Open the downloaded file and click Continue until it's done.\n"
            "4. Come back here and click Try again.",
            [("Get Python 3.12", lambda: webbrowser.open(PYTHON_DOWNLOAD), True),
             ("Try again", self.start_setup, False)])

    def on_setup_failed(self, output):
        self.busy = False
        text = (output or "").lower()
        if any(s in text for s in ("connection", "network", "resolve", "timed out", "temporary failure")):
            message = ("Fruit Slash couldn't download what it needs. Check that the Mac is connected "
                       "to the internet (Wi-Fi), then click Try again.")
        else:
            message = ("Something went wrong while setting up. Click Try again. If it keeps happening, "
                       "click Show details and send a screenshot to whoever set this up for you.")
        self.show_problem("Setup didn't finish", message,
                          [("Try again", self.start_setup, True),
                           ("Show details", self.problem_details, False)])

    def problem_details(self):
        self.show_setup()
        self.setup_title.configure(text="Setup details")
        self.setup_msg.configure(text="This is what happened during setup.")
        self.bar.pack_forget()
        self.details.insert("end", getattr(self, "last_output", "") or "(no details)")
        if not self.details_shown:
            self.toggle_details()

    # ------------------------------------------------------------ playing

    def play(self, mode):
        if self.busy or self.game:
            return
        self.scores_before = load_highscores()
        cmd = [VENV_PY, GAME, "--mode", mode]
        if self.fullscreen.value:
            cmd.append("--fullscreen")
        try:
            self.game = subprocess.Popen(cmd, cwd=PROJECT, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True)
        except OSError:
            self.game = None
            self.start_setup()
            return
        self.show_playing(mode)
        self.root.after(5000, self._playing_hint, mode)
        self._run_bg(self._watch_game, self.game, mode)

    def _playing_hint(self, mode):
        if self.game:
            self.playing_title.configure(text="Game is running")
            self.playing_msg.configure(text="Look for the game window. To stop, press Q on the keyboard, "
                                            "close the game window, or click Stop the game.")

    def _watch_game(self, proc, mode):
        output, _ = proc.communicate()
        # Goes to ~/Library/Logs/FruitSlash.log when started from the app
        print("--- game (%s) exited with %s:\n%s" % (mode, proc.returncode, (output or "")[-3000:]), flush=True)
        self._post("game_over", proc.returncode, output or "", mode)

    def on_game_over(self, code, output, mode):
        self.game = None
        self.root.lift()
        if code == CAMERA_ERROR or "Cannot open camera" in output or "Lost camera feed" in output:
            self.show_problem(
                "The camera didn't start",
                "Your Mac needs to let Fruit Slash use the camera.\n\n"
                "If a box just asked about the camera, click Allow (or OK), then click Try again.\n\n"
                "If no box appeared: click Open Camera Settings, switch on Fruit Slash "
                "in the list, then click Try again. Also make sure no other app, such as a video call, "
                "is using the camera.",
                [("Try again", lambda: self.play(mode), True),
                 ("Open Camera Settings", lambda: subprocess.run(["open", CAMERA_SETTINGS]), False)])
            return
        if code and code > 0:  # negative = we stopped it on purpose
            self.last_output = output[-4000:]
            self.show_problem(
                "The game stopped unexpectedly",
                "Click Play again to restart. If this keeps happening, click Repair to set the game up again.",
                [("Back to start", lambda: self.show_ready(), True),
                 ("Repair", self.repair, False),
                 ("Show details", self.problem_details, False)])
            return
        before, after = self.scores_before, load_highscores()
        if after.get(mode, 0) > before.get(mode, 0):
            note = "New best score: %d! Nice slicing." % after[mode]
        else:
            note = "Thanks for playing! Play again any time."
        self.show_ready(note)

    def repair(self):
        try:
            os.remove(READY_MARKER)
        except OSError:
            pass
        self.start_setup()

    def stop_game(self):
        if self.game:
            self.game.terminate()

    def quit(self):
        if self.game:
            self.game.terminate()
        self.root.destroy()


def main():
    root = tk.Tk()
    Launcher(root)
    root.update_idletasks()
    # Center on screen and bring to the front
    w, h = root.winfo_width(), root.winfo_height()
    x = (root.winfo_screenwidth() - w) // 2
    y = max(40, (root.winfo_screenheight() - h) // 3)
    root.geometry("+%d+%d" % (x, y))
    root.lift()
    root.attributes("-topmost", True)
    root.after(400, lambda: root.attributes("-topmost", False))
    if SMOKE:
        root.after(int(os.environ.get("FRUITSLASH_SMOKE_MS", "900000")), root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
