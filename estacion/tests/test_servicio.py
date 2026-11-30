import time

import pytest

from estacion_eq02.estrategia import EstrategiaDeCambio
from estacion_eq02.servicio import Estacion

modelos = pytest.importorskip('contrato.modelos')


def _armar(cfg, brazo, parada, n=2, modo='auto'):
    pubs = []
    e = EstrategiaDeCambio(n, brazo, cfg['comun'], cfg['estaciones'][n], parada)
    est = Estacion(n, e, lambda t, d, retain=False: pubs.append((t, d, retain)), cfg['comun'], modo)
    est.al_conectar()
    return est, pubs


def _resultados(pubs):
    return [d for t, d, _ in pubs if t.endswith('/resultado')]


def _esperar(cond, t=3.0):
    fin = time.time() + t
    while time.time() < fin and not cond():
        time.sleep(0.01)


def _sol(equipo=2, dx=0.01, dy=0.0, dth=2.0):
    return {'v': 1, 'ts': time.time(), 'equipo': equipo, 'dock': 2,
            'pose': {'dx': dx, 'dy': dy, 'dth': dth}, 'pieza_trae': 'A', 'id': 1, 'vuelta': 1}


def test_libre_sin_tanda_rechaza(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada)
    assert est.estado == 'LIBRE'
    est.al_mensaje('granprix/estacion/2/solicitud', _sol())
    r = _resultados(pubs)[-1]
    assert not r['ok'] and 'LIBRE' in r['motivo']


def test_flujo_completo_con_turno_y_contrato(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada)
    est.al_mensaje('granprix/carrera/estado', {'v': 1, 'ts': 0, 'tanda': 'T1', 'fase': 'carrera', 'equipos': [2]})
    est.al_mensaje('granprix/estacion/2/turno', {'v': 1, 'ts': 0, 'equipo': 2})
    assert est.estado == 'ESPERANDO'
    est.al_mensaje('granprix/estacion/2/solicitud', _sol())
    _esperar(lambda: _resultados(pubs))
    r = _resultados(pubs)[-1]
    assert r['ok'] and r['pieza_dejo'] == 'B'
    modelos.ResultadoMsg.model_validate(r)
    estados = [d['estado'] for t, d, _ in pubs if t.endswith('/estado')]
    assert 'CAMBIANDO' in estados and 'LISTA' in estados
    for t, d, retain in pubs:
        if t.endswith('/estado'):
            assert retain
            modelos.EstadoEstacionMsg.model_validate(d)


def test_otro_equipo_no_tiene_turno(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada)
    est.al_mensaje('granprix/estacion/2/turno', {'v': 1, 'ts': 0, 'equipo': 7})
    est.al_mensaje('granprix/estacion/2/solicitud', _sol(equipo=2))
    r = _resultados(pubs)[-1]
    assert not r['ok'] and 'turno' in r['motivo']


def test_sin_topico_turno_usa_la_tanda(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada)
    est.al_mensaje('granprix/carrera/estado', {'v': 1, 'ts': 0, 'tanda': 'T1', 'fase': 'carrera', 'equipos': [2]})
    est.al_mensaje('granprix/estacion/2/solicitud', _sol())
    _esperar(lambda: _resultados(pubs))
    assert _resultados(pubs)[-1]['ok']


def test_pose_fuera_de_tolerancia(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada, modo='abierto')
    est.al_mensaje('granprix/estacion/2/solicitud', _sol(dx=0.05))
    assert 'tolerancia' in _resultados(pubs)[-1]['motivo']


def test_bandera_roja_detiene_y_rechaza(cfg, brazo, parada):
    est, pubs = _armar(cfg, brazo, parada, modo='abierto')
    est.al_mensaje('granprix/carrera/bandera', {'v': 1, 'ts': 0, 'bandera': 'roja'})
    assert brazo.parado
    est.al_mensaje('granprix/estacion/2/solicitud', _sol())
    assert 'roja' in _resultados(pubs)[-1]['motivo']


def test_tanda_nueva_reinicia_contadores(cfg, brazo, parada):
    est, _ = _armar(cfg, brazo, parada)
    est.estrategia.reiniciar(3, 2)
    est.al_mensaje('granprix/carrera/estado', {'v': 1, 'ts': 0, 'tanda': 'T9', 'fase': 'pendiente', 'equipos': [2]})
    assert est.estrategia.i_almacen == 0 and est.estrategia.i_recepcion == 0
