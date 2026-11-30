class GameObject:
    """Anything that flies through the air. Units are pixels and seconds."""

    GRAVITY = 900.0  # px / s^2

    def __init__(self, x, y, vx, vy, radius):
        # Position
        self.x = x
        self.y = y

        # Velocity
        self.vx = vx
        self.vy = vy

        self.radius = radius

        # State
        self.alive = True

    def update(self, dt):
        self.vy += GameObject.GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

    def is_offscreen(self, width, height):
        falling_out = self.vy > 0 and self.y - self.radius > height
        off_sides = self.x + self.radius < -200 or self.x - self.radius > width + 200
        return falling_out or off_sides
