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
