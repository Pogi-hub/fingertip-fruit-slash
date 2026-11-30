import cv2


class Camera:
    """Wraps the Mac's front camera and returns mirrored frames at a fixed size."""

    def __init__(self, index=0, width=1280, height=720):
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(
                "Cannot open camera. On macOS, allow camera access for your terminal / "
                "VS Code in System Settings > Privacy & Security > Camera, then restart it."
            )
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        # Don't queue up old frames: always hand back the newest one
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.width = width
        self.height = height

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        # Mirror so moving your hand right moves the blade right
        frame = cv2.flip(frame, 1)
        if frame.shape[1] != self.width or frame.shape[0] != self.height:
            frame = cv2.resize(frame, (self.width, self.height))
        return frame

    def release(self):
        self.cap.release()
