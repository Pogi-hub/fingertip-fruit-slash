import json
import os

import cv2

FONT = cv2.FONT_HERSHEY_DUPLEX
HIGHSCORE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "highscore.txt")


def shade(color, factor):
    """Darken (factor < 1) or lighten (factor > 1) a BGR color."""
    if factor <= 1:
        return tuple(int(c * factor) for c in color)
    t = factor - 1
    return tuple(int(c + (255 - c) * t) for c in color)


def draw_text(frame, text, pos, scale=1.0, color=(255, 255, 255), thickness=2, center=False):
    """Draw text with a dark outline so it stays readable over the camera feed."""
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, thickness)
    x, y = int(pos[0]), int(pos[1])
    if center:
        x -= tw // 2
        y += th // 2
    # Outline = black copies nudged around the text (a thicker stroke would
    # render wider in OpenCV 5 and not line up)
    o = 2 if scale < 1.2 else 3
    for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (-o, -o), (o, o), (-o, o), (o, -o)):
        cv2.putText(frame, text, (x + dx, y + dy), FONT, scale, (0, 0, 0), thickness, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), FONT, scale, color, thickness, cv2.LINE_AA)


def load_highscores():
    """Best score per game mode, e.g. {"classic": 35, "rush": 12}."""
    try:
        with open(HIGHSCORE_FILE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if isinstance(data, int):  # old format: a single classic score
        return {"classic": data}
    return {k: int(v) for k, v in data.items()}


def save_highscores(scores):
    try:
        with open(HIGHSCORE_FILE, "w") as f:
            json.dump(scores, f)
    except OSError:
        pass
