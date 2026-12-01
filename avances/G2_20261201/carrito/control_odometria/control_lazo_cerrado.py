import math


def normalizar(a):
    return math.atan2(math.sin(a), math.cos(a))


def limitar(x, limite):
    return max(-limite, min(limite, x))


class ControlLazoCerrado:

    def __init__(self):
        self.estado = "ESPERA"
        self.tolerancia_distancia = 0.025
        self.tolerancia_angular = math.radians(2)
        self.v_max = 0.10
        self.w_max = 0.50
        self.kp_lineal = 0.8
        self.kp_angular = 1.5

    def iniciar(self, x_objetivo, y_objetivo, ahora):
        if not all(map(math.isfinite,
                       (x_objetivo, y_objetivo, ahora))):
            raise ValueError("Objetivo invalido")

        self.objetivo = (x_objetivo, y_objetivo)
        self.inicio = ahora
        self.ultimo = ahora
        self.estado = "GIRA"

    def cancelar(self):
        self.estado = "CANCELADO"
        return 0.0, 0.0

    def actualizar(self, pose, t_pose, ahora):

        if self.estado not in ("GIRA", "AVANZA"):
            return 0.0, 0.0

        if not math.isfinite(ahora) or ahora < self.ultimo:
            return self.cancelar()

        self.ultimo = ahora

        if ahora - self.inicio > 60:
            self.estado = "FALLA"
            return 0.0, 0.0

        if (pose is None or len(pose) != 3
                or t_pose is None
                or not math.isfinite(t_pose)
                or not all(map(math.isfinite, pose))
                or not 0 <= ahora-t_pose <= .25):
            self.estado = "FALLA"
            return 0.0, 0.0

        x, y, yaw = pose

        dx = self.objetivo[0] - x
        dy = self.objetivo[1] - y

        distancia = math.hypot(dx, dy)

        if distancia <= self.tolerancia_distancia:
            self.estado = "FIN"
            return 0.0, 0.0

        rumbo = math.atan2(dy, dx)
        error = normalizar(rumbo - yaw)

        w = limitar(self.kp_angular * error, self.w_max)

        if self.estado == "GIRA":
            if abs(error) > self.tolerancia_angular:
                return 0.0, w

            self.estado = "AVANZA"
            return 0.0, 0.0

        if abs(error) > math.radians(15):
            self.estado = "GIRA"
            return 0.0, 0.0

        v = min(self.v_max, self.kp_lineal * distancia)

        return v, w
