import cv2
import time
import math

from acople_visual_real import medir_dock


class VisionPit:

    def __init__(self, tamano_tag=0.06,
                 camara_x=0.0, camara_y=0.0):

        self.ultimo_frame = None
        self.tamano_tag = tamano_tag
        self.camara_x = camara_x
        self.camara_y = camara_y

        self.cam = cv2.VideoCapture(0)
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        if not self.cam.isOpened():
            self.cam.release()
            raise RuntimeError("Camara no disponible")

    def leer(self, estacion):
        self.ultima_estacion = estacion
        self.ultima_pose = None
        self.ultimo_t_pose = None
        self.ultimo_frame = None

        pose, t_pose = self._leer(estacion)

        self.ultima_pose = pose
        self.ultimo_t_pose = t_pose
        self.ultima_lectura = time.monotonic()

        return pose, t_pose

    def _leer(self, estacion):

        if estacion not in (1, 2, 3, 4):
            return None, None

        ok, frame = self.cam.read()
        t_pose = time.monotonic()

        if not ok:
            self.ultimo_frame = None
            return None, None

        self.ultimo_frame = frame.copy()

        pose = medir_dock(
            frame,
            estacion,
            self.tamano_tag,
            self.camara_x,
            self.camara_y
        )

        if pose is None:
            return None, None

        if not all(math.isfinite(x) for x in pose):
            return None, None

        return pose, t_pose

    def cerrar(self):
        self.cam.release()
