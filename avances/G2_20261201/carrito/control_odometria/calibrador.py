import math


def actualizar_escala(escala, medido, comandado, alpha=0.2):
    if not all(math.isfinite(x) for x in (escala, medido, comandado, alpha)):
        raise ValueError('Valores no finitos')
    if escala <= 0 or not 0 < alpha <= 1:
        raise ValueError('Escala o alpha invalido')
    if comandado == 0:
        return escala
    nueva = medido / comandado
    if nueva <= 0:
        raise ValueError('Medicion incompatible con el comando')
    return (1-alpha)*escala + alpha*nueva
