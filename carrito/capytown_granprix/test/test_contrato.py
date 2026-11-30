"""Cada mensaje que publica el carrito debe validar contra los modelos pydantic del curso."""

import pytest

pytest.importorskip('pydantic')
modelos = pytest.importorskip('contrato.modelos')

from capytown_granprix.nucleo import mensajes as M  # noqa: E402


def test_telemetria():
    modelos.TelemetriaMsg.model_validate(M.telemetria(2, 0.4, 0.4, -1.57, 0.1, 0.0, 7.9, 1, 'NAVEGANDO', 'A', 1.0, 1.0))


@pytest.mark.parametrize('tipo,subtipo', [('intervencion', 'web'), ('intervencion', 'fisica'),
                                          ('pit_ok', None), ('reintento', None)])
def test_evento(tipo, subtipo):
    modelos.EventoMsg.model_validate(M.evento(2, tipo, subtipo, estacion=1))


def test_vuelta():
    modelos.VueltaMsg.model_validate(M.vuelta(2, 1, 100.0, 196.4, [24.1, 23.8, 24.0, 24.5], True, 0))


def test_solicitud():
    s = modelos.SolicitudMsg.model_validate(M.solicitud(2, 3, 0.012, -0.008, 0.03, 'B', 1, 7))
    assert s.pose.dth == pytest.approx(1.72)


def test_topicos_como_los_espera_race_control():
    from contrato.topicos import interpretar
    assert interpretar(M.topico_carrito(2, 'telemetria')).numero == 2
    assert interpretar(M.topico_estacion(3, 'solicitud')).canal == 'solicitud'
