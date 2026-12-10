import sys
import threading
from pathlib import Path

import pytest
import yaml

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / 'vendor' / 'granprix' / 'pc-race'))


class BrazoInstantaneo:
    """Brazo falso que llega al instante (las pruebas no esperan al servo)."""

    def __init__(self):
        self.q = [0.0] * 6
        self.movs, self.pinzas, self.parado = [], [], False

    def leer_angulos(self):
        return list(self.q)

    def enviar_angulos(self, q, velocidad=None):
        self.q = list(q)
        self.movs.append(list(q))

    def esperar_llegada(self, q, tol_deg=2.0, timeout=8.0, al_leer=None, parada=None, tol6_deg=None):
        return (not (parada and parada.is_set())), self.q

    def pinza(self, valor, velocidad=None):
        self.pinzas.append(valor)

    def detener(self):
        self.parado = True


@pytest.fixture
def cfg():
    c = yaml.safe_load((AQUI / 'config' / 'estaciones.yaml').read_text(encoding='utf-8'))
    c['comun']['t_pinza_s'] = 0.0
    c['comun']['t_lista_s'] = 0.0
    c['comun']['margen_alcance_mm'] = 0.0   # la geometría de prueba queda justo en el límite
    return c


@pytest.fixture
def brazo():
    return BrazoInstantaneo()


@pytest.fixture
def parada():
    return threading.Event()
