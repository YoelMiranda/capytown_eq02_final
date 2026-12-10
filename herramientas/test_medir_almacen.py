"""medir_almacen.py: validación de puntos y escritura en el yaml de cualquier estación."""
import importlib.util
import shutil
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'estacion'))
from estacion_eq02 import ik  # noqa: E402

_spec = importlib.util.spec_from_file_location('medir_almacen', RAIZ / 'herramientas' / 'medir_almacen.py')
ma = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ma)

BUENO = [165.7, -46.6, 86.2, -179.0, 0.5, -49.7]


def test_problema_detecta_inclinacion_repetidos_y_giro():
    assert ma.problema(BUENO, [], None, ik, 30) is None
    assert 'inclinada' in ma.problema([*BUENO[:3], -160.0, 0.0, -49.7], [], None, ik, 30)
    assert 'mismo sitio' in ma.problema(BUENO, [BUENO], -49.7, ik, 30)
    assert ma.problema(BUENO, [BUENO], -49.7, ik, 30, caja=True) is None
    assert 'girada' in ma.problema([*BUENO[:5], -20.0], [], -49.7, ik, 30)
    assert ma.problema([*BUENO[:5], -49.7 + 90], [], -49.7, ik, 30) is None   # simetría del cubo
    assert 'no puede llegar' in ma.problema([600.0, 0.0, 86.0, -179.0, 0.0, 0.0], [], None, ik, 30)


def test_guardar_en_la_estacion_pedida(tmp_path):
    cfg = tmp_path / 'estaciones_este_brazo.yaml'
    shutil.copy(RAIZ / 'estacion/config/estaciones_E2.yaml', cfg)
    doc = yaml.safe_load(cfg.read_text(encoding='utf-8'))
    puntos = [[100.0 + i, -150.0, 110.04, 0, 0, 0] for i in range(4)]
    copia = ma.guardar(cfg, doc, 3, 'recepcion', puntos, None, escribir_yaw=False)
    nuevo = yaml.safe_load(cfg.read_text(encoding='utf-8'))
    assert nuevo['estaciones'][3]['recepcion_mm'][0] == [100.0, -150.0, 110.0]
    assert nuevo['estaciones'][2] == yaml.safe_load(copia.read_text(encoding='utf-8'))['estaciones'][2]
    assert nuevo['comun']['yaw_almacen_deg'] == doc['comun']['yaw_almacen_deg']
