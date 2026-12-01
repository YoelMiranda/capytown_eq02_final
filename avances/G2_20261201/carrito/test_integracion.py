import math
import sys
import unittest
from pathlib import Path
from .simulacion import simular, SEGURO
from .carrera import Carrera
from .control_odometria.ejecutor_tramo import EjecutorTramo, calcular_movimiento
from .control_odometria.planificador_tramo import planificar_tramo
from .camara_apriltag.pose_dock import pose_dock
from estacion.app_equipo.estacion_simulada import EstacionSimulada


class Integracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c,cls.t,cls.m,cls.s=simular(cd_real=.98,ca_real=.98)

    def test_carrera_completa(self):
        self.assertEqual(self.c.estado,'FIN')
        self.assertEqual(len(self.c.vueltas),4)
        self.assertEqual(len(self.c.pits),16)
        self.assertLess(self.t,720)
        self.assertIsNone(self.c.pieza)
        self.assertTrue(all(p['tiempo']<10 for p in self.c.pits))
        self.assertTrue(all(len(v['sectores'])==4 for v in self.c.vueltas))

    def test_piezas_y_orden(self):
        self.assertEqual([p['estacion'] for p in self.c.pits],[1,2,3,4]*4)
        self.assertEqual([p['pieza'] for p in self.c.pits],['A','B','C',None]*4)
        self.assertTrue(all(math.hypot(*p['despues'][:2])<=.04 and abs(p['despues'][2])<=math.radians(6) for p in self.c.pits))

    def test_recalibracion_y_reintentos(self):
        self.assertNotEqual(self.c.cd,1)
        self.assertTrue(any(p['reintentos']>0 for p in self.c.pits))
        self.assertTrue(all(p['reintentos']<=2 for p in self.c.pits))

    def test_perdida_enlace(self):
        c,t,m,s=simular(falla_en=10)
        self.assertEqual(c.estado,'FALLA')
        self.assertEqual(t,10)
        self.assertEqual(s[-1][-3:-1],(0.,0.))
        self.assertEqual(len(c.vueltas),0)

    def test_bandera_roja(self):
        c=Carrera(); c.iniciar(0,1000,**SEGURO)
        o=c.actualizar(.1,1000.1,(0,0,0),**(SEGURO|{'bandera_roja':True}))
        self.assertEqual((c.estado,o.v,o.w),('FALLA',0,0))

    def test_sin_turno(self):
        c=Carrera()
        self.assertFalse(c.iniciar(0,1000,**(SEGURO|{'autorizado':False})))
        self.assertEqual(c.estado,'ESPERA')

    def test_error_grande(self):
        c,t,m,s=simular(cd_real=.95,ca_real=.95)
        self.assertEqual(c.estado,'FALLA')
        self.assertEqual(c.motivo,'Dos reintentos agotados')

    def test_estacion_sin_turno(self):
        e=EstacionSimulada(1)
        m=dict(v=1,dock=1,equipo=2,pose=dict(dx=0,dy=0,dth=0),pieza_trae=None)
        self.assertIsNone(e.atender(m,3,100))
        self.assertIsNone(e.atender(m,2,100,roja=True))
        self.assertEqual(e.brazo.acciones,[])
        self.assertEqual(e.atender(m,2,100)['pieza_dejo'],'A')

    def test_pose_frontal(self):
        p=pose_dock(dict(x=0,z=.30,dth=0),0,0)
        self.assertAlmostEqual(p[0],-.02)
        self.assertEqual(p[1:],(0,0))

    def test_ejecutor_y_planificador(self):
        g,l=planificar_tramo(.4,.4,-math.pi/2,2.4,.4)
        self.assertAlmostEqual(g,math.pi/2)
        self.assertAlmostEqual(l,2)
        w,tg,v,tr=calcular_movimiento(g,l,.9,.8)
        self.assertAlmostEqual(tg,math.pi/.8)
        self.assertAlmostEqual(tr,20/.9)
        e=EjecutorTramo(); e.iniciar(g,l)
        self.assertEqual(e.actualizar(0),(0,.5))
        self.assertEqual(e.actualizar(4),(0,0))
        self.assertEqual(e.actualizar(5),(.1,0))
        e.cancelar(); self.assertEqual(e.actualizar(6),(0,0))

    def test_contrato_original(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc-race'))
        try:
            from contrato.modelos import SolicitudMsg, ResultadoMsg, EventoMsg, VueltaMsg
        except ImportError as e:
            self.skipTest('Instalar dependencias PC-Race: '+str(e))
        modelos={'solicitud':SolicitudMsg,'resultado':ResultadoMsg,'evento':EventoMsg,'vuelta':VueltaMsg}
        for _,topico,m in self.m:
            modelos[topico.rsplit('/',1)[1]].model_validate(m)

if __name__=='__main__': unittest.main()
