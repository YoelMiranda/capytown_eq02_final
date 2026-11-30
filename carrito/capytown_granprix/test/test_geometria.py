import math

import pytest

from capytown_granprix.nucleo.geometria import (DOCKS, Pose2D, dentro_tolerancia, dock_a_mapa,
                                                mapa_a_dock, pose_en_dock, siguiente)


def test_componer_e_inversa():
    a = Pose2D(1.0, 2.0, 0.7)
    b = Pose2D(-0.3, 0.5, -1.2)
    c = a.componer(b)
    r = a.inversa().componer(c)
    assert r.x == pytest.approx(b.x) and r.y == pytest.approx(b.y) and r.th == pytest.approx(b.th)


def test_dock_ida_y_vuelta():
    for n in DOCKS:
        p = Pose2D(0.02, -0.03, math.radians(4))
        m = dock_a_mapa(n, p)
        q = mapa_a_dock(n, m)
        assert (q.x, q.y, q.th) == pytest.approx((p.x, p.y, p.th))


def test_dock_1_rumbo_sur():
    # 2 cm hacia adelante en D1 (rumbo sur) es y = 0,38 en el mapa
    m = dock_a_mapa(1, Pose2D(0.02, 0.0, 0.0))
    assert (m.x, m.y) == pytest.approx((0.40, 0.38))


def test_siguiente():
    assert [siguiente(n) for n in (1, 2, 3, 4)] == [2, 3, 4, 1]


def test_tolerancia():
    assert dentro_tolerancia(Pose2D(0.03, 0.02, math.radians(5)))
    assert not dentro_tolerancia(Pose2D(0.04, 0.02, 0.0))
    assert not dentro_tolerancia(Pose2D(0.0, 0.0, math.radians(7)))


def _tag_visto(cart: Pose2D, D=0.40, cam_x=0.12):
    """Lo que vería la cámara: tag en (D, 0) del dock expresado en el marco de la cámara."""
    rel = cart.inversa().componer(Pose2D(D, 0.0, 0.0))
    adelante, izquierda = rel.x - cam_x, rel.y
    return -izquierda, adelante, cart.th


@pytest.mark.parametrize('cart', [Pose2D(0, 0, 0), Pose2D(0.03, -0.02, math.radians(5)),
                                  Pose2D(-0.05, 0.04, math.radians(-8))])
def test_pose_en_dock_recupera_la_pose(cart):
    tx, tz, yaw = _tag_visto(cart)
    p = pose_en_dock(tx, tz, yaw)
    assert (p.x, p.y, p.th) == pytest.approx((cart.x, cart.y, cart.th), abs=1e-9)
