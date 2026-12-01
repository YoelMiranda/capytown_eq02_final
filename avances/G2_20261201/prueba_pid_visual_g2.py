import cv2
import math
import time
import argparse

from acople_visual_real import medir_dock
from pid_acople import PIDAcople

parser = argparse.ArgumentParser()
parser.add_argument("--id", type=int, default=4)
parser.add_argument("--tamano", type=float, default=.028)
args = parser.parse_args()

pid = PIDAcople()

cam = cv2.VideoCapture(0)
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

print("PID VISUAL G2")
print("ESTACION:", args.id)
print("MOTORES DESACTIVADOS")

ultimo = 0

try:
    if not cam.isOpened():
        raise RuntimeError("CAMARA NO DISPONIBLE")

    while True:
        ok, frame = cam.read()

        if not ok:
            raise RuntimeError("ERROR DE CAMARA")

        pose = medir_dock(
            frame, args.id,
            args.tamano, 0., 0.
        )

        ahora = time.monotonic()
        v, w = pid.calcular(pose, ahora)

        if ahora - ultimo >= .3:
            ultimo = ahora

            if pose is None:
                estado = "SIN_TAG"
            else:
                dx, dy, dth = pose
                distancia = math.hypot(dx, dy)

                if distancia > .18 or abs(dth) > math.radians(25):
                    estado = "FUERA_DE_RANGO"

                elif distancia <= .04 and abs(dth) <= math.radians(6):
                    estado = "ACOPLADO"

                else:
                    estado = "CORRIGIENDO"

                print(
                    f"DX={dx*100:.2f} cm | "
                    f"DY={dy*100:.2f} cm | "
                    f"ANG={math.degrees(dth):.2f}",
                    flush=True
                )

            print(
                f"{estado} | "
                f"V={v:.4f} | W={w:.4f}",
                flush=True
            )

except KeyboardInterrupt:
    print("DIAGNOSTICO FINALIZADO")

finally:
    cam.release()
