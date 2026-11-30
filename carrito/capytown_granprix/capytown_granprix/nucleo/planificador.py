"""Planificador de tramo y de acople fino. Un tramo es: girar en el sitio y luego avanzar."""

import math
from dataclasses import dataclass

from .geometria import Pose2D, envolver


@dataclass(frozen=True)
class Tramo:
    giro: float        # rad, positivo antihorario
    distancia: float   # m, negativa = marcha atrás


def plan_tramo(desde: Pose2D, hasta_xy: tuple[float, float]) -> Tramo:
    """Giro = atan2 - theta, distancia = hipotenusa (reto, sección 3)."""
    dx, dy = hasta_xy[0] - desde.x, hasta_xy[1] - desde.y
    return Tramo(envolver(math.atan2(dy, dx) - desde.th), math.hypot(dx, dy))


def plan_acople(en_dock: Pose2D, min_mov: float = 0.008) -> list[Tramo]:
    """Desde la pose medida en el marco del dock, ir a la cruz y alinear el rumbo.

    Si la cruz queda detrás, retrocede en vez de dar media vuelta.
    """
    vx, vy = -en_dock.x, -en_dock.y
    dist = math.hypot(vx, vy)
    if dist < min_mov:
        return [Tramo(envolver(-en_dock.th), 0.0)]
    giro = envolver(math.atan2(vy, vx) - en_dock.th)
    if abs(giro) > math.pi / 2:
        giro = envolver(giro - math.pi)
        dist = -dist
    final = envolver(-(en_dock.th + giro))
    return [Tramo(giro, dist), Tramo(final, 0.0)]
