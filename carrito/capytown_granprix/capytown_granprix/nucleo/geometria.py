"""Poses 2D y el circuito del GranPrix. Sin ROS: se prueba con pytest.

Marco `map`: origen en la esquina de la zona de 2,8 x 2,8 m, x hacia E2 y y hacia E4.
Marco de un dock: origen en la cruz del dock, x en el rumbo de llegada, y a la izquierda.
"""

import math
from dataclasses import dataclass


def envolver(a: float) -> float:
    """Ángulo en (-pi, pi]."""
    return math.atan2(math.sin(a), math.cos(a))


@dataclass(frozen=True)
class Pose2D:
    x: float
    y: float
    th: float

    def componer(self, o: "Pose2D") -> "Pose2D":
        c, s = math.cos(self.th), math.sin(self.th)
        return Pose2D(self.x + c * o.x - s * o.y, self.y + s * o.x + c * o.y, envolver(self.th + o.th))

    def inversa(self) -> "Pose2D":
        c, s = math.cos(self.th), math.sin(self.th)
        return Pose2D(-(c * self.x + s * self.y), s * self.x - c * self.y, -self.th)

    def distancia(self, o: "Pose2D") -> float:
        return math.hypot(o.x - self.x, o.y - self.y)


# ------------------------------------------------------------------ circuito
# Docks en metros (reto, sección 4) y rumbo con el que el carrito LLEGA a cada uno
# (sentido antihorario E1 -> E2 -> E3 -> E4 -> E1).
DOCKS = {1: (0.40, 0.40), 2: (2.40, 0.40), 3: (2.40, 2.40), 4: (0.40, 2.40)}
RUMBO_LLEGADA = {1: -math.pi / 2, 2: 0.0, 3: math.pi / 2, 4: math.pi}

# Pieza que el carrito TRAE al llegar y la que se LLEVA al salir de cada estación.
PIEZA_AL_LLEGAR = {1: None, 2: "A", 3: "B", 4: "C"}
PIEZA_AL_SALIR = {1: "A", 2: "B", 3: "C", 4: None}


def siguiente(estacion: int) -> int:
    return estacion % 4 + 1


def marco_dock(estacion: int) -> Pose2D:
    x, y = DOCKS[estacion]
    return Pose2D(x, y, RUMBO_LLEGADA[estacion])


def dock_a_mapa(estacion: int, en_dock: Pose2D) -> Pose2D:
    return marco_dock(estacion).componer(en_dock)


def mapa_a_dock(estacion: int, en_mapa: Pose2D) -> Pose2D:
    return marco_dock(estacion).inversa().componer(en_mapa)


def dentro_tolerancia(en_dock: Pose2D, tol_pos: float = 0.04, tol_ang_deg: float = 6.0) -> bool:
    return math.hypot(en_dock.x, en_dock.y) <= tol_pos and abs(math.degrees(en_dock.th)) <= tol_ang_deg


# --------------------------------------------------------- cámara -> dock
def pose_en_dock(tx: float, tz: float, yaw_tag: float, dist_tag_dock: float = 0.40,
                 cam_x: float = 0.12, cam_y: float = 0.0, signo_yaw: float = 1.0) -> Pose2D:
    """Pose del CENTRO del carrito en el marco del dock a partir de la pose del tag en la cámara.

    tx, tz:   posición del tag en el marco de la cámara (x a la derecha, z al frente), metros.
    yaw_tag:  atan2(R[0,2], R[2,2]) de la rotación del tag (rad); es el mismo `dth` que da la
              herramienta del curso. Con el carrito girado a la izquierda sale positivo.
    dist_tag_dock: distancia de la cruz del dock al tag (D1 a 0,40 m de la pared sur).
    cam_x, cam_y:  posición de la cámara respecto al centro del carrito (adelante, izquierda).
    signo_yaw:     -1 si en el robot real el signo sale al revés (ver PENDIENTES.md).
    """
    dth = signo_yaw * yaw_tag
    adelante = tz + cam_x
    izquierda = -tx + cam_y
    c, s = math.cos(dth), math.sin(dth)
    dx = dist_tag_dock - (c * adelante - s * izquierda)
    dy = -(s * adelante + c * izquierda)
    return Pose2D(dx, dy, envolver(dth))
