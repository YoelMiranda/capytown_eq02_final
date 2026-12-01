import math
import unittest
from .reset_pose import componer, inversa, pose_en_mapa, calcular_map_odom
from .recalibracion_tramo import recalibrar_tramo


class PruebasReset(unittest.TestCase):
    def comprobar_pose(self, a, b):
        for x, y in zip(a, b):
            self.assertAlmostEqual(x, y)

    def test_dock_e2(self):
        self.comprobar_pose(pose_en_mapa(2, (-0.02, 0.01, 0)), (2.38, 0.41, 0))

    def test_dock_e3_rotado(self):
        self.comprobar_pose(pose_en_mapa(3, (-0.02, 0, 0)), (2.4, 2.38, math.pi/2))

    def test_dock_e1_rotado(self):
        self.comprobar_pose(pose_en_mapa(1, (-0.02, 0, 0)), (0.4, 0.42, -math.pi/2))

    def test_inversa(self):
        p = (1, 2, 0.7)
        self.comprobar_pose(componer(p, inversa(p)), (0, 0, 0))

    def test_reset(self):
        odom = (1.8, 0.1, 0.1)
        mapa = (2.38, 0.41, 0.02)
        tf = calcular_map_odom(mapa, odom)
        self.comprobar_pose(componer(tf, odom), mapa)

    def test_calibrar_distancia_y_giro(self):
        cd, ca = recalibrar_tramo((0,0,0), (0,1.8,math.radians(81)), math.pi/2, 2, 1, 1)
        self.comprobar_pose((cd, ca), (0.98, 0.98))

    def test_comando_compensado(self):
        cd, ca = recalibrar_tramo((0,0,0), (0,2,math.pi/2), math.pi/2, 2, 0.8, 0.9)
        self.comprobar_pose((cd, ca), (0.8, 0.9))

    def test_giro_negativo(self):
        _, ca = recalibrar_tramo((0,0,0), (0,-2,-math.radians(81)), -math.pi/2, 2, 1, 1)
        self.assertAlmostEqual(ca, 0.98)

    def test_sin_movimiento(self):
        self.assertEqual(recalibrar_tramo((0,0,0), (0,0,0), 0, 0, 1, 1), (1, 1))

    def test_cruce_pi(self):
        _, ca = recalibrar_tramo((0,0,math.radians(170)), (0,2,math.radians(-100)), math.pi/2, 2, 1, 1)
        self.assertAlmostEqual(ca, 1)

    def test_giro_ambiguo(self):
        _, ca = recalibrar_tramo((0,0,0), (0,2,-math.pi), math.pi, 2, 1, 1)
        self.assertEqual(ca, 1)

    def test_pose_invalida(self):
        with self.assertRaises(ValueError):
            calcular_map_odom((float('nan'),0,0), (0,0,0))


if __name__ == '__main__':
    unittest.main()
