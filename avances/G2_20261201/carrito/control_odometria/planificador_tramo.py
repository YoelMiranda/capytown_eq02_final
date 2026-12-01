import math


def planificar_tramo(x, y, yaw, dock_x, dock_y):
    if not all(math.isfinite(a) for a in (x,y,yaw,dock_x,dock_y)):
        raise ValueError('Pose invalida')
    dx, dy = dock_x-x, dock_y-y
    distancia = math.hypot(dx,dy)
    if distancia == 0:
        return 0.0, 0.0
    giro = math.atan2(dy,dx)-yaw
    return math.atan2(math.sin(giro),math.cos(giro)), distancia
