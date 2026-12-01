import math


def acople_valido(dx, dy, dth):
    """Error en marco dock: metros y radianes."""
    return (all(math.isfinite(a) for a in (dx, dy, dth))
            and math.hypot(dx, dy) <= 0.04
            and abs(dth) <= math.radians(6))


def corregir_acople(dx, dy, dth):
    if not all(math.isfinite(a) for a in (dx, dy, dth)):
        return 0.0, 0.0
    if acople_valido(dx, dy, dth):
        return 0.0, 0.0
    distancia = math.hypot(dx, dy)
    if distancia <= 0.04:
        return 0.0, max(-0.5, min(0.5, -1.5 * dth))
    rumbo = math.atan2(-dy, -dx)
    error = rumbo - dth
    error = math.atan2(math.sin(error), math.cos(error))
    sentido = 1.0
    if abs(error) > math.pi / 2:
        sentido = -1.0
        error -= math.copysign(math.pi, error)
    w = max(-0.5, min(0.5, 1.5 * error))
    v = 0.0
    if abs(error) < math.radians(20):
        v = sentido * min(0.08, distancia)
    return v, w
