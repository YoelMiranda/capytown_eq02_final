import math

from .navegacion import Navegacion
from .control_lazo_cerrado import (
    ControlLazoCerrado, normalizar, limitar
)
from .reset_pose import DOCKS_MAP
from .ruta import siguiente_estacion
from .planificador_tramo import planificar_tramo


class NavegacionCerrada(Navegacion):

    def __init__(self):
        super().__init__()
        self.ejecutor = ControlLazoCerrado()
        self.iniciado = False

    def salir_del_pit(self, pose, cd=1., ca=1.):
        if self.estado != "EN_PIT":
            raise RuntimeError("Carrito no listo")

        self.destino = siguiente_estacion(self.estacion)

        x, y, yaw = DOCKS_MAP[self.destino]

        self.objetivo = (x, y)
        self.yaw_objetivo = yaw

        self.giro, self.distancia = planificar_tramo(
            *pose, x, y
        )

        self.iniciado = False
        self.estado = "NAVEGANDO"

    def actualizar(self, ahora, pose=None, t_pose=None):

        if self.estado != "NAVEGANDO":
            return 0., 0.

        if (pose is None or len(pose) != 3
                or t_pose is None
                or not all(map(math.isfinite,
                           (*pose, t_pose, ahora)))
                or not 0 <= ahora-t_pose <= .25):

            self.ejecutor.cancelar()
            self.estado = "FALLA"
            return 0., 0.

        if not self.iniciado:
            self.ejecutor.iniciar(
                *self.objetivo, ahora
            )
            self.iniciado = True

        if (ahora < self.ejecutor.ultimo
                or ahora-self.ejecutor.inicio > 60):
            self.estado = "FALLA"
            self.ejecutor.cancelar()
            return 0., 0.

        if self.ejecutor.estado != "FIN":

            v, w = self.ejecutor.actualizar(
                pose, t_pose, ahora
            )

            if self.ejecutor.estado in (
                "FALLA", "CANCELADO"
            ):
                self.estado = "FALLA"

            return v, w

        self.ejecutor.ultimo = ahora

        distancia = math.hypot(
            self.objetivo[0]-pose[0],
            self.objetivo[1]-pose[1]
        )

        if distancia > .025:
            self.estado = "FALLA"
            self.ejecutor.cancelar()
            return 0., 0.

        error = normalizar(
            self.yaw_objetivo-pose[2]
        )

        if abs(error) > math.radians(2):
            return 0., limitar(1.5*error, .5)

        self.estado = "PIT_PENDIENTE"

        return 0., 0.
