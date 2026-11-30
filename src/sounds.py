"""Sound effects synthesized in code, so no audio files are needed.

The audio runs in a separate small Python process: OpenCV and pygame each ship
their own copy of the SDL library, and loading both into one process on macOS
can crash. The game just sends sound names to that process, one per line.
"""
import os
import random
import subprocess
import sys


class Sounds:
    """Used by the game. Starts the audio process and tells it what to play."""

    def __init__(self, enabled=True):
        self.muted = False
        self.proc = None
        if not enabled:
            return
        try:
            self.proc = subprocess.Popen(
                [sys.executable, os.path.abspath(__file__)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, bufsize=1,
            )
        except OSError:
            self.proc = None

    def toggle_mute(self):
        self.muted = not self.muted

    def play(self, name):
        if self.proc is None or self.muted:
            return
        try:
            self.proc.stdin.write(name + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            self.proc = None  # audio process died; carry on silently

    def close(self):
        if self.proc is None:
            return
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
        self.proc = None


# ---------------------------------------------------------------------- audio process

def _build_bank(pygame, np):
    rate, _, channels = pygame.mixer.get_init()

    def t_(dur):
        return np.arange(int(rate * dur)) / rate

    def to_sound(wave, volume=0.5):
        data = np.int16(np.clip(wave, -1, 1) * 32767 * volume)
        if channels == 2:
            data = np.column_stack([data, data])
        return pygame.sndarray.make_sound(np.ascontiguousarray(data))

    def tone(freqs):
        return np.sin(2 * np.pi * np.cumsum(freqs) / rate)

    def slice_(pitch):
        t = t_(0.2)
        swish = np.diff(np.random.uniform(-1, 1, len(t) + 1)) * np.exp(-t * 22)
        sweep = tone(np.linspace(1800, 500, len(t)) * pitch) * np.exp(-t * 18)
        splat = np.random.uniform(-1, 1, len(t)) * np.exp(-((t - 0.04) ** 2) / 0.0004)
        return to_sound(swish * 0.6 + sweep * 0.4 + splat * 0.3, 0.45)

    def bomb():
        t = t_(1.0)
        rumble = np.cumsum(np.random.uniform(-1, 1, len(t)))
        rumble /= np.abs(rumble).max()
        boom = tone(np.linspace(90, 35, len(t)))
        return to_sound((rumble * 0.8 + boom) * np.exp(-t * 3.5), 0.8)

    def miss():
        t = t_(0.3)
        return to_sound(tone(np.linspace(220, 90, len(t))) * np.exp(-t * 9), 0.5)

    def notes(freqs, dur):
        t = t_(dur)
        return to_sound(np.concatenate([np.sin(2 * np.pi * f * t) * np.exp(-t * 18) for f in freqs]), 0.35)

    def frost():
        t = t_(0.7)
        wave = sum(np.sin(2 * np.pi * f * t) for f in (1500, 2010, 2620)) / 3
        return to_sound(wave * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * t)) * np.exp(-t * 4), 0.4)

    def sweep(f0, f1, dur):
        t = t_(dur)
        return to_sound(tone(np.linspace(f0, f1, len(t))) * np.exp(-t * 8), 0.35)

    return {
        "slice":   [slice_(p) for p in (0.85, 1.0, 1.15, 1.3)],
        "bomb":    [bomb()],
        "miss":    [miss()],
        "combo":   [notes([660, 880, 1100, 1320], 0.07)],
        "golden":  [notes([1320, 1760, 2200], 0.06)],
        "frost":   [frost()],
        "start":   [sweep(300, 1200, 0.25)],
        "speedup": [notes([600, 900], 0.08)],
    }


def _audio_process():
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import numpy as np
        import pygame
        pygame.mixer.pre_init(44100, -16, 1, 256)  # small buffer = low latency
        pygame.mixer.init()
        pygame.mixer.set_num_channels(16)
        bank = _build_bank(pygame, np)
    except Exception:
        bank = None
    for line in sys.stdin:  # ends when the game closes the pipe
        name = line.strip()
        if bank and name in bank:
            random.choice(bank[name]).play()


if __name__ == "__main__":
    _audio_process()
