from capytown_granprix.nucleo.cronometro import Cronometro


def _vuelta(c, t, sectores, pits=4):
    for k, s in enumerate(sectores):
        for _ in range(1 if k < pits else 0):
            c.pit_ok()
        t += s
        cerrada = c.llegada([2, 3, 4, 1][k], t)
    return t, cerrada


def test_vueltas_y_colores():
    c = Cronometro()
    c.iniciar(0.0)
    t, v1 = _vuelta(c, 0.0, [24.1, 23.8, 24.0, 24.5])
    t, v2 = _vuelta(c, t, [23.6, 23.9, 23.1, 24.2])
    t, v3 = _vuelta(c, t, [25.0, 23.7, 23.5, 24.0])
    assert v1.numero == 1 and round(v1.tiempo, 1) == 96.4 and v1.valida
    col = c.colores()
    assert col[1][0] == 'morado' and col[2][0] == 'amarillo' and col[2][1] == 'morado'
    r = c.resumen(t)
    assert r['mejor'] == min(v1.tiempo, v2.tiempo, v3.tiempo)


def test_vuelta_sin_4_pits_no_es_valida():
    c = Cronometro()
    c.iniciar(0.0)
    _, v = _vuelta(c, 0.0, [20, 20, 20, 20], pits=3)
    assert not v.valida
