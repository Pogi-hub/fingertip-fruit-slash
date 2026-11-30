import math
import random

import cv2

from game_object import GameObject
from utils import shade

# name: (radius, skin BGR, flesh BGR, detail)
FRUIT_TYPES = {
    "apple":      (38, (40, 40, 210),   (190, 230, 250), "stem"),
    "orange":     (40, (0, 140, 255),   (70, 190, 255),  "dots"),
    "lime":       (34, (40, 190, 70),   (150, 240, 190), "dots"),
    "lemon":      (36, (30, 225, 250),  (150, 250, 255), "dots"),
    "plum":       (34, (130, 40, 120),  (110, 200, 240), "stem"),
    "watermelon": (55, (40, 120, 30),   (90, 70, 235),   "stripes"),
    # Specials: never chosen at random, the game spawns them on purpose
    "frost":      (36, (250, 215, 160), (255, 245, 225), "snow"),     # slows time
    "golden":     (34, (30, 200, 255),  (130, 235, 255), "sparkle"),  # +5 points
}
SPECIAL_FRUITS = {"frost", "golden"}
NORMAL_FRUITS = [k for k in FRUIT_TYPES if k not in SPECIAL_FRUITS]


class Fruit(GameObject):

    def __init__(self, x, y, vx, vy, kind=None):
        self.kind = kind or random.choice(NORMAL_FRUITS)
        radius, self.skin, self.flesh, self.detail = FRUIT_TYPES[self.kind]
        super().__init__(x, y, vx, vy, radius)
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-180, 180)  # deg / s
        self.t = 0.0

    @property
    def is_special(self):
        return self.kind in SPECIAL_FRUITS

    def update(self, dt):
        super().update(dt)
        self.angle += self.spin * dt
        self.t += dt

    def draw(self, frame):
        if not self.alive:
            return
        c = (int(self.x), int(self.y))
        r = self.radius
        if self.is_special:  # pulsing glow ring so specials stand out
            glow = r + 8 + int(3 * math.sin(self.t * 10))
            cv2.circle(frame, c, glow, shade(self.skin, 1.5), 2, cv2.LINE_AA)
        cv2.circle(frame, c, r + 3, shade(self.skin, 0.45), -1, cv2.LINE_AA)
        cv2.circle(frame, c, r, self.skin, -1, cv2.LINE_AA)

        a = math.radians(self.angle)
        if self.detail == "stripes":
            for off in (-0.5, 0, 0.5):
                cv2.ellipse(frame, c, (int(r * (0.25 + abs(off))), r), self.angle, 0, 360,
                            shade(self.skin, 0.6), 3, cv2.LINE_AA)
        elif self.detail == "dots":
            for i in range(5):
                da = a + i * 1.26
                p = (int(self.x + math.cos(da) * r * 0.55), int(self.y + math.sin(da) * r * 0.55))
                cv2.circle(frame, p, 2, shade(self.skin, 0.75), -1, cv2.LINE_AA)
        elif self.detail == "stem":
            top = (int(self.x + math.sin(a) * r * 0.85), int(self.y - math.cos(a) * r * 0.85))
            tip = (int(self.x + math.sin(a) * r * 1.25), int(self.y - math.cos(a) * r * 1.25))
            cv2.line(frame, top, tip, (30, 60, 90), 4, cv2.LINE_AA)
        elif self.detail == "snow":
            for i in range(3):
                da = a + i * math.pi / 3
                dx, dy = math.cos(da) * r * 0.6, math.sin(da) * r * 0.6
                cv2.line(frame, (int(self.x - dx), int(self.y - dy)), (int(self.x + dx), int(self.y + dy)),
                         (255, 255, 255), 3, cv2.LINE_AA)
        elif self.detail == "sparkle":
            for i in range(4):
                da = a + i * math.pi / 2
                p = (int(self.x + math.cos(da) * r * 0.5), int(self.y + math.sin(da) * r * 0.5))
                s = 2 + int(2 * abs(math.sin(self.t * 8 + i)))
                cv2.circle(frame, p, s, (255, 255, 255), -1, cv2.LINE_AA)

        # Shine
        hl = (int(self.x - r * 0.35), int(self.y - r * 0.35))
        cv2.ellipse(frame, hl, (max(3, r // 4), max(2, r // 6)), -45, 0, 360,
                    shade(self.skin, 1.6), -1, cv2.LINE_AA)

    def slice(self, cut_angle_deg):
        """Kill this fruit and return its two halves flying apart."""
        self.alive = False
        halves = []
        for side in (0, 180):
            ang = cut_angle_deg + side
            normal = math.radians(ang + 90)  # the side this half covers
            push = 160
            halves.append(FruitHalf(
                self.x, self.y,
                self.vx * 0.6 + math.cos(normal) * push,
                min(self.vy, 0) * 0.4 + math.sin(normal) * push,
                self.radius, self.skin, self.flesh, ang,
            ))
        return halves


class FruitHalf(GameObject):

    def __init__(self, x, y, vx, vy, radius, skin, flesh, angle):
        super().__init__(x, y, vx, vy, radius)
        self.skin = skin
        self.flesh = flesh
        self.angle = angle
        self.spin = random.uniform(-240, 240)

    def update(self, dt):
        super().update(dt)
        self.angle += self.spin * dt

    def draw(self, frame):
        c = (int(self.x), int(self.y))
        r = self.radius
        cv2.ellipse(frame, c, (r + 3, r + 3), self.angle, 0, 180, shade(self.skin, 0.45), -1, cv2.LINE_AA)
        cv2.ellipse(frame, c, (r, r), self.angle, 0, 180, self.skin, -1, cv2.LINE_AA)
        fr = int(r * 0.82)
        cv2.ellipse(frame, c, (fr, fr), self.angle, 0, 180, self.flesh, -1, cv2.LINE_AA)


class Bomb(GameObject):

    def __init__(self, x, y, vx, vy):
        super().__init__(x, y, vx, vy, 36)
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-120, 120)
        self.t = 0.0

    def update(self, dt):
        super().update(dt)
        self.angle += self.spin * dt
        self.t += dt

    def draw(self, frame):
        if not self.alive:
            return
        c = (int(self.x), int(self.y))
        r = self.radius
        a = math.radians(self.angle)
        cv2.circle(frame, c, r + 3, (0, 0, 200), -1, cv2.LINE_AA)  # red warning rim
        cv2.circle(frame, c, r, (35, 35, 35), -1, cv2.LINE_AA)
        cv2.ellipse(frame, (int(self.x - r * 0.35), int(self.y - r * 0.35)),
                    (r // 4, r // 6), -45, 0, 360, (110, 110, 110), -1, cv2.LINE_AA)
        # Fuse + flickering spark
        base = (int(self.x + math.sin(a) * r), int(self.y - math.cos(a) * r))
        end = (int(self.x + math.sin(a + 0.3) * r * 1.45), int(self.y - math.cos(a + 0.3) * r * 1.45))
        cv2.line(frame, base, end, (60, 140, 190), 4, cv2.LINE_AA)
        flicker = 6 + int(4 * abs(math.sin(self.t * 25)))
        cv2.circle(frame, end, flicker, (0, 200, 255), -1, cv2.LINE_AA)
        cv2.circle(frame, end, flicker // 2, (220, 255, 255), -1, cv2.LINE_AA)
