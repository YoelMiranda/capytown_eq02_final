from estacion_eq02.geometria import cuna_en_brazo


def test_signo_dy_invierte_dy_y_dth():
    e = {'brazo_en_dock': (0.0, -0.29), 'yaw_brazo_deg': -16.9}
    normal = cuna_en_brazo(0.0, 0.02, 3.0, e, {})
    invertido = cuna_en_brazo(0.0, -0.02, -3.0, e, {'signo_dy': -1})
    assert all(abs(a - b) < 1e-9 for a, b in zip(normal, invertido))
    # la estación puede sobrescribir el valor común
    assert cuna_en_brazo(0.0, 0.02, 3.0, dict(e, signo_dy=1), {'signo_dy': -1}) == normal
