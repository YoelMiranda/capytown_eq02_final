import unittest
import threading
from unittest.mock import Mock
from ciclo_oficial import CicloOficial
from carrito.carrera import Orden


class SeguridadReal(unittest.TestCase):

    def setUp(self):
        self.controlador = Mock()
        self.controlador.estop = False
        self.controlador.odom_disponible.return_value = True
        self.controlador.iniciar_carrera.return_value = True
        self.controlador.carrera.estado = "NAVEGANDO"
        self.controlador.carrera.cancelar.return_value = Orden()
        self.controlador.ciclo.return_value = Orden(.10, 0.)

        self.mqtt = Mock()
        self.mqtt.seguridad.return_value = {
            "autorizado": True,
            "enlace": True,
            "bandera_roja": False
        }

        self.motores = Mock()
        self.motores.habilitar.return_value = True
        self.motores.enviar.return_value = True

        self.emergencia = threading.Event()
        self.reloj = Mock(return_value=True)

        self.ciclo = CicloOficial(
            self.controlador,
            self.mqtt,
            self.motores,
            self.emergencia,
            self.reloj
        )

    def comprobar_bloqueo(self):
        self.ciclo.actualizar()
        self.motores.enviar.assert_not_called()

    def test_sin_autorizacion(self):
        self.mqtt.seguridad.return_value["autorizado"] = False
        self.comprobar_bloqueo()

    def test_bandera_roja(self):
        self.mqtt.seguridad.return_value["bandera_roja"] = True
        self.comprobar_bloqueo()

    def test_sin_mqtt(self):
        self.mqtt.seguridad.return_value["enlace"] = False
        self.comprobar_bloqueo()

    def test_sin_odometria(self):
        self.controlador.odom_disponible.return_value = False
        self.comprobar_bloqueo()

    def test_reloj_invalido(self):
        self.reloj.return_value = False
        self.comprobar_bloqueo()

    def test_emergencia(self):
        self.emergencia.set()
        self.comprobar_bloqueo()

    def test_perdida_enlace_en_carrera(self):
        self.ciclo.actualizar()
        self.motores.enviar.assert_called_once()

        self.motores.enviar.reset_mock()
        self.mqtt.seguridad.return_value["enlace"] = False

        self.comprobar_bloqueo()
        self.motores.detener.assert_called_once()
        self.assertTrue(self.ciclo.terminado)


if __name__ == "__main__":
    unittest.main(verbosity=2)
