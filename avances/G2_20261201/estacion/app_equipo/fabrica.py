"""Punto de integración de equipo. No sustituye al supervisor/guardián del curso."""
from .estrategia import EstrategiaDeCambio

def crear_estrategia(rol, brazo):
    """El supervisor del curso suministra el puerto físico y el rol de la estación."""
    if rol not in (1,2,3,4):raise ValueError('Rol de estacion invalido')
    if not callable(getattr(brazo,'retirar',None)) or not callable(getattr(brazo,'colocar',None)):
        raise TypeError('Puerto del curso incompatible: requiere retirar/colocar(pieza, pose)')
    return EstrategiaDeCambio(rol,brazo)
