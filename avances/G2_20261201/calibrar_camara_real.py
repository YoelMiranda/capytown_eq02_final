import cv2
import numpy as np
import json
import time
from pathlib import Path

patron = (9, 6)
objetivo = 15

obj = np.zeros((54, 3), np.float32)
obj[:, :2] = np.mgrid[0:9, 0:6].T.reshape(-1, 2)

objetos = []
imagenes = []

cam = cv2.VideoCapture(0)
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cam.isOpened():
    raise RuntimeError("No se pudo abrir la camara")

print("Muestra el patron en distintas posiciones", flush=True)
print("La captura comenzara en 5 segundos", flush=True)

inicio = time.monotonic()
proxima = inicio + 5

try:
    while len(imagenes) < objetivo:
        if time.monotonic() - inicio > 180:
            raise RuntimeError("Tiempo de captura agotado")

        ok, frame = cam.read()
        if not ok:
            raise RuntimeError("Error de captura")

        if time.monotonic() < proxima:
            continue

        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        alto, ancho = gris.shape

        if (ancho, alto) != (640, 480):
            raise RuntimeError("Resolucion incorrecta")

        encontrado, esquinas = cv2.findChessboardCornersSB(
            gris, patron
        )

        if not encontrado:
            continue

        repetida = any(
            min(
                np.sqrt(np.mean((esquinas - anterior)**2)),
                np.sqrt(np.mean((esquinas - anterior[::-1])**2))
            ) < 15
            for anterior in imagenes
        )

        if repetida:
            continue

        objetos.append(obj.copy())
        imagenes.append(esquinas.copy())

        print("Captura", len(imagenes), "/", objetivo, flush=True)
        proxima = time.monotonic() + 3

finally:
    cam.release()

error, K, dist, _, _ = cv2.calibrateCamera(
    objetos, imagenes, (640, 480), None, None
)

datos = {
    "robot": "RosCar5",
    "ancho": 640,
    "alto": 480,
    "fx": float(K[0, 0]),
    "fy": float(K[1, 1]),
    "cx": float(K[0, 2]),
    "cy": float(K[1, 2]),
    "matriz": K.tolist(),
    "distorsion": dist.tolist(),
    "error_reproyeccion_px": float(error),
    "capturas": len(imagenes)
}

print(json.dumps(datos, indent=4))

if not np.isfinite(K).all() or not np.isfinite(dist).all():
    raise RuntimeError("Calibracion invalida")

if not np.isfinite(error) or error > 1.0:
    raise RuntimeError("Error de calibracion elevado")

with Path("calibracion_camara.json").open("x") as f:
    json.dump(datos, f, indent=4)

print("CALIBRACION DE CAMARA GUARDADA")
