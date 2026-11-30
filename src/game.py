import itertools
import math
import random

import cv2
import numpy as np

from collision import segment_hits_circle
from effects import Blade, FloatingTexts, Flash, Particles
from fruit import Bomb, Fruit
from game_object import GameObject
from utils import draw_text, load_highscores, save_highscores

MODES = {
    "classic": {"title": "CLASSIC", "sub": "one finger", "hands": 1, "button": "apple"},
    "rush": {"title": "TWO-HAND RUSH", "sub": "both hands, keeps speeding up", "hands": 2, "button": "watermelon"},
}

BLADE_COLORS = [(255, 200, 80), (200, 90, 255)]  # cyan, pink (BGR)


class Game:
    MENU, PLAYING, GAME_OVER = range(3)

    START_LIVES = 3
    COMBO_WINDOW = 0.3   # seconds between slices that still count as one combo
    HIT_PADDING = 8      # px of forgiveness around each fruit
    FREEZE_TIME = 4.0    # seconds of slow-motion from a frost fruit
    FREEZE_SCALE = 0.45  # how slow time runs while frozen
    RUSH_MAX_SPEED = 2.5

    def __init__(self, width, height, sounds):
        self.w = width
        self.h = height
        self.sounds = sounds
        self.blades = [Blade(color) for color in BLADE_COLORS]
        self.particles = Particles()
        self.texts = FloatingTexts()
        self.flash = Flash()
        self.highscores = load_highscores()
        self.mode = "classic"
        self.score = 0
        self.lives = self.START_LIVES
        self.speed = 1.0
        self.freeze = 0.0
        self.shake = 0.0
        self.paused = False
        self.visible_hands = 0
        self.halves = []
        self._go_to_menu(self.MENU)

    @property
    def hands_needed(self):
        return MODES[self.mode]["hands"] if self.state == self.PLAYING else 1

    @property
    def best(self):
        return self.highscores.get(self.mode, 0)

    # ------------------------------------------------------------------ states

    def _go_to_menu(self, state):
        self.state = state
        self.objects = []
        self.pending = []
        self.paused = False
        self.freeze = 0.0
        self.buttons = {}
        for i, (mode, info) in enumerate(MODES.items()):
            btn = Fruit(self.w * (0.32 + 0.36 * i), self.h * 0.6, 0, 0, kind=info["button"])
            btn.radius = 62
            self.buttons[mode] = btn
        self.menu_t = 0.0

    def start(self, mode):
        self.mode = mode
        self.state = self.PLAYING
        self.score = 0
        self.lives = self.START_LIVES
        self.elapsed = 0.0
        self.spawn_timer = 1.0
        self.objects = []
        self.pending = []  # [delay, object] for staggered waves
        self.combo_count = 0
        self.last_slice_time = -1.0
        self.over_timer = None
        self.speed = 1.0
        self.next_speed_step = 1.25
        self.freeze = 0.0
        self.paused = False
        self.sounds.play("start")

    def toggle_pause(self):
        if self.state == self.PLAYING and self.over_timer is None:
            self.paused = not self.paused

    def _end_game(self):
        if self.score > self.best:
            self.highscores[self.mode] = self.score
            save_highscores(self.highscores)
        self.over_timer = 1.2  # let the explosion play before the menu appears

    # ------------------------------------------------------------------ spawning

    def _difficulty(self):
        return min(1.0, self.elapsed / 90.0)

    def _launch(self, obj):
        x = random.uniform(self.w * 0.15, self.w * 0.85)
        apex = random.uniform(0.55, 0.85) * self.h
        obj.x = x
        obj.y = self.h + obj.radius
        obj.vy = -math.sqrt(2 * GameObject.GRAVITY * (apex + obj.radius))
        obj.vx = (self.w / 2 - x) * random.uniform(0.2, 0.7) + random.uniform(-80, 80)
        return obj

    def _spawn_wave(self):
        d = self._difficulty()
        size = random.randint(1, 2 + int(3 * d))
        if self.mode == "rush":
            size += 1  # two hands, more fruit
        bomb_chance = 0.0 if self.elapsed < 6 else 0.08 + 0.15 * d
        specials_ok = self.elapsed > 8
        frost_on_screen = any(getattr(o, "kind", "") == "frost" for o in self.objects)

        for i in range(size):
            r = random.random()
            if r < bomb_chance:
                obj = Bomb(0, 0, 0, 0)
            elif specials_ok and r < bomb_chance + 0.04 and self.freeze <= 0 and not frost_on_screen:
                obj = Fruit(0, 0, 0, 0, kind="frost")
                frost_on_screen = True
            elif specials_ok and r < bomb_chance + 0.08:
                obj = Fruit(0, 0, 0, 0, kind="golden")
            else:
                obj = Fruit(0, 0, 0, 0)
            self.pending.append([i * random.uniform(0.1, 0.25), self._launch(obj)])
        self.spawn_timer = random.uniform(1.0, 1.8) * (1.0 - 0.45 * d)

    # ------------------------------------------------------------------ input

    def _assign_tips(self, tips, stamp):
        """Give each detected fingertip to the blade it most likely belongs to."""
        n = self.hands_needed
        tips = tips[:n]
        blades = self.blades[:n]
        if not tips:
            return
        x_rank = {i: r for r, i in enumerate(sorted(range(len(tips)), key=lambda i: tips[i][0]))}

        def cost(perm):
            dist = 0.0
            for ti, bi in enumerate(perm):
                b = blades[bi]
                if b.is_active(stamp):
                    lx, ly = b.last_pos()
                    dist += math.hypot(tips[ti][0] - lx, tips[ti][1] - ly)
            # Tie-break when blades are idle: left hand -> blade 0, right -> blade 1
            return dist, sum(abs(bi - x_rank[ti]) for ti, bi in enumerate(perm))

        best = min(itertools.permutations(range(len(blades)), len(tips)), key=cost)
        for ti, bi in enumerate(best):
            blades[bi].add(tips[ti], stamp)

    # ------------------------------------------------------------------ update

    def update(self, dt, tips, stamp, now):
        """tips: list of fingertip positions from a NEW camera result, or None if
        there's nothing new since the last call."""
        if tips is not None:
            self.visible_hands = len(tips)
            self._assign_tips(tips, stamp)
        for b in self.blades:
            b.prune(now)
        cuts = []
        for b in self.blades[:self.hands_needed]:
            seg = b.take_cut()
            if seg:
                (x0, y0), (x1, y1) = seg
                cuts.append((seg, math.degrees(math.atan2(y1 - y0, x1 - x0))))

        self.particles.update(dt)
        self.texts.update(dt)
        self.flash.update(dt)
        self.shake = max(0.0, self.shake - dt)

        if self.paused:
            return

        playing = self.state == self.PLAYING
        gdt = dt * self._time_scale() if playing else dt
        for half in self.halves:
            half.update(gdt)
        self.halves = [h for h in self.halves if not h.is_offscreen(self.w, self.h)]

        if not playing:
            self._update_menu(dt, cuts)
            return

        if self.over_timer is not None:
            for obj in self.objects:
                obj.update(gdt)
            self.over_timer -= dt
            if self.over_timer <= 0:
                self._go_to_menu(self.GAME_OVER)
            return

        self.elapsed += dt
        self.freeze = max(0.0, self.freeze - dt)
        if self.mode == "rush":
            self.speed = min(self.RUSH_MAX_SPEED, 1.0 + self.elapsed / 80.0)
            if self.speed >= self.next_speed_step:
                self.next_speed_step += 0.25
                self.texts.add("SPEED UP!", self.w / 2, self.h * 0.22, (80, 200, 255), 1.3, life=1.2)
                self.sounds.play("speedup")

        self.spawn_timer -= gdt
        if self.spawn_timer <= 0:
            self._spawn_wave()

        for p in self.pending:
            p[0] -= gdt
        self.objects += [obj for delay, obj in self.pending if delay <= 0]
        self.pending = [p for p in self.pending if p[0] > 0]

        for obj in self.objects:
            obj.update(gdt)
            if not obj.alive:
                continue
            for seg, angle in cuts:
                if segment_hits_circle(seg[0], seg[1], (obj.x, obj.y), obj.radius + self.HIT_PADDING):
                    self._on_hit(obj, angle, now)
                    if self.over_timer is not None:
                        return
                    break

        # Missed regular fruit costs a life; missed bombs and specials are fine
        for obj in self.objects:
            if obj.alive and isinstance(obj, Fruit) and obj.is_offscreen(self.w, self.h):
                obj.alive = False
                if obj.is_special:
                    continue
                self.lives -= 1
                self.sounds.play("miss")
                self.texts.add("X", min(max(obj.x, 40), self.w - 40), self.h - 40, (0, 0, 255), 1.6)
                if self.lives <= 0:
                    self._end_game()
                    break
        self.objects = [o for o in self.objects if o.alive and not o.is_offscreen(self.w, self.h)]

        # Finish a combo once the player pauses
        if self.combo_count and now - self.last_slice_time > self.COMBO_WINDOW:
            if self.combo_count >= 3:
                self.score += self.combo_count
                self.texts.add(f"COMBO x{self.combo_count}  +{self.combo_count}",
                               self.w / 2, self.h * 0.3, (0, 220, 255), 1.4, life=1.3)
                self.sounds.play("combo")
            self.combo_count = 0

    def _time_scale(self):
        scale = self.speed
        if self.freeze > 0:
            scale *= self.FREEZE_SCALE
        return scale

    def _on_hit(self, obj, cut_angle, now):
        if isinstance(obj, Bomb):
            obj.alive = False
            self.particles.explosion(obj.x, obj.y)
            self.flash.trigger()
            self.shake = 0.5
            self.texts.add("BOOM!", obj.x, obj.y, (0, 80, 255), 2.0, life=1.2)
            self.sounds.play("bomb")
            self._end_game()
            return

        self.halves.extend(obj.slice(cut_angle))
        self.particles.splash(obj.x, obj.y, obj.flesh)
        self.sounds.play("slice")

        if obj.kind == "golden":
            self.score += 5
            self.particles.splash(obj.x, obj.y, (255, 255, 255), count=15)
            self.texts.add("+5", obj.x, obj.y - obj.radius, (30, 220, 255), 1.4)
            self.sounds.play("golden")
        elif obj.kind == "frost":
            self.score += 1
            self.freeze = self.FREEZE_TIME
            self.texts.add("FREEZE!", obj.x, obj.y - obj.radius, (255, 230, 170), 1.4, life=1.2)
            self.sounds.play("frost")
        else:
            self.score += 1
            self.texts.add("+1", obj.x, obj.y - obj.radius, (255, 255, 255), 0.9)

        if now - self.last_slice_time <= self.COMBO_WINDOW:
            self.combo_count += 1
        else:
            self.combo_count = 1
        self.last_slice_time = now

    def _update_menu(self, dt, cuts):
        self.menu_t += dt
        for i, (mode, btn) in enumerate(self.buttons.items()):
            btn.y = self.h * 0.6 + math.sin(self.menu_t * 2.5 + i * 1.5) * 10
            btn.angle += 40 * dt
            for seg, angle in cuts:
                if segment_hits_circle(seg[0], seg[1], (btn.x, btn.y), btn.radius):
                    self.halves.extend(btn.slice(angle))
                    self.particles.splash(btn.x, btn.y, btn.flesh, count=40)
                    self.start(mode)
                    return

    # ------------------------------------------------------------------ draw

    def draw(self, camera_frame):
        # Dim the camera feed so the fruit pops
        frame = cv2.convertScaleAbs(camera_frame, alpha=0.45, beta=0)
        if self.freeze > 0 and self.state == self.PLAYING:
            frame = cv2.add(frame, (70, 30, 0, 0))  # icy blue tint

        for half in self.halves:
            half.draw(frame)
        if self.state == self.PLAYING:
            for obj in self.objects:
                obj.draw(frame)
        else:
            for btn in self.buttons.values():
                btn.draw(frame)

        self.particles.draw(frame)
        self.texts.draw(frame)
        for b in self.blades:
            b.draw(frame)
        self._draw_hud(frame)

        if self.shake > 0:
            mag = int(25 * self.shake)
            frame = np.roll(frame, (random.randint(-mag, mag), random.randint(-mag, mag)), axis=(0, 1))
        return self.flash.apply(frame)

    def _draw_hud(self, frame):
        cx = self.w / 2
        if self.state == self.PLAYING:
            draw_text(frame, f"{self.score}", (30, 70), 2.0, (0, 220, 255), 3)
            draw_text(frame, f"BEST {self.best}", (32, 110), 0.7, (220, 220, 220), 1)
            for i in range(self.START_LIVES):
                lost = i >= self.lives
                color = (0, 0, 255) if lost else (200, 200, 200)
                draw_text(frame, "X", (self.w - 60 - (self.START_LIVES - 1 - i) * 50, 70),
                          1.5 if lost else 1.1, color, 3)
            draw_text(frame, MODES[self.mode]["title"], (cx, 30), 0.7, (200, 200, 200), 1, center=True)
            if self.mode == "rush":
                draw_text(frame, f"SPEED x{self.speed:.2f}", (self.w - 200, 110), 0.7, (80, 200, 255), 2)
            if self.freeze > 0:
                bar_w = int(300 * self.freeze / self.FREEZE_TIME)
                cv2.rectangle(frame, (int(cx - 150), 50), (int(cx - 150 + bar_w), 60), (255, 230, 170), -1)
            if self.paused:
                draw_text(frame, "PAUSED", (cx, self.h * 0.45), 2.4, (255, 255, 255), 4, center=True)
                draw_text(frame, "Press P to resume", (cx, self.h * 0.56), 1.0, (220, 220, 220), 2, center=True)
        else:
            if self.state == self.MENU:
                draw_text(frame, "FINGERTIP FRUIT SLASH", (cx, self.h * 0.15), 2.0, (0, 220, 255), 4, center=True)
                draw_text(frame, "Swipe fast with your index finger. Avoid bombs. Don't drop 3 fruits.",
                          (cx, self.h * 0.27), 0.8, (255, 255, 255), 2, center=True)
                draw_text(frame, "Frost fruit slows time.   Golden fruit = +5.",
                          (cx, self.h * 0.33), 0.8, (255, 230, 170), 2, center=True)
            else:
                draw_text(frame, "GAME OVER", (cx, self.h * 0.15), 2.4, (0, 0, 255), 5, center=True)
                draw_text(frame, f"{MODES[self.mode]['title']}   Score {self.score}    Best {self.best}",
                          (cx, self.h * 0.28), 1.1, (255, 255, 255), 2, center=True)
                draw_text(frame, "Slice a fruit to play again",
                          (cx, self.h * 0.35), 0.8, (220, 220, 220), 2, center=True)
            for mode, btn in self.buttons.items():
                info = MODES[mode]
                draw_text(frame, info["title"], (btn.x, btn.y + btn.radius + 40), 0.9, (255, 255, 255), 2, center=True)
                draw_text(frame, info["sub"], (btn.x, btn.y + btn.radius + 72), 0.6, (200, 200, 200), 1, center=True)
                draw_text(frame, f"best {self.highscores.get(mode, 0)}",
                          (btn.x, btn.y + btn.radius + 98), 0.6, (0, 220, 255), 1, center=True)
            draw_text(frame, "1 / 2: pick mode   P: pause   M: mute   F: fullscreen   D: FPS   Q: quit",
                      (cx, self.h - 25), 0.6, (180, 180, 180), 1, center=True)

        if self.visible_hands == 0:
            msg = "Show both hands to the camera" if self.hands_needed == 2 else "Show your hand to the camera"
            draw_text(frame, msg, (cx, self.h - 60), 0.8, (0, 200, 255), 2, center=True)
