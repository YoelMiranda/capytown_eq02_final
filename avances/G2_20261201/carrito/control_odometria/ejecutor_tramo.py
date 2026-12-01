import math


def calcular_movimiento(giro, distancia, cd=1.0, ca=1.0):
    if not all(math.isfinite(x) for x in (giro, distancia, cd, ca)) or cd <= 0 or ca <= 0 or distancia < 0:
        raise ValueError('Parametros de movimiento invalidos')
    v = 0.10 if distancia > 0 else 0.0
    w = math.copysign(0.5,giro) if giro != 0 else 0.0
    return w, abs(giro)/(0.5*ca), v, distancia/(0.10*cd)


class EjecutorTramo:
    def __init__(self):
        self.estado = 'ESPERA'
        self.inicio = None

    def iniciar(self, giro, distancia, cd=1.0, ca=1.0):
        self.w, self.t_giro, self.v, self.t_recta = calcular_movimiento(giro, distancia, cd, ca)
        self.estado = 'GIRA' if self.t_giro > 0 else 'AVANZA'
        self.inicio = None

    def actualizar(self, ahora):
        if self.inicio is None:
            self.inicio = ahora
        transcurrido = ahora-self.inicio
        if self.estado == 'GIRA':
            if transcurrido < self.t_giro:
                return 0.0,self.w
            self.estado = 'AVANZA'
            self.inicio = None
        elif self.estado == 'AVANZA':
            if transcurrido < self.t_recta:
                return self.v,0.0
            self.estado = 'FIN'
        return 0.0,0.0

    def cancelar(self):
        self.estado = 'CANCELADO'
