import math
from .acople_fino import acople_valido


class SupervisorAcople:
    def __init__(self):
        self.reintentos = 0

    def evaluar(self, pose):
        if pose is None or not all(math.isfinite(a) for a in pose):
            return "SIN_TAG"
        if acople_valido(*pose):
            return "ACOPLADO"
        if self.reintentos >= 2:
            return "FALLA"
        self.reintentos += 1
        return "CORREGIR"

    def reiniciar(self):
        self.reintentos = 0
