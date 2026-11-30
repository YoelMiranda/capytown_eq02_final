import math

import pytest

from capytown_granprix.nucleo.geometria import DOCKS, Pose2D, envolver, marco_dock
from capytown_granprix.nucleo.planificador import plan_acople, plan_tramo


def _aplicar(p: Pose2D, tramos):
    for t in tramos:
        th = envolver(p.th + t.giro)
        p = Pose2D(p.x + t.distancia * math.cos(th), p.y + t.distancia * math.sin(th), th)
    return p


def test_tramo_nominal_e1_e2():
    t = plan_tramo(marco_dock(1), DOCKS[2])
    assert t.giro == pytest.approx(math.pi / 2)
    assert t.distancia == pytest.approx(2.0)


def test_tramo_desde_pose_desviada_llega():
    ini = Pose2D(0.43, 0.37, -1.5)
    fin = _aplicar(ini, [plan_tramo(ini, DOCKS[2])])
    assert (fin.x, fin.y) == pytest.approx(DOCKS[2])


@pytest.mark.parametrize('p', [Pose2D(0.03, 0.02, 0.1), Pose2D(-0.05, 0.0, -0.1),
                               Pose2D(0.0, -0.06, 0.05), Pose2D(0.002, 0.001, 0.15)])
def test_acople_termina_en_la_cruz(p):
    tramos = plan_acople(p)
    fin = _aplicar(p, tramos)
    assert fin.th == pytest.approx(0, abs=1e-9)
    assert math.hypot(fin.x, fin.y) < 0.008   # errores menores a 8 mm solo alinean el rumbo
    assert all(abs(t.giro) <= math.pi / 2 + 1e-9 for t in tramos)
