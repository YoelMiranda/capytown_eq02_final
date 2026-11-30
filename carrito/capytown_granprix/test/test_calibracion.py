import math
import random

from capytown_granprix.nucleo.calibracion import EstimadorEscalas
from capytown_granprix.nucleo.geometria import Pose2D, envolver


def test_converge_a_las_escalas_reales():
    random.seed(1)
    sd, sa = 1.03, 0.97
    est = EstimadorEscalas(alpha=0.35)
    for _ in range(16):
        L, phi = 2.0, math.pi / 2
        dist_o, giro_o = L / est.cd, phi / est.ca
        ini = Pose2D(0, 0, 0)
        th = giro_o * sa
        d = dist_o * sd
        fin = Pose2D(d * math.cos(th) + random.gauss(0, 0.003), d * math.sin(th) + random.gauss(0, 0.003),
                     envolver(th + random.gauss(0, 0.005)))
        est.actualizar(ini, fin, dist_o, giro_o)
    assert abs(est.cd - sd) < 0.01
    assert abs(est.ca - sa) < 0.01


def test_paso_limitado_y_limites():
    est = EstimadorEscalas(alpha=1.0, paso_max=0.03)
    est.actualizar(Pose2D(0, 0, 0), Pose2D(3.0, 0, 0), 2.0, 0.0)
    assert est.cd == 1.03
    for _ in range(20):
        est.actualizar(Pose2D(0, 0, 0), Pose2D(3.0, 0, 0), 2.0, 0.0)
    assert est.cd == 1.15


def test_tramo_corto_no_calibra():
    est = EstimadorEscalas()
    r = est.actualizar(Pose2D(0, 0, 0), Pose2D(0.05, 0, 0.01), 0.04, 0.01)
    assert not r['usado_d'] and not r['usado_g'] and est.cd == 1.0
