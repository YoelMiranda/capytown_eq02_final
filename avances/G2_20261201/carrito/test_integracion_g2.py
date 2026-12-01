import math
import unittest

from carrito.simulacion import simular


class IntegracionG2(unittest.TestCase):

    def comprobar_carrera(self, real, calibracion):

        c, t, m, s = simular(
            cd_real=real,
            ca_real=real,
            cd_ini=calibracion,
            ca_ini=calibracion,
            lazo_cerrado=True
        )

        self.assertEqual(c.estado, "FIN")
        self.assertEqual(len(c.vueltas), 4)
        self.assertEqual(len(c.pits), 16)
        self.assertLess(t, 720)
        self.assertIsNone(c.pieza)

        self.assertEqual(
            [p["estacion"] for p in c.pits],
            [1,2,3,4]*4
        )

        self.assertEqual(
            [p["pieza"] for p in c.pits],
            ["A","B","C",None]*4
        )

        for p in c.pits:
            dx, dy, dth = p["despues"]

            self.assertLessEqual(
                math.hypot(dx,dy), .04
            )

            self.assertLessEqual(
                abs(dth), math.radians(6)
            )

            self.assertLess(p["tiempo"], 10)
            self.assertLessEqual(p["reintentos"], 2)

    def test_carrera_ideal(self):
        self.comprobar_carrera(1.,1.)

    def test_error_05(self):
        self.comprobar_carrera(.995,1.)

    def test_error_2_compensado(self):
        self.comprobar_carrera(.98,.98)

    def test_error_5_compensado(self):
        self.comprobar_carrera(.95,.95)

    def test_calibracion_imperfecta(self):
        self.comprobar_carrera(.98,.99)

    def test_perdida_enlace(self):
        c,t,m,s = simular(
            falla_en=10,
            lazo_cerrado=True
        )

        self.assertEqual(c.estado,"FALLA")
        self.assertEqual(s[-1][-3:-1],(0.,0.))

    def test_error_no_compensado(self):
        c,t,m,s = simular(
            cd_real=.95,
            ca_real=.95,
            lazo_cerrado=True
        )

        self.assertEqual(c.estado,"FALLA")
        self.assertEqual(s[-1][-3:-1],(0.,0.))


if __name__ == "__main__":
    unittest.main()
