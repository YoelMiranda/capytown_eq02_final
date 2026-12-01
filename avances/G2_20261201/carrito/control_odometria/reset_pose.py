"""Transformaciones planas en metros y radianes, sin ROS 2."""
import math

# Coordenadas del PDF, p. 5; yaw de llegada según recorrido antihorario.
DOCKS_MAP = {
    1: (0.4, 0.4, -math.pi / 2),
    2: (2.4, 0.4, 0.0),
    3: (2.4, 2.4, math.pi / 2),
    4: (0.4, 2.4, math.pi),
}


def normalizar(a):
    return math.atan2(math.sin(a), math.cos(a))


def validar(pose):
    if len(pose) != 3 or not all(math.isfinite(a) for a in pose):
        raise ValueError('Pose invalida')


def componer(a, b):
    """T_ac = T_ab * T_bc."""
    validar(a)
    validar(b)
    x, y, th = a
    u, v, phi = b
    c, s = math.cos(th), math.sin(th)
    return x + c*u - s*v, y + s*u + c*v, normalizar(th + phi)


def inversa(pose):
    validar(pose)
    x, y, th = pose
    c, s = math.cos(th), math.sin(th)
    return -c*x - s*y, s*x - c*y, normalizar(-th)


def pose_en_mapa(estacion, pose_dock, docks=None):
    """Pose del centro del robot en map a partir de pose relativa al dock."""
    if docks is None:
        docks = DOCKS_MAP
    return componer(docks[estacion], pose_dock)


def calcular_map_odom(pose_map, pose_odom):
    """T_map_odom = T_map_base * inversa(T_odom_base)."""
    return componer(pose_map, inversa(pose_odom))
