import time
import math
import vision_real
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

if input("Escribe RUEDAS ELEVADAS: ") != "RUEDAS ELEVADAS":
    raise SystemExit("CANCELADO")

import rclpy
from controlador_real import ControladorReal
from puente_motores import PuenteMotores

from rclpy.signals import SignalHandlerOptions
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
c = m = None
pid = PIDAcople()

seguridad = dict(
    autorizado=True,
    enlace=True,
    bandera_roja=False
)

def pose_segura(pose, t):
    return (
        pose is not None and t is not None
        and 0 <= time.monotonic()-t <= .25
        and all(map(math.isfinite, pose))
        and -.12 <= pose[0] <= -.04
        and abs(pose[1]) <= .02
        and abs(pose[2]) <= math.radians(6)
    )

try:
    c = ControladorReal(2, 0.028, 0., 0.)

    inicio = time.monotonic()
    while time.monotonic()-inicio < 3:
        rclpy.spin_once(c, timeout_sec=.02)
        pose, t = c.vision.leer(1)

    if not c.odom_disponible():
        raise RuntimeError("SIN ODOMETRIA")

    if c.count_publishers('/cmd_vel') != 0:
        raise RuntimeError("OTRO CONTROLADOR ACTIVO")

    if not pose_segura(pose, t):
        raise RuntimeError("POSE INICIAL NO SEGURA")

    m = PuenteMotores(c)

    inicio = time.monotonic()
    while time.monotonic()-inicio < 2:
        rclpy.spin_once(c, timeout_sec=.02)
        c.vision.leer(1)
        if (m.pub.get_subscription_count() == 1
            and c.count_publishers('/cmd_vel') == 1):
            break
    else:
        raise RuntimeError("ENLACE MOTOR NO VALIDADO")

    if not c.odom_disponible() or not m.habilitar(**seguridad):
        raise RuntimeError("MOTOR NO HABILITADO")

    inicio = time.monotonic()
    ultimo = None

    while time.monotonic()-inicio < 1:
        rclpy.spin_once(c, timeout_sec=.02)
        pose, t = c.vision.leer(1)

        if not c.odom_disponible() or not pose_segura(pose, t):
            break

        if c.count_publishers('/cmd_vel') != 1:
            break

        if t == ultimo:
            continue

        ultimo = t
        v, w = pid.calcular(pose, t)

        if v <= 0:
            break

        v = min(.04, v)
        print(f"PID MOTOR: v={v:.3f}", flush=True)

        if not m.enviar(v, 0., **seguridad):
            break

finally:
    if m is not None:
        m.cerrar()
    if c is not None:
        c.cerrar()
    if rclpy.ok():
        rclpy.shutdown()

    print("FIN DE PRUEBA: COMPROBAR PARADA FISICA")
