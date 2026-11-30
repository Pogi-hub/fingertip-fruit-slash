import math
import random
from collections import deque

import cv2

from utils import draw_text, shade


class OneEuroFilter:
    """Smooths jitter when the finger is still, but barely smooths fast motion,
    so the blade doesn't lag behind quick swipes."""

    def __init__(self, min_cutoff=1.0, beta=0.02, d_cutoff=3.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self):
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        if self.t_prev is None:
            self.x_prev, self.t_prev = x, t
            return x
        dt = max(t - self.t_prev, 1e-3)
        dx = (x - self.x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self.dx_prev
        a = self._alpha(self.min_cutoff + self.beta * abs(dx_hat), dt)
        x_hat = a * x + (1 - a) * self.x_prev
        self.x_prev, self.dx_prev, self.t_prev = x_hat, dx_hat, t
        return x_hat


class Blade:
    """The glowing trail that follows one fingertip. Only cuts when moving fast.

    Cutting uses the raw fingertip positions (zero lag). The drawn trail uses
    smoothed positions so it looks steady.
    """

    def __init__(self, color=(255, 200, 80), lifetime=0.18, min_speed=600, grace=0.15):
        self.color = color
        self.lifetime = lifetime    # seconds a trail point lives
        self.min_speed = min_speed  # px / s needed to count as a slash
        # If the hand vanishes for less than this (motion blur on a fast swipe),
        # the trail continues and the gap still cuts
        self.grace = grace
        self.points = deque()       # (raw_x, raw_y, smooth_x, smooth_y, t)
        self.fx = OneEuroFilter()
        self.fy = OneEuroFilter()
        self._fresh = False

    def is_active(self, now):
        return bool(self.points) and now - self.points[-1][4] < self.grace

    def last_pos(self):
        return self.points[-1][:2] if self.points else None

    def add(self, pos, t):
        if self.points and t - self.points[-1][4] > self.grace:
            self.points.clear()
        if not self.points:
            self.fx.reset()
            self.fy.reset()
        x, y = pos
        self.points.append((x, y, self.fx(x, t), self.fy(y, t), t))
        self._fresh = True

    def prune(self, now):
        while self.points and now - self.points[0][4] > self.lifetime:
            self.points.popleft()

    def take_cut(self):
        """Newest movement as ((x0, y0), (x1, y1)) if fast enough to slice, else None.
        Each movement is only returned once."""
        if not self._fresh or len(self.points) < 2:
            self._fresh = False
            return None
        self._fresh = False
        x0, y0, _, _, t0 = self.points[-2]
        x1, y1, _, _, t1 = self.points[-1]
        speed = math.hypot(x1 - x0, y1 - y0) / max(t1 - t0, 1e-3)
        if speed < self.min_speed:
            return None
        return (x0, y0), (x1, y1)

    def draw(self, frame):
        pts = [(int(p[2]), int(p[3])) for p in self.points]
        n = len(pts)
        for i in range(1, n):
            w = 2 + int(10 * i / n)
            cv2.line(frame, pts[i - 1], pts[i], self.color, w + 6, cv2.LINE_AA)
        for i in range(1, n):
            w = 1 + int(6 * i / n)
            cv2.line(frame, pts[i - 1], pts[i], (255, 255, 255), w, cv2.LINE_AA)
        if pts:
            cv2.circle(frame, pts[-1], 9, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, pts[-1], 12, self.color, 2, cv2.LINE_AA)


class Particles:
    """Juice droplets, explosion sparks, etc."""

    def __init__(self):
        self.items = []  # [x, y, vx, vy, life, max_life, color, size]

    def splash(self, x, y, color, count=22, speed=420):
        for _ in range(count):
            a = random.uniform(0, 2 * math.pi)
            s = random.uniform(0.3, 1.0) * speed
            life = random.uniform(0.35, 0.8)
            self.items.append([x, y, math.cos(a) * s, math.sin(a) * s - 120,
                               life, life, color, random.randint(3, 8)])

    def explosion(self, x, y):
        for color in ((0, 200, 255), (0, 120, 255), (200, 255, 255), (80, 80, 80)):
            self.splash(x, y, color, count=35, speed=900)

    def update(self, dt):
        for p in self.items:
            p[3] += 700 * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, frame):
        for x, y, _, _, life, max_life, color, size in self.items:
            r = max(1, int(size * life / max_life))
            cv2.circle(frame, (int(x), int(y)), r, color, -1, cv2.LINE_AA)


class FloatingTexts:
    """'+1', 'COMBO x3', 'X' markers that drift up and disappear."""

    def __init__(self):
        self.items = []  # [text, x, y, life, max_life, color, scale]

    def add(self, text, x, y, color=(255, 255, 255), scale=1.0, life=0.9):
        self.items.append([text, x, y, life, life, color, scale])

    def update(self, dt):
        for t in self.items:
            t[2] -= 60 * dt
            t[3] -= dt
        self.items = [t for t in self.items if t[3] > 0]

    def draw(self, frame):
        for text, x, y, life, max_life, color, scale in self.items:
            fade = max(0.3, life / max_life)
            draw_text(frame, text, (x, y), scale, shade(color, fade), 2, center=True)


class Flash:
    """Full-screen white flash (used when a bomb goes off)."""

    def __init__(self):
        self.strength = 0.0

    def trigger(self, strength=0.9):
        self.strength = strength

    def update(self, dt):
        self.strength = max(0.0, self.strength - dt * 1.5)

    def apply(self, frame):
        if self.strength <= 0:
            return frame
        white = frame.copy()
        white[:] = 255
        return cv2.addWeighted(white, self.strength, frame, 1 - self.strength, 0)
