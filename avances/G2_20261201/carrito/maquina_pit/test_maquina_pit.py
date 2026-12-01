import math
import unittest
from .acople_fino import acople_valido, corregir_acople
from .supervisor_acople import SupervisorAcople
from .coordinador_pit import CoordinadorPit

SEGURO = dict(autorizado=True, enlace=True, bandera_roja=False)


class PruebasPit(unittest.TestCase):
    def nuevo(self, estacion=2, pieza='A'):
        p = CoordinadorPit(pid_activo=True)
        p.iniciar(2, estacion, pieza, 0.0)
        return p

    def paso(self, p, t, pose=None, t_pose=None, **seguridad):
        return p.actualizar(t, 1000+t, pose, t if t_pose is None else t_pose,
                            **(SEGURO | seguridad))

    def resultado(self, p, estacion=2, equipo=2, ts=1001.0, ok=True, pieza='B', t=1.0):
        return p.recibir_resultado(estacion, dict(v=1, equipo=equipo, ts=ts,
                    ok=ok, pieza_dejo=pieza), t, **SEGURO)

    def test_tolerancias(self):
        self.assertTrue(acople_valido(0.04, 0, math.radians(6)))
        self.assertFalse(acople_valido(0.03, 0.03, 0))
        self.assertFalse(acople_valido(0, 0, math.radians(6.1)))
        self.assertFalse(acople_valido(float('nan'), 0, 0))

    def test_correccion(self):
        self.assertEqual(corregir_acople(-0.08, 0, 0), (0.08, 0.0))
        self.assertEqual(corregir_acople(0.08, 0, 0), (-0.08, 0.0))
        self.assertLess(corregir_acople(0, 0, math.radians(10))[1], 0)
        self.assertEqual(corregir_acople(0.01, 0, 0), (0, 0))

    def test_supervisor(self):
        s = SupervisorAcople()
        self.assertEqual(s.evaluar(None), 'SIN_TAG')
        for _ in range(2):
            self.assertEqual(s.evaluar((.08, 0, 0)), 'CORREGIR')
        self.assertEqual(s.evaluar((.08, 0, 0)), 'FALLA')
        self.assertEqual(s.evaluar((.02, 0, 0)), 'ACOPLADO')

    def test_pit_completo(self):
        p = self.nuevo()
        salida = self.paso(p, 0.1, (.01, .01, math.radians(3)))
        self.assertEqual(salida.estado, 'INTERCAMBIO')
        self.assertEqual(salida.mensajes[0][0], 'granprix/estacion/2/solicitud')
        self.assertAlmostEqual(salida.mensajes[0][1]['pose']['dth'], 3)
        self.assertEqual(salida.mensajes[0][1]['pieza_trae'], 'A')
        self.assertEqual(self.paso(p, .2).mensajes, ())
        self.assertTrue(self.resultado(p))
        self.assertIsNone(self.paso(p, 1.1, (.01, 0, 0), .9).pose_reset)
        self.assertEqual(self.paso(p, 1.2, (.01, 0, 0)).pose_reset, (.01, 0, 0))
        salida = p.confirmar_reset(1.3, 1001.3, True, **SEGURO)
        self.assertEqual(salida.estado, 'SALIENDO')
        self.assertEqual(salida.mensajes[0][1]['tipo'], 'pit_ok')
        self.assertEqual(p.pieza, 'B')

    def test_dos_intentos_no_por_fotograma(self):
        p = self.nuevo()
        for t in (i / 10 for i in range(1, 21)):
            self.assertGreater(self.paso(p, t, (-.08, 0, 0)).v, 0)
        self.assertEqual(p.supervisor.reintentos, 1)
        self.paso(p, 2.2, (-.08, 0, 0))
        self.paso(p, 2.3, (-.08, 0, 0))
        self.assertEqual(p.supervisor.reintentos, 2)
        self.paso(p, 4.4, (-.08, 0, 0))
        self.assertEqual(self.paso(p, 4.5, (-.08, 0, 0)).estado, 'FALLA')

    def test_pid_interrupcion_temporal(self):
        p = self.nuevo()
        pose = (-.08, 0, 0)
        self.assertGreater(self.paso(p, .1, pose).v, 0)
        salida = self.paso(p, .5, pose)
        self.assertEqual((salida.v, salida.w), (0, 0))
        self.assertGreater(self.paso(p, .6, pose).v, 0)

    def test_sin_tag_y_timeout(self):
        p = self.nuevo()
        self.assertEqual(self.paso(p, .1).v, 0)
        self.assertEqual(self.paso(p, 10).estado, 'FALLA')

    def test_perdida_pose(self):
        p = self.nuevo()
        self.assertGreater(self.paso(p, .1, (-.08, 0, 0)).v, 0)
        salida = self.paso(p, .5, (-.08, 0, 0), .1)
        self.assertEqual((salida.v, salida.w), (0, 0))

    def test_seguridad(self):
        for cambio in (dict(enlace=False), dict(bandera_roja=True), dict(autorizado=False)):
            p = self.nuevo()
            salida = self.paso(p, .1, (-.08, 0, 0), **cambio)
            self.assertEqual((salida.estado, salida.v, salida.w), ('FALLA', 0, 0))

    def test_resultado_ajeno_o_antiguo(self):
        p = self.nuevo()
        self.paso(p, .1, (0, 0, 0))
        self.assertFalse(self.resultado(p, estacion=3))
        self.assertFalse(self.resultado(p, equipo=3))
        self.assertFalse(self.resultado(p, ts=999))
        self.assertEqual(p.estado, 'INTERCAMBIO')

    def test_intercambio_fallido(self):
        for kwargs in (dict(ok=False), dict(pieza='C')):
            p = self.nuevo()
            self.paso(p, .1, (0, 0, 0))
            self.assertFalse(self.resultado(p, **kwargs))
            self.assertEqual(p.estado, 'FALLA')

    def test_reset_no_confirmado(self):
        p = self.nuevo()
        self.paso(p, .1, (0, 0, 0))
        self.resultado(p)
        self.paso(p, 1.1, (0, 0, 0))
        self.assertEqual(p.confirmar_reset(1.2, 1001.2, False, **SEGURO).estado, 'FALLA')

    def test_roles(self):
        for est, antes, despues in [(1,None,'A'),(2,'A','B'),(3,'B','C'),(4,'C',None)]:
            p = self.nuevo(est, antes)
            self.paso(p, .1, (0,0,0))
            self.assertTrue(self.resultado(p, estacion=est, pieza=despues))
            self.assertEqual(p.pieza, despues)

    def test_pose_final_invalida(self):
        p = self.nuevo()
        self.paso(p, .1, (0, 0, 0))
        self.resultado(p)
        self.assertEqual(self.paso(p, 1.1, (.1, 0, 0)).estado, 'FALLA')

    def test_cancelar(self):
        p = self.nuevo()
        p.cancelar()
        salida = self.paso(p, .1, (0, 0, 0))
        self.assertEqual((salida.estado, salida.v, salida.w), ('FALLA', 0, 0))


if __name__ == '__main__':
    unittest.main()
