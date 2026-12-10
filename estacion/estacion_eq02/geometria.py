"""De la pose del carrito en el dock a la posición de la cuna en el marco del brazo.

Marco del dock: origen en la cruz, x en el rumbo de llegada, y a la izquierda (metros).
Marco del brazo: el de get_coords / send_coords del JetCobot (milímetros).
La pose (dx, dy, dth) la mide el carrito con su cámara y la manda en la solicitud.
"""

import math


def cuna_en_dock(dx: float, dy: float, dth_deg: float, cuna_carrito=(0.0, -0.11)) -> tuple[float, float, float]:
    """Cuna en el marco del dock (m) y rumbo del carrito (rad). La cuna va a la derecha del carrito."""
    th = math.radians(dth_deg)
    ox, oy = cuna_carrito
    return (dx + math.cos(th) * ox - math.sin(th) * oy,
            dy + math.sin(th) * ox + math.cos(th) * oy,
            th)


def dock_a_brazo(x: float, y: float, brazo_en_dock=(0.0, -0.29), yaw_brazo_deg: float = 90.0) -> tuple[float, float]:
    """Punto del marco del dock (m) al marco del brazo (mm).

    brazo_en_dock: posición del eje del brazo en el marco del dock (a 29 cm a la derecha).
    yaw_brazo_deg: hacia dónde apunta el eje x del brazo, medido en el marco del dock
                   (90 = el x del brazo mira hacia el carrito).
    """
    rx, ry = x - brazo_en_dock[0], y - brazo_en_dock[1]
    a = math.radians(yaw_brazo_deg)
    return (1000.0 * (math.cos(a) * rx + math.sin(a) * ry),
            1000.0 * (-math.sin(a) * rx + math.cos(a) * ry))


def cuna_en_brazo(dx, dy, dth_deg, cfg_est: dict, cfg_comun: dict) -> tuple[float, float, float]:
    """(x_mm, y_mm, yaw_cubo_rad) de la cuna en el marco del brazo para esa pose del carrito.

    signo_dy (estación o común, por defecto 1): -1 si el carrito mide dy y dth con el signo
    contrario al de este modelo. Medido el 10/12: con dy más negativo el carrito queda más LEJOS
    del brazo, al revés de lo que supone brazo_en_dock = (0, -0.29).
    """
    s = float(cfg_est.get('signo_dy', cfg_comun.get('signo_dy', 1.0)))
    dy, dth_deg = s * dy, s * dth_deg
    cx, cy, th = cuna_en_dock(dx, dy, dth_deg, tuple(cfg_comun.get('cuna_en_carrito', (0.0, -0.11))))
    yaw_b = float(cfg_est.get('yaw_brazo_deg', 90.0))
    x, y = dock_a_brazo(cx, cy, tuple(cfg_est.get('brazo_en_dock', (0.0, -0.29))), yaw_b)
    corr = cfg_est.get('correccion_cuna_mm', (0.0, 0.0))
    return x + float(corr[0]), y + float(corr[1]), th - math.radians(yaw_b)
