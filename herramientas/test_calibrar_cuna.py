"""calibrar_cuna.ajustar() recupera yaw_brazo, corrección, z y yaw de pinza de mediciones sintéticas."""
import importlib.util
import math
import random
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'estacion'))
from estacion_eq02 import geometria  # noqa: E402

_spec = importlib.util.spec_from_file_location('calibrar_cuna', RAIZ / 'herramientas' / 'calibrar_cuna.py')
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)


def _medir(pose, yaw_b, corr, z, yaw_pinza, ruido_mm=0.0, R=None):
    est = {'brazo_en_dock': [0.0, -0.29], 'yaw_brazo_deg': yaw_b, 'correccion_cuna_mm': corr}
    x, y, yaw_cubo = geometria.cuna_en_brazo(*pose, est, {'cuna_en_carrito': [0.0, -0.11]})
    e = (lambda: R.gauss(0, ruido_mm)) if R else (lambda: 0.0)
    return (x + e(), y + e(), z + e(), -179.5, 0.3, math.degrees(yaw_cubo) + yaw_pinza)


@pytest.mark.parametrize('yaw_b,corr,yaw_pinza', [(-16.9, [-14.6, 52.3], 23.2), (90.0, [11.0, -28.5], -40.0),
                                                   (35.0, [0.0, 0.0], 5.0)])
def test_recupera_parametros_exactos(yaw_b, corr, yaw_pinza):
    poses = [(0.0, 0.0, 0.0), (0.05, 0.0, 0.0), (-0.04, -0.01, 3.0)]
    m = [(p, _medir(p, yaw_b, corr, 204.0, yaw_pinza)) for p in poses]
    r = cc.ajustar(m, geometria=geometria)
    assert r['yaw_brazo_deg'] == pytest.approx(yaw_b, abs=0.1)
    assert r['correccion_cuna_mm'] == pytest.approx(corr, abs=0.1)
    assert r['z_cuna_mm'] == pytest.approx(204.0, abs=0.1)
    assert r['yaw_pinza_deg'] == pytest.approx(cc._norm90(yaw_pinza), abs=0.1)
    assert max(r['residuo_mm']) < 0.2 and r['escala'] == pytest.approx(1.0, abs=0.01)


def test_con_ruido_de_mano_queda_cerca():
    R = random.Random(3)
    poses = [(0.0, 0.0, 0.0), (0.05, 0.0, 0.0), (-0.05, 0.0, 0.0)]
    m = [(p, _medir(p, -16.9, [-14.6, 52.3], 204.0, 23.2, ruido_mm=2.0, R=R)) for p in poses]
    r = cc.ajustar(m, geometria=geometria)
    assert r['yaw_brazo_deg'] == pytest.approx(-16.9, abs=4.0)
    assert r['correccion_cuna_mm'] == pytest.approx([-14.6, 52.3], abs=6.0)


def test_poses_demasiado_juntas():
    m = [((0.0, 0.0, 0.0), _medir((0.0, 0.0, 0.0), 0, [0, 0], 200, 0)),
         ((0.01, 0.0, 0.0), _medir((0.01, 0.0, 0.0), 0, [0, 0], 200, 0))]
    with pytest.raises(ValueError):
        cc.ajustar(m, geometria=geometria)
