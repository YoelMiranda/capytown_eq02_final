"""Estrategia logica del equipo. El adaptador fisico del curso no viene en el ZIP.
El puerto recibe la pose dock y debe convertirla usando la geometria oficial.
No contiene coordenadas de articulaciones ni manda comandos al hardware.
"""
from dataclasses import dataclass
import math

PIEZAS = {1:(None,'A'),2:('A','B'),3:('B','C'),4:('C',None)}


@dataclass(frozen=True)
class PoseDock:
    dx: float
    dy: float
    dth: float  # grados, contrato V1


@dataclass(frozen=True)
class ResultadoCambio:
    ok: bool
    pieza_dejo: str | None
    t_cambio: float
    error: str | None = None


class EstrategiaDeCambio:
    def __init__(self, rol, brazo):
        if rol not in PIEZAS:
            raise ValueError('Rol invalido')
        self.rol,self.brazo = rol,brazo

    def cambiar(self, pose, pieza_trae):
        entrada,salida = PIEZAS[self.rol]
        if (pieza_trae != entrada or not all(math.isfinite(a) for a in (pose.dx,pose.dy,pose.dth))
                or math.hypot(pose.dx,pose.dy) > .04 or abs(pose.dth)>6):
            return ResultadoCambio(False, pieza_trae,0.,'Pose o pieza invalida')
        try:
            t = 0.
            if entrada is not None:
                t += self.brazo.retirar(entrada,pose)
            if salida is not None:
                t += self.brazo.colocar(salida,pose)
            return ResultadoCambio(True,salida,t)
        except Exception as exc:
            return ResultadoCambio(False,None,0.,str(exc))
