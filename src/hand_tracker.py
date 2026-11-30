import threading
import time

import cv2
import mediapipe as mp


class HandTracker:
    """Reads the camera and finds index fingertips on a background thread.

    Running this off the main thread means the game keeps drawing smoothly
    while MediaPipe works, and the game always gets the freshest result
    instead of waiting in line behind old frames.
    """

    INDEX_TIP = 8

    def __init__(self, camera, process_width=480, detection_conf=0.5, tracking_conf=0.3):
        self.camera = camera
        # Detection runs on a smaller copy of the frame: much faster, still precise enough
        self.process_width = process_width
        self.detection_conf = detection_conf
        # Low tracking confidence keeps the hand locked on during blurry fast swipes
        self.tracking_conf = tracking_conf

        self.max_hands = 1
        self._requested_hands = 1
        self._hands = self._make_hands(1)

        self._lock = threading.Lock()
        self._frame = None
        self._tips = []
        self._stamp = 0.0
        self._seq = 0
        self._thread = None
        self._running = False
        self.failed = False
        self.fps = 0.0

    def _make_hands(self, n):
        return mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=n,
            model_complexity=0,
            min_detection_confidence=self.detection_conf,
            min_tracking_confidence=self.tracking_conf,
        )

    def set_max_hands(self, n):
        """Track 1 or 2 hands. Tracking only what's needed keeps it fast."""
        self._requested_hands = n

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        self._hands.close()

    def latest(self):
        """(sequence number, frame, fingertips, capture time) of the newest result."""
        with self._lock:
            return self._seq, self._frame, self._tips, self._stamp

    def _run(self):
        last = time.perf_counter()
        while self._running:
            frame = self.camera.read()
            stamp = time.perf_counter()
            if frame is None:
                self.failed = True
                break

            if self._requested_hands != self.max_hands:
                self._hands.close()
                self.max_hands = self._requested_hands
                self._hands = self._make_hands(self.max_hands)

            tips = self._detect(frame)
            with self._lock:
                self._frame = frame
                self._tips = tips
                self._stamp = stamp
                self._seq += 1

            dt = stamp - last
            last = stamp
            if dt > 0:
                self.fps = 0.9 * self.fps + 0.1 / dt

    def _detect(self, frame):
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (self.process_width, int(h * self.process_width / w)))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._hands.process(rgb)
        if not results.multi_hand_landmarks:
            return []
        tips = []
        for hand in results.multi_hand_landmarks:
            tip = hand.landmark[self.INDEX_TIP]
            tips.append((tip.x * w, tip.y * h))
        return tips
