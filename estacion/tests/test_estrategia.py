import pytest

from estacion_eq02.estrategia import EstrategiaDeCambio, PoseDock


@pytest.mark.parametrize('rol,trae,deja,recibe,pinzas', [
    (1, None, 'A', None, 3), (2, 'A', 'B', 'A', 6), (3, 'B', 'C', 'B', 6), (4, 'C', None, 'C', 3)])
def test_cada_rol_hace_su_cambio(cfg, brazo, parada, rol, trae, deja, recibe, pinzas):
    cfg['comun']['precargar_e1'] = False
    e = EstrategiaDeCambio(rol, brazo, cfg['comun'], cfg['estaciones'][rol], parada)
    r = e.cambiar(PoseDock(0.01, -0.02, 3.0), trae)
    assert r.ok, r.error
    assert r.pieza_dejo == deja and r.pieza_recibio == recibe
    assert len(brazo.pinzas) == pinzas   # tomar = abrir + cerrar, dejar = abrir


def test_e1_precargada_solo_baja_y_suelta(cfg, brazo, parada):
    e = EstrategiaDeCambio(1, brazo, cfg['comun'], cfg['estaciones'][1], parada)
    e.preparar()
    assert e.precargada and e.i_almacen == 1
    n = len(brazo.movs)
    r = e.cambiar(PoseDock(0, 0, 0), None)
    assert r.ok and e.i_almacen == 1
    assert len(brazo.movs) - n <= 4


def test_almacen_vacio_falla_sin_caerse(cfg, brazo, parada):
    e = EstrategiaDeCambio(2, brazo, cfg['comun'], cfg['estaciones'][2], parada)
    e.reiniciar(i_almacen=4)
    r = e.cambiar(PoseDock(0, 0, 0), 'A')
    assert not r.ok and 'almacén vacío' in r.error


def test_parada_corta_el_cambio(cfg, brazo, parada):
    parada.set()
    e = EstrategiaDeCambio(3, brazo, cfg['comun'], cfg['estaciones'][3], parada)
    r = e.cambiar(PoseDock(0, 0, 0), 'B')
    assert not r.ok


# ------------------------------------------------------------ con la configuración real de E1
import math  # noqa: E402
from pathlib import Path  # noqa: E402

import yaml  # noqa: E402

CONFIG = Path(__file__).resolve().parents[1] / 'config'
# palabras con las que el piloto deja de reintentar (piloto.py, _pedir_cambio)
FATALES = ('llena', 'vací', 'vaci', 'sin piezas', 'turno', 'roja', 'no llegó', 'no llego', 'brazo', 'parada')


def _e1_real():
    c = yaml.safe_load((CONFIG / 'estaciones_E1.yaml').read_text(encoding='utf-8'))
    c['comun']['t_pinza_s'] = 0.0
    return c['comun'], c['estaciones'][1]


def test_cuna_fuera_de_alcance_no_mueve_nada_y_deja_reintentar(brazo, parada):
    comun, est = _e1_real()
    e = EstrategiaDeCambio(1, brazo, comun, est, parada)
    e.preparar()
    assert e.precargada and e.con_cubo
    n_movs, n_pinzas = len(brazo.movs), len(brazo.pinzas)
    r = e.cambiar(PoseDock(0.0, 0.03, 0.0), None)        # carrito 3 cm lejos del brazo
    assert not r.ok and 'fuera de alcance' in r.error
    assert not any(k in r.error.lower() for k in FATALES), r.error
    assert len(brazo.movs) == n_movs and len(brazo.pinzas) == n_pinzas   # no tocó nada
    assert e.precargada and e.con_cubo                    # el cubo A sigue en la pinza


def test_e1_reintento_no_suelta_el_cubo_precargado(brazo, parada):
    """Antes: tras un fallo, el reintento abría la pinza en reposo (cubo al suelo) y tomaba otro."""
    comun, est = _e1_real()
    e = EstrategiaDeCambio(1, brazo, comun, est, parada)
    e.preparar()
    e.cambiar(PoseDock(0.0, 0.03, 0.0), None)
    brazo.pinzas.clear()
    r = e.cambiar(PoseDock(0.0, -0.02, 0.0), None)       # reacomodado al objetivo del piloto
    assert r.ok, r.error
    assert brazo.pinzas == [comun['pinza_abierta']]      # solo abre al soltar sobre la cuna
    assert e.i_almacen == 1 and not e.con_cubo


def test_no_abre_la_pinza_si_ya_sostiene_un_cubo(brazo, parada):
    comun, est = _e1_real()
    e = EstrategiaDeCambio(1, brazo, comun, est, parada)
    e.con_cubo = True
    r = e.cambiar(PoseDock(0.0, -0.02, 0.0), None)
    assert not r.ok and 'sostiene un cubo' in r.error
    assert brazo.pinzas == []


def test_e1_llega_en_toda_la_ventana_de_acople_del_carrito(brazo, parada):
    """dy_objetivo ± tol_pos del carrito (carrito.yaml) y ± tol_ang: la IK siempre llega."""
    car = yaml.safe_load((CONFIG.parents[1] / 'carrito/capytown_granprix/config/carrito.yaml')
                         .read_text(encoding='utf-8'))
    p = next(v['ros__parameters'] for v in car.values() if 'dy_objetivo' in v.get('ros__parameters', {}))
    dy0, tol, tang = float(p['dy_objetivo']), float(p['tol_pos']), float(p['tol_ang_deg'])
    comun, est = _e1_real()
    for ddx, ddy in ((0, 0), (tol, 0), (-tol, 0), (0, tol), (0, -tol)):
        for dth in (-tang, 0.0, tang):
            e = EstrategiaDeCambio(1, brazo, comun, est, parada)
            r = e.cambiar(PoseDock(ddx, dy0 + ddy, dth), None)
            assert r.ok, (ddx, ddy, dth, r.error)


def test_cuna_fuera_de_alcance_se_rechaza_sin_mover(cfg, brazo, parada):
    cfg['comun']['precargar_e1'] = False
    e = EstrategiaDeCambio(2, brazo, cfg['comun'], cfg['estaciones'][2], parada)
    n = len(brazo.movs)
    r = e.cambiar(PoseDock(0.0, 0.15, 0.0), 'A')          # carrito 15 cm lejos del brazo
    assert not r.ok and 'fuera de alcance' in r.error
    assert len(brazo.movs) == n and e.i_almacen == 0 and e.i_recepcion == 0
    for palabra in ('no llegó', 'brazo', 'parada', 'llena', 'vací', 'turno', 'roja'):
        assert palabra not in r.error.lower()              # el carrito lo trata como reintentable


def test_acercar_si_no_alcanza_no_rechaza(cfg, brazo):
    from estacion_eq02.estrategia import EstrategiaDeCambio, PoseDock
    c = dict(cfg['comun'], acercar_si_no_alcanza=True)
    est = EstrategiaDeCambio(2, brazo, c, cfg['estaciones'][2])
    r = est.cambiar(PoseDock(0.0, 0.05, 0.0), "A")
    assert r.ok, r.error
