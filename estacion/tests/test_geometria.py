import pytest

from estacion_eq02.geometria import cuna_en_brazo, cuna_en_dock, dock_a_brazo


def test_cuna_nominal_a_18_cm_del_brazo(cfg):
    x, y, yaw = cuna_en_brazo(0, 0, 0, cfg['estaciones'][2], cfg['comun'])
    assert (x, y) == pytest.approx((180.0, 0.0), abs=1e-6)


def test_carrito_corrido_a_la_izquierda_aleja_la_cuna(cfg):
    x, _, _ = cuna_en_brazo(0, 0.03, 0, cfg['estaciones'][2], cfg['comun'])
    assert x == pytest.approx(210.0)


def test_carrito_adelantado_corre_la_cuna_en_y_del_brazo(cfg):
    _, y, _ = cuna_en_brazo(0.02, 0, 0, cfg['estaciones'][2], cfg['comun'])
    assert y == pytest.approx(-20.0)


def test_giro_del_carrito_mueve_la_cuna():
    cx, cy, _ = cuna_en_dock(0, 0, 90)
    assert (cx, cy) == pytest.approx((0.11, 0.0))


def test_dock_a_brazo_origen():
    assert dock_a_brazo(0.0, -0.29) == pytest.approx((0.0, 0.0))
