import math

def limitar(x, minimo, maximo):
    return max(minimo, min(maximo, x))

def normalizar(x):
    return math.atan2(math.sin(x), math.cos(x))

class PID:
    def __init__(self, kp, ki, kd, limite):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.limite = limite
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.anterior = None
        self.derivada = 0.0

    def calcular(self, error, dt):
        if self.anterior is not None and dt:
            d = (error - self.anterior) / dt
            alfa = dt / (0.12 + dt)
            self.derivada += alfa * (d - self.derivada)

            candidata = limitar(
                self.integral + error * dt, -0.5, 0.5
            )

            u = (self.kp * error +
                 self.ki * candidata +
                 self.kd * self.derivada)

            if abs(u) <= self.limite or u * error < 0:
                self.integral = candidata

        self.anterior = error

        u = (self.kp * error +
             self.ki * self.integral +
             self.kd * self.derivada)

        return limitar(u, -self.limite, self.limite)


class PIDAcople:
    def __init__(self):
        self.lineal = PID(1.0, 0.10, 0.03, 0.04)
        self.angular = PID(1.5, 0.10, 0.05, 0.20)
        self.reset()

    def reset(self):
        self.lineal.reset()
        self.angular.reset()
        self.t = None
        self.modo = None

    def calcular(self, pose, ahora):
        if pose is None or not all(map(math.isfinite, pose)):
            self.reset()
            return 0., 0.

        dx, dy, dth = pose
        distancia = math.hypot(dx, dy)

        if distancia > 0.18 or abs(dth) > math.radians(25):
            self.reset()
            return 0., 0.

        if distancia <= 0.04 and abs(dth) <= math.radians(6):
            self.reset()
            return 0., 0.

        dt = None if self.t is None else ahora - self.t

        if dt is not None and not 0 < dt <= 0.25:
            self.reset()
            return 0., 0.

        if distancia <= 0.04:
            modo = "orientacion"
            ev, ew = 0., -dth
        else:
            ew = normalizar(math.atan2(-dy, -dx) - dth)
            sentido = 1

            if abs(ew) > math.pi / 2:
                sentido = -1
                ew = normalizar(ew - math.copysign(math.pi, ew))

            modo = sentido
            ev = sentido * distancia

        if modo != self.modo:
            self.lineal.reset()
            self.angular.reset()
            dt = None

        self.modo = modo
        self.t = ahora

        if ev == 0 or abs(ew) >= math.radians(20):
            self.lineal.reset()
            v = 0.
        else:
            v = self.lineal.calcular(ev, dt)

        w = self.angular.calcular(ew, dt)
        return v, w


if __name__ == "__main__":
    casos = [
        ("AVANZAR", (-0.10, 0, 0)),
        ("RETROCEDER", (0.10, 0, 0)),
        ("CORREGIR LATERAL", (-0.10, 0.05, 0)),
        ("CORREGIR ANGULO", (0, 0, 0.20)),
        ("OBJETIVO ALCANZADO", (0, 0, 0)),
        ("PERDIDA DE TAG", None)
    ]

    for nombre, pose in casos:
        pid = PIDAcople()
        v, w = pid.calcular(pose, 1.0)
        print(f"{nombre}: v={v:.4f} | w={w:.4f}")

    print("PRUEBA PID SIN MOTORES COMPLETADA")
