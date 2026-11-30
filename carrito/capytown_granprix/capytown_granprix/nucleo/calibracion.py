"""Estimador de las escalas de distancia (cd) y de giro (ca).

escala = real medido / comandado (en unidades de odometría). El ejecutor manda L/cd y phi/ca,
así que si la escala estimada es la real, el carrito recorre L y gira phi de verdad.
Filtro exponencial de paso alpha y además un paso máximo por parada para no oscilar.
"""

import math
from dataclasses import dataclass, field

from .geometria import Pose2D, envolver


@dataclass
class EstimadorEscalas:
    alpha: float = 0.35
    cd: float = 1.0
    ca: float = 1.0
    limites: tuple[float, float] = (0.85, 1.15)
    paso_max: float = 0.03
    dist_min: float = 0.30            # tramos más cortos no calibran la distancia
    giro_min: float = math.radians(20)
    historial: list[dict] = field(default_factory=list)

    def _filtrar(self, actual: float, medido: float) -> float:
        paso = self.alpha * (medido - actual)
        paso = max(-self.paso_max, min(self.paso_max, paso))
        return max(self.limites[0], min(self.limites[1], actual + paso))

    def actualizar(self, inicio: Pose2D, llegada: Pose2D, dist_odom: float, giro_odom: float) -> dict:
        """inicio y llegada son poses MEDIDAS con el tag (marco map); dist/giro, lo que hizo la odometría."""
        real_d = inicio.distancia(llegada)
        real_g = envolver(llegada.th - inicio.th)
        reg = {"cd_antes": self.cd, "ca_antes": self.ca, "real_d": real_d, "real_g": real_g,
               "odom_d": dist_odom, "odom_g": giro_odom, "usado_d": False, "usado_g": False}
        if abs(dist_odom) >= self.dist_min:
            self.cd = self._filtrar(self.cd, real_d / abs(dist_odom))
            reg["usado_d"] = True
        if abs(giro_odom) >= self.giro_min and math.copysign(1, real_g) == math.copysign(1, giro_odom):
            self.ca = self._filtrar(self.ca, real_g / giro_odom)
            reg["usado_g"] = True
        reg.update(cd=self.cd, ca=self.ca)
        self.historial.append(reg)
        return reg
