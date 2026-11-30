# Fingertip Fruit Slash

A fruit-slicing game you control with your index fingertip in front of your Mac's camera.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
venv/bin/python src/main.py
```

The first time you run it, macOS asks for camera permission for your terminal or VS Code. Allow it, then run the game again.

## How to play

Slice a fruit on the start screen to pick a mode (or press `1` / `2`):

- **Classic**: one finger, 3 lives. The game gets busier over the first 90 seconds.
- **Two-Hand Rush**: both index fingers each get their own blade (cyan and pink). More fruit per wave, and the whole game keeps speeding up (up to x2.5).

Rules:
- Swipe fast through fruit to slice it. Slow movements don't cut.
- Slice 3 or more fruits in one swipe for a combo bonus.
- Each regular fruit you drop costs a life. Slicing a bomb ends the game.
- **Frost fruit** (icy blue): slows time for 4 seconds.
- **Golden fruit**: +5 points.
- Best scores are saved per mode.

Keys: `1`/`2` pick mode, `P` pause, `M` mute, `F` fullscreen, `D` show FPS, `Q`/`Esc` quit.

## Code layout

| File | Purpose |
|---|---|
| `src/main.py` | Main loop: camera → hand tracking → game update → draw |
| `src/camera.py` | Mirrored webcam frames |
| `src/hand_tracker.py` | Camera + MediaPipe fingertip detection on a background thread |
| `src/game.py` | Game states, spawning, scoring, lives, combos, HUD |
| `src/fruit.py` | Fruit, sliced halves, bombs |
| `src/game_object.py` | Shared physics (gravity, velocity) |
| `src/collision.py` | Blade-segment vs circle hit test |
| `src/effects.py` | Blade trail, juice particles, floating text, flash |
| `src/sounds.py` | Sound effects generated in code (played from a separate process) |
| `src/utils.py` | Text drawing, colors, high score file |
