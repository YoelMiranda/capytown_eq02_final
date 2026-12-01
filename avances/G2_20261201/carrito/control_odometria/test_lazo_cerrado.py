import math
import unittest

from .control_lazo_cerrado import ControlLazoCerrado
from carrito.simulacion import integrar


class PruebasLazoCerrado(unittest.TestCase):

    def simular_tramo(self, objetivo, pose):
        c = ControlLazoCerrado()
        c.iniciar(*objetivo, 0)

        for i in range(1201):
            t = i * .05
            v, w = c.actualizar(pose, t, t)

            self.assertLessEqual(abs(v), .10)
            self.assertLessEqual(abs(w), .50)

            if c.estado in ("FIN", "FALLA"):
                break

            pose = integrar(pose, v*.98, w*.98, .05)

        error = math.hypot(
            objetivo[0]-pose[0],
            objetivo[1]-pose[1]
        )

        self.assertEqual(c.estado, "FIN")
        self.assertLessEqual(error, .025)

    def test_recta(self):
        self.simular_tramo((2,0), (0,0,0))

    def test_desviacion_30(self):
        self.simular_tramo(
            (2,0), (0,0,math.radians(30))
        )

    def test_giro_90(self):
        self.simular_tramo((0,2), (0,0,0))

    def test_giro_180(self):
        self.simular_tramo((-2,0), (0,0,0))

    def test_odometria_perdida(self):
        c = ControlLazoCerrado()
        c.iniciar(2,0,0)
        self.assertEqual(
            c.actualizar(None,None,.1), (0,0)
        )
        self.assertEqual(c.estado, "FALLA")

    def test_odometria_antigua(self):
        c = ControlLazoCerrado()
        c.iniciar(2,0,0)
        self.assertEqual(
            c.actualizar((0,0,0),0,.5), (0,0)
        )
        self.assertEqual(c.estado, "FALLA")

    def test_datos_invalidos(self):
        c = ControlLazoCerrado()
        c.iniciar(2,0,0)
        self.assertEqual(
            c.actualizar((float("nan"),0,0),.1,.1),
            (0,0)
        )
        self.assertEqual(c.estado, "FALLA")

    def test_timeout(self):
        c = ControlLazoCerrado()
        c.iniciar(2,0,0)
        self.assertEqual(
            c.actualizar((0,0,0),61,61), (0,0)
        )
        self.assertEqual(c.estado, "FALLA")

    def test_cancelacion(self):
        c = ControlLazoCerrado()
        c.iniciar(2,0,0)
        self.assertEqual(c.cancelar(), (0,0))
        self.assertEqual(
            c.actualizar((0,0,0),.1,.1), (0,0)
        )


if __name__ == "__main__":
    unittest.main()
