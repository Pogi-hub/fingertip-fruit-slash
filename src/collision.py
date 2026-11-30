import math


def segment_hits_circle(p1, p2, center, radius):
    """True if the line segment p1->p2 passes within `radius` of `center`."""
    x1, y1 = p1
    x2, y2 = p2
    cx, cy = center

    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(cx - x1, cy - y1) <= radius

    # Project the circle centre onto the segment, clamped to its ends
    t = ((cx - x1) * dx + (cy - y1) * dy) / length_sq
    t = max(0.0, min(1.0, t))
    nearest_x = x1 + t * dx
    nearest_y = y1 + t * dy
    return math.hypot(cx - nearest_x, cy - nearest_y) <= radius
