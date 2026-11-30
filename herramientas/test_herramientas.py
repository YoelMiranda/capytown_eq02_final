import csv
import importlib.util
from pathlib import Path

AQUI = Path(__file__).parent


def _cargar(nombre):
    spec = importlib.util.spec_from_file_location(nombre, AQUI / f'{nombre}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_recalibracion_es_la_mejor():
    sim = _cargar('simular_prediccion')
    p = dict(sd=3.0, sa=-3.0, sdd=0.5, sth=0.4, tag=0.5, alpha=0.35, tol=4.0, tswap=6.0)
    abierto = sim.resumen(p, 'open', 4, 7, corridas=10)
    recal = sim.resumen(p, 'recal', 4, 7, corridas=10)
    assert recal['ultima_vuelta_cm'] < abierto['ultima_vuelta_cm']


def test_validador_detecta_lo_que_falta(tmp_path):
    val = _cargar('validar_evidencia')
    errores = val.validar(tmp_path)
    assert any('vueltas.csv' in e for e in errores)
    for nombre, cols in val.COLUMNAS.items():
        with (tmp_path / nombre).open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(cols)
            for _ in range(12):
                w.writerow(['1'] * len(cols))
    (tmp_path / 'bags' / 'tanda').mkdir(parents=True)
    (tmp_path / 'bags' / 'tanda' / 'metadata.yaml').write_text('x')
    errores = val.validar(tmp_path)
    assert errores and all('lap' in e for e in errores)   # solo faltan los videos
    (tmp_path / 'videos').mkdir()
    for n in range(1, 13):
        (tmp_path / 'videos' / f'lap{n:02d}.mp4').write_bytes(b'')
    assert val.validar(tmp_path) == []
