import cv2
import json
import time
import sys
from pathlib import Path
from pose_pnp import estimar_pose
import numpy as np
try:
    import pupil_apriltags
except ImportError:
    import pyapriltags
    sys.modules["pupil_apriltags"] = pyapriltags

from estacion.herramientas.herramienta_apriltag import (
    crear_detector, detectar_en
)

with (Path(__file__).resolve().parent / "calibracion_camara.json").open() as f:
    datos = json.load(f)

K = np.array(datos["matriz"], dtype=float)
dist = np.array(datos["distorsion"], dtype=float)

parametros = (
    datos["fx"], datos["fy"],
    datos["cx"], datos["cy"]
)

detector = crear_detector("tag36h11")

def medir_imagen(frame, tamano_tag=0.06):
    if frame.shape[:2] != (480, 640):
        raise RuntimeError("Resolucion incorrecta")

    tags = detectar_en(detector, frame)
    for tag in tags:
        if tag['hamming'] == 0:
            tag['pose'] = estimar_pose(tag['esquinas'], K, dist, tamano_tag)
    return tags

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser(); p.add_argument("--tamano",type=float,default=.028); args=p.parse_args()
    cam = cv2.VideoCapture(0)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    try:
        if not cam.isOpened():
            raise RuntimeError("Camara no disponible")

        inicio = time.monotonic()
        proxima = inicio

        while time.monotonic() - inicio < 15:
            ok, frame = cam.read()

            if not ok:
                raise RuntimeError("Error de captura")

            if time.monotonic() < proxima:
                continue

            for tag in medir_imagen(frame, args.tamano):
                p = tag["pose"]

                if p is not None and tag["hamming"] == 0:
                    print(
                        f"ID: {tag['id']} | "
                        f"Distancia Z: {p['z']*100:.2f} cm | "
                        f"Lateral X: {p['x']*100:.2f} cm | "
                        f"Angulo: {p['dth']:.2f} grados",
                        flush=True
                    )

            proxima = time.monotonic() + 1

    finally:
        cam.release()
