import time
import math
import vision_real
from statistics import median
from pid_acople import PIDAcople

original = vision_real.medir_imagen

def medir(*args, **kwargs):
    tags = original(*args, **kwargs)
    for tag in tags:
        p = tag.get("pose")
        if p is not None:
            for eje in ("x", "y", "z"):
                p[eje] *= 0.81
    return tags

vision_real.medir_imagen = medir

from vision_asincrona import VisionAsincrona

cam = VisionAsincrona(
    tamano_tag=0.028, camara_x=0., camara_y=0.
)

try:
    for caso in [
        "Cubo centrado a 36 cm",
        "Cubo centrado a 20 cm",
        "Cubo centrado a 28 cm",
        "Cubo a 28 cm, desplazado 6 cm a la izquierda",
        "Cubo centrado a 28 cm, girado unos 12 grados"
    ]:
        input(caso + ". Enter: ")
        pid = PIDAcople()
        inicio = time.monotonic()
        ultimo = None
        datos = []

        while time.monotonic() - inicio < 3:
            pose, t = cam.leer(1)
            ahora = time.monotonic()

            if (pose is not None and t is not None
                and t > inicio and 0 <= ahora-t <= .25
                and t != ultimo):
                ultimo = t
                v, w = pid.calcular(pose, t)
                datos.append((*pose, v, w))
            time.sleep(.02)

        if datos:
            dx, dy, ang, v, w = map(median, zip(*datos))
            print(f"dx={dx*100:.2f} cm | dy={dy*100:.2f} cm")
            print(f"Angulo={math.degrees(ang):.2f} grados")
            print(f"PID: v={v:.3f} | w={w:.3f}")
        else:
            print("SIN POSE RECIENTE")

finally:
    cam.cerrar()

print("PRUEBA VISUAL PID TERMINADA")
