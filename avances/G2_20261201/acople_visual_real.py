import cv2
import math
import time
import argparse

from vision_real import medir_imagen
from carrito.camara_apriltag.pose_dock import pose_dock
from carrito.maquina_pit.acople_fino import (
    acople_valido, corregir_acople
)


def medir_dock(frame, estacion, tamano_tag,
               camara_x, camara_y, z_objetivo=0.28):

    tags = medir_imagen(frame, tamano_tag)

    for tag in tags:
        if (tag["id"] == estacion
                and tag["hamming"] == 0
                and tag["pose"] is not None):

            return pose_dock(
                tag["pose"],
                camara_x,
                camara_y,
                z_objetivo
            )

    return None


def calcular_orden(pose):
    if pose is None:
        return 0.0, 0.0, "SIN_TAG"

    if acople_valido(*pose):
        return 0.0, 0.0, "ACOPLADO"

    v, w = corregir_acople(*pose)
    return v, w, "CORRIGIENDO"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int,
                        choices=[1, 2, 3, 4], required=True)
    parser.add_argument("--tamano", type=float, default=0.06)
    args = parser.parse_args()

    cam = cv2.VideoCapture(0)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    try:
        if not cam.isOpened():
            raise RuntimeError("Camara no disponible")

        print("Modo diagnostico: motores desactivados")

        inicio = time.monotonic()

        while time.monotonic() - inicio < 15:
            ok, frame = cam.read()

            if not ok:
                raise RuntimeError("Error de captura")

            pose = medir_dock(
                frame, args.id, args.tamano, 0.0, 0.0
            )

            v, w, estado = calcular_orden(pose)

            if pose is not None:
                dx, dy, dth = pose
                print(
                    f"{estado} | "
                    f"dx={dx*100:.2f} cm | "
                    f"dy={dy*100:.2f} cm | "
                    f"angulo={math.degrees(dth):.2f} | "
                    f"v={v:.3f} | w={w:.3f}",
                    flush=True
                )
            else:
                print("SIN_TAG", flush=True)

            time.sleep(0.3)

    finally:
        cam.release()
