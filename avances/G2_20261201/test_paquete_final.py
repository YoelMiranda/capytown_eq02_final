import unittest, tempfile, os, json, csv, math, time, sys, types, threading
from pathlib import Path
from unittest.mock import Mock, patch
from carrito.carrera import Carrera,Orden
from carrito.simulacion import simular
from ciclo_oficial import CicloOficial
from configuracion_real import cargar,huella,CAMPOS
from evidencia_real import Evidencia
from reloj_oficial import sello,leer_sello

class Paquete(unittest.TestCase):
    def test_config_bloqueada(self):
        with self.assertRaises(ValueError):cargar('configuracion_oficial.example.json',2,.06)
    def test_config_hash(self):
        d=dict(equipo=2,tamano_tag_m=.06,camara_x_m=0.,camara_y_m=0.,calibracion_camara_sha256=huella('calibracion_camara.json'),calibracion_motores_sha256=huella('calibracion_roscar5.json'),verificaciones={k:True for k in CAMPOS})
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'test.json';p.write_text(json.dumps(d)); self.assertEqual(cargar(p,2,.06),d)
            d['calibracion_camara_sha256']='incorrecta';p.write_text(json.dumps(d))
            with self.assertRaises(ValueError):cargar(p,2,.06)
    def test_inicio_explicito(self):
        c,m,b=Mock(),Mock(),Mock();c.estop=False;c.odom_disponible.return_value=True;b.seguridad.return_value=dict(autorizado=True,enlace=True,bandera_roja=False)
        ciclo=CicloOficial(c,b,m,threading.Event(),lambda:True,lambda:False)
        ciclo.actualizar();m.habilitar.assert_not_called();c.iniciar_carrera.assert_not_called()
    def test_csv_carrera_simulada(self):
        cwd=os.getcwd()
        with tempfile.TemporaryDirectory() as t:
            os.chdir(t)
            try:
                ev=Evidencia('SIMULACION');c,*_=simular(cd_real=.98,ca_real=.98);ev.progreso(c);ev.progreso(c);ev.cerrar()
                for n,cantidad in [('vueltas',4),('pits',16)]:
                    with (ev.ruta/(n+'.csv')).open() as f: self.assertEqual(len(list(csv.DictReader(f))),cantidad)
                self.assertIsNone(ev.error);self.assertEqual(ev.perdidos,0)
            finally:os.chdir(cwd)
    def test_sello_ntp(self):
        self.assertAlmostEqual(leer_sello(sello(1795700000.12345)),1795700000.12345,places=5)
    def test_pnp_distorsion_y_signos(self):
        import cv2,numpy as np
        from pose_pnp import estimar_pose
        datos=json.loads(Path('calibracion_camara.json').read_text());K=np.array(datos['matriz']);dist=np.array(datos['distorsion']);s=.014
        obj=np.array([[-s,s,0],[s,s,0],[s,-s,0],[-s,-s,0]],float)
        for z in (.12,.20,.28):
            for ang in (0,10,-15):
                r=np.array([0.,math.radians(ang),0.]);t=np.array([.003,0.,z]);im,_=cv2.projectPoints(obj,r,t,K,dist)
                p=estimar_pose(im,K,dist,.028);self.assertIsNotNone(p);self.assertAlmostEqual(p['z'],z,places=4);self.assertAlmostEqual(p['dth'],ang,places=3)
    def test_mqtt_intercambio_y_bandera(self):
        from collections import deque
        from types import SimpleNamespace
        from estacion.app_equipo.estacion_simulada import EstacionSimulada
        try:from puente_mqtt import PuenteMQTT
        except ModuleNotFoundError:
            # Solo para tests de lógica: no se instala ni simula un broker real.
            paho=types.ModuleType('paho');mm=types.ModuleType('paho.mqtt');cli=types.ModuleType('paho.mqtt.client');mm.client=cli;paho.mqtt=mm
            with patch.dict(sys.modules,{'paho':paho,'paho.mqtt':mm,'paho.mqtt.client':cli}):from puente_mqtt import PuenteMQTT
        p=PuenteMQTT.__new__(PuenteMQTT);p.equipo=2;p.raiz='granprix/eq02';p.resultados=deque();p.estaciones={};p.tanda=None;p.fase=None;p.turno=False;p.tanda_turno=None;p.bandera='roja';p.conectado=True;p.ultimo_ack=time.monotonic();p.ultimo_ts={}
        def rx(t,ret=False,**kw):p.al_recibir(None,None,SimpleNamespace(topic=t,retain=ret,payload=json.dumps(dict(v=1,ts=time.time(),**kw)).encode()))
        rx('granprix/carrera/estado',tanda='T1',fase='carrera');rx(p.raiz+'/turno',autorizado=True,tanda='T1');rx('granprix/carrera/bandera',ret=True,bandera='verde');self.assertTrue(p.seguridad()['bandera_roja']);rx('granprix/carrera/bandera',bandera='verde');self.assertFalse(p.seguridad()['bandera_roja'])
        c=Carrera(2);c.iniciar(time.monotonic(),time.time(),**p.seguridad());t=time.monotonic();o=c.actualizar(t,time.time(),(0,0,0),(0,0,0),t,**p.seguridad());sol=o.mensajes[0][1];res=EstacionSimulada(1).atender(sol,2,time.time());p.al_recibir(None,None,SimpleNamespace(topic='granprix/estacion/1/resultado',payload=json.dumps(res).encode(),retain=False));self.assertEqual(p.entregar_resultados(c),1);self.assertEqual(c.pit.estado,'MEDICION_FINAL');rx('granprix/carrera/bandera',bandera='roja');self.assertTrue(p.seguridad()['bandera_roja'])
    def test_watchdog(self):
        try:from puente_motores import PuenteMotores
        except ModuleNotFoundError:
            g=types.ModuleType('geometry_msgs');m=types.ModuleType('geometry_msgs.msg')
            class Twist:
                def __init__(self):self.linear=types.SimpleNamespace(x=0.);self.angular=types.SimpleNamespace(z=0.)
            m.Twist=Twist;g.msg=m
            with patch.dict(sys.modules,{'geometry_msgs':g,'geometry_msgs.msg':m}):from puente_motores import PuenteMotores
        n=Mock();n.count_publishers.return_value=1;pub=n.create_publisher.return_value;pub.get_subscription_count.return_value=1;evento=threading.Event()
        pub.publish.side_effect=lambda x:evento.set() if x.linear.x==0 and x.angular.z==0 else None
        m=PuenteMotores(n);seg=dict(autorizado=True,enlace=True,bandera_roja=False)
        try:
            self.assertTrue(m.habilitar(**seg));self.assertTrue(m.enviar(.05,0,**seg));self.assertTrue(evento.wait(1));self.assertFalse(m.habilitado);self.assertFalse(m.habilitar(**seg))
        finally:m.cerrar()
    def test_web_local_y_clave(self):
        import tablero_real as w
        from urllib.request import urlopen,Request
        from urllib.error import HTTPError
        w.emergencia.clear();w.actualizar_datos(puede_iniciar=False,estop=False,video_permitido=False)
        s=w.iniciar_tablero(0,True);base=f'http://127.0.0.1:{s.server_port}'
        try:
            with self.assertRaises(HTTPError) as e:urlopen(Request(base+'/estop',data=b'',method='POST'))
            self.assertEqual(e.exception.code,403)
            with self.assertRaises(HTTPError) as e:urlopen(Request(base+'/iniciar',data=b'',headers={'X-Granprix-Clave':w.clave},method='POST'))
            self.assertEqual(e.exception.code,409)
            with urlopen(Request(base+'/estop',data=b'',headers={'X-Granprix-Clave':w.clave},method='POST')) as r:self.assertTrue(json.load(r)['estop'])
            self.assertTrue(w.emergencia.is_set())
        finally:s.shutdown();s.server_close();w.emergencia.clear();w.clave=None

if __name__=='__main__':unittest.main(verbosity=2)
