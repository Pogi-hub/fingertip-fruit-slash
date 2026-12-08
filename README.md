# Fingertip Fruit Slash

A fruit-slicing game you control with your index fingertip in front of your camera. Play it in the browser, or run it on a Mac.

![A round of Two-Hand Rush: a blade trail cuts across the wooden board, sliced lemon halves fly apart in a burst of juice, and the score reads 5](docs/images/gameplay.jpg)

## Play in the browser

**https://pogi-hub.github.io/fingertip-fruit-slash/**: nothing to install. Works in Chrome, Edge, Firefox and Safari, on computers and phones.
Click **Start with camera** and allow the camera; hand tracking runs inside the browser, so the video never leaves your device.
No camera? Drag with the mouse or a finger instead.

<p>
  <img src="docs/images/landing.jpg" width="72%" alt="The landing page: the headline 'Slice fruit with your fingertip', a Play now button, and a practice board with three fruit to slice">
  <img src="docs/images/phone.jpg" width="24%" alt="The landing page on a phone, with the headline, Play now button and practice board stacked">
</p>

The web version lives in `web/`: `index.html` is the landing page with the rules, `play.html` is the game, and `fruit-art.js` draws the fruit for both.

## Easiest way to play on a Mac (no typing)

1. Open the `FruitNinja` folder in Finder and double-click **Fruit Slash**.
2. The first time, it sets itself up (downloads about 150 MB, takes a few minutes). Just leave the window open.
3. Click **Play - One Finger** or **Play - Two Hands**. If your Mac asks to use the camera, click **Allow**.

If the Mac doesn't have a suitable Python, Fruit Slash says so and links to the Python 3.12 installer.
Keep the app inside this folder. To put it on the Desktop or in the Dock, right-click it, choose **Make Alias**, and move the alias.

If you copy this folder to another Mac, macOS may block the app the first time.
Right-click it and choose **Open**. On newer macOS versions, use **System Settings > Privacy & Security > Open Anyway**.
The launcher's own log is at `~/Library/Logs/FruitSlash.log`.

## Setup (by hand)

Needs Python 3.9 to 3.12, because mediapipe 0.10.21 (the last version with the `mp.solutions` API) has no newer builds.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
venv/bin/python src/main.py                     # start screen
venv/bin/python src/main.py --mode classic      # jump straight into a mode (classic or rush)
venv/bin/python src/main.py --fullscreen
```

The first time you run it, macOS asks for camera permission for your terminal or VS Code. Allow it, then run the game again.

## How to play

![The start screen: the title, the rules in two lines, and two fruit to slice, an apple for Classic and a watermelon for Two-Hand Rush](docs/images/start-screen.jpg)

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

<img src="docs/images/rules.jpg" width="720" alt="What each thing is worth: fruit +1, golden fruit +5, frost fruit +1 and slow time, bomb game over, combo +3 or more">

Keys: `1`/`2` pick mode, `P` pause, `M` mute, `F` fullscreen, `D` show FPS, `Q`/`Esc` quit.

## Code layout

| File | Purpose |
|---|---|
| `Fruit Slash.app` | Double-click starter: finds a Python with Tkinter and opens the launcher |
| `launcher/starter/` | Source of the app's small compiled main program. It stays running so macOS asks for the camera as "Fruit Slash" (a script or python.org's Python can't get camera access when started from Finder). Rebuild with `build.sh`; re-signing makes macOS ask for the camera again |
| `launcher/launcher.py` | Launcher window: first-run setup, Play buttons, best scores, camera help |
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
