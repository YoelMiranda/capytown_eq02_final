"""Estimación de escalas por tramo, sin incluir maniobras de acople."""
import math
from .reset_pose import normalizar, validar
from .calibrador import actualizar_escala


def recalibrar_tramo(pose_inicio, pose_llegada, giro, distancia, cd, ca, alpha=0.2):
    """Pose de salida y llegada ANTES de corregir, en el mismo marco map.

    giro y distancia son los objetivos del planificador (no los comandos
    compensados). Retorna (cd_nuevo, ca_nuevo). El ángulo neto es una
    aproximación al giro ejecutado: supone poca deriva durante la recta.
    """
    validar(pose_inicio)
    validar(pose_llegada)
    if (not all(math.isfinite(a) for a in (giro, distancia, cd, ca, alpha))
            or distancia < 0 or cd <= 0 or ca <= 0 or not 0 < alpha <= 1
            or abs(giro) > math.pi):
        raise ValueError('Parametros invalidos')
    x0, y0, th0 = pose_inicio
    x1, y1, th1 = pose_llegada
    # El ejecutor compensa el comando por la escala anterior.
    dist_comandada = distancia / cd
    giro_comandado = giro / ca
    dist_medida = math.hypot(x1-x0, y1-y0)
    giro_medido = normalizar(th1-th0)
    # Cerca de pi, el salto de representacion puede invertir el signo.
    # Descartamos esa medicion y las casi nulas: no aportan una escala fiable.
    if dist_comandada >= 0.10 and dist_medida > 0:
        cd = actualizar_escala(cd, dist_medida, dist_comandada, alpha)
    if (math.radians(5) <= abs(giro_comandado) < math.radians(170)
            and abs(giro_medido) < math.radians(170)
            and giro_medido * giro_comandado > 0):
        ca = actualizar_escala(ca, giro_medido, giro_comandado, alpha)
    return cd, ca
