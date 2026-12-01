import cv2
import math
import time
import argparse

from acople_visual_real import medir_dock
from pid_acople import PIDAcople

parser = argparse.ArgumentParser()
parser.add_argument("--id", type=int, default=4)
parser.add_argument("--tamano", type=float, required=True)
args = parser.parse_args()

pid = PIDAcople()

cam = cv2.VideoCapture(0)
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

V_MAX = 0.02
W_MAX = 0.10

print("ESTACIONAMIENTO G2")
print("ESTACION:", args.id)
print("MODO PREPARACION: SIN MOTORES")

ultimo = 0
estable = 0

try:
    if not cam.isOpened():
        raise RuntimeError("CAMARA NO DISPONIBLE")

    while True:
        captura = time.monotonic()
        ok, frame = cam.read()

        if not ok:
            print("ERROR DE CAMARA")
            break

        pose = medir_dock(
            frame, args.id,
            args.tamano, 0., 0.
        )

        ahora = time.monotonic()

        if pose is None or ahora-captura > .25:
            pid.reset()
            estable = 0
            print("PARADA: SIN POSE VIGENTE")
            time.sleep(.05)
            continue

        dx, dy, ang = pose
        distancia = math.hypot(dx, dy)

        if not all(map(math.isfinite, pose)):
            pid.reset()
            break

        v, w = pid.calcular(pose, ahora)

        v = max(-V_MAX, min(V_MAX, v))
        w = max(-W_MAX, min(W_MAX, w))

        if distancia > .18 or abs(ang) > math.radians(25):
            estado = "FUERA_DE_RANGO"
            v = w = 0.
            estable = 0

        elif distancia <= .04 and abs(ang) <= math.radians(6):
            estado = "ACOPLADO"
            v = w = 0.
            estable += 1

        else:
            estado = "APROXIMACION"
            estable = 0

        if ahora-ultimo >= .3:
            ultimo = ahora

            print(
                f"{estado} | "
                f"DX={dx*100:.2f}cm | "
                f"DY={dy*100:.2f}cm | "
                f"ANG={math.degrees(ang):.2f} | "
                f"V={v:.3f} | W={w:.3f}",
                flush=True
            )

        if estable >= 10:
            print("POSICION OBJETIVO CONFIRMADA")
            break

except KeyboardInterrupt:
    print("CANCELACION MANUAL")

finally:
    cam.release()
    print("FIN DEL ESTACIONAMIENTO G2")
