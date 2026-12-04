import argparse
import sys
import time

import cv2

from camera import Camera
from game import Game
from hand_tracker import HandTracker
from sounds import Sounds
from utils import draw_text

WINDOW = "Fingertip Fruit Slash"
TARGET_FPS = 60
CAMERA_ERROR = 3  # exit code the launcher looks for to show camera help


def parse_args():
    parser = argparse.ArgumentParser(description="Fingertip Fruit Slash")
    parser.add_argument("--mode", choices=["classic", "rush"],
                        help="skip the start screen and begin this mode right away")
    parser.add_argument("--fullscreen", action="store_true", help="start in full screen")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        camera = Camera()
    except RuntimeError as e:
        print(e)
        sys.exit(CAMERA_ERROR)

    sounds = Sounds()
    tracker = HandTracker(camera)
    game = Game(camera.width, camera.height, sounds)
    tracker.start()

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, camera.width, camera.height)
    fullscreen = args.fullscreen
    if fullscreen:
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    if args.mode:
        game.start(args.mode)
    camera_lost = False
    show_fps = False
    render_fps = 0.0

    last_seq = -1
    prev = time.perf_counter()
    try:
        while True:
            seq, frame, tips, stamp = tracker.latest()
            if tracker.failed:
                print("Lost camera feed.")
                camera_lost = True
                break
            if frame is None:  # camera still warming up
                cv2.waitKey(10)
                continue

            now = time.perf_counter()
            dt = min(now - prev, 0.05)  # clamp so a hiccup doesn't teleport fruit
            prev = now
            if dt > 0:
                render_fps = 0.9 * render_fps + 0.1 / dt

            new_data = seq != last_seq
            last_seq = seq
            game.update(dt, tips if new_data else None, stamp, now)
            tracker.set_max_hands(game.hands_needed)

            out = game.draw(frame)
            if show_fps:
                draw_text(out, f"render {render_fps:.0f} fps   tracking {tracker.fps:.0f} fps",
                          (20, camera.height - 20), 0.6, (0, 255, 0), 1)
            cv2.imshow(WINDOW, out)

            # Cap the frame rate so drawing doesn't steal CPU from hand tracking
            spare_ms = int((1.0 / TARGET_FPS - (time.perf_counter() - now)) * 1000)
            key = cv2.waitKey(max(1, spare_ms)) & 0xFF

            if key in (ord("q"), 27):
                break
            elif key == ord("f"):
                fullscreen = not fullscreen
                cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN,
                                      cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL)
            elif key == ord("p"):
                game.toggle_pause()
            elif key == ord("m"):
                sounds.toggle_mute()
            elif key == ord("d"):
                show_fps = not show_fps
            elif key in (ord("1"), ord("2")) and game.state != Game.PLAYING:
                game.start("classic" if key == ord("1") else "rush")

            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        tracker.stop()
        camera.release()
        sounds.close()
        cv2.destroyAllWindows()
    if camera_lost:
        sys.exit(CAMERA_ERROR)


if __name__ == "__main__":
    main()
