"""Supervisor por defecto. Solo --oficial con precondiciones comprobadas crea /cmd_vel."""
import argparse, os, time, math, getpass, json, queue
from pathlib import Path
from carrito.carrera import Orden
from carrito.control_odometria.reset_pose import componer
from ciclo_oficial import CicloOficial
from configuracion_real import cargar
from reloj_oficial import RelojOficial
from evidencia_real import Evidencia, VideoEvidencia
from registro_real import RegistroCarrera
from tablero_real import iniciar_tablero, actualizar_datos, emergencia, acciones, actualizar_imagen

class MotoresEnsayo:
    def habilitar(self,**seguridad):return True
    def enviar(self,v,w,**seguridad):return math.isfinite(v) and math.isfinite(w) and abs(v)<=.20 and abs(w)<=.80
    def detener(self):pass

class MQTTEnsayo:
    def procesar(self):pass
    def seguridad(self):return dict(autorizado=True,enlace=True,bandera_roja=False)
    def entregar_resultados(self,carrera):return 0
    def publicar_orden(self,orden):return True

def estatus_estaciones(c,remotas):
    filas=[]
    for i in range(1,5):
        p=next((p for p in reversed(c.pits) if p['estacion']==i),None)
        estado=remotas.get(i,'SIN DATOS')
        if c.estado=='PIT' and c.pit.estacion==i:estado=c.pit.estado
        filas.append(dict(id=i,estado=estado,tiempo=p['tiempo'] if p else None,antes=100*math.hypot(*p['antes'][:2]) if p and p['antes'] else None,despues=100*math.hypot(*p['despues'][:2]) if p and p['despues'] else None,reintentos=p['reintentos'] if p else None))
    return filas

def argumentos():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--equipo',type=int,choices=range(1,11));p.add_argument('--tamano',type=float);p.add_argument('--id',type=int,choices=range(1,5),default=2)
    p.add_argument('--broker');p.add_argument('--usuario');p.add_argument('--ntp',default='192.168.50.10');p.add_argument('--puerto',type=int,default=8080)
    p.add_argument('--config',default='configuracion_oficial.json');p.add_argument('--ensayo-ciclo',action='store_true');p.add_argument('--oficial',action='store_true');p.add_argument('--prueba-evidencia',action='store_true',help='Graba video/bag locales sin motores');p.add_argument('--diagnostico',action='store_true',help='Supervisor con salida automática a los 12 s')
    p.add_argument('--lazo-cerrado',action='store_true',help='Control experimental G2')
    a=p.parse_args(); a.tamano=a.tamano if a.tamano is not None else (.06 if a.oficial else .028)
    if not math.isfinite(a.tamano) or a.tamano<=0:p.error('Tamano invalido')
    if a.oficial and a.lazo_cerrado:
        p.error('Control G2 pendiente de validacion fisica')
    if a.oficial:
        if a.ensayo_ciclo or a.diagnostico or a.prueba_evidencia or not a.broker or a.equipo is None:p.error('Modo oficial necesita equipo, broker y configuracion; no admite ensayo/diagnostico')
        if a.broker!='192.168.50.10' or a.ntp!='192.168.50.10':p.error('Verificar IP oficial del curso; no se permite una red simulada en modo oficial')
        try:a.cfg=cargar(a.config,a.equipo,a.tamano)
        except (ValueError,OSError,TypeError) as e:p.error(str(e))
        if os.environ.get('ROS_DOMAIN_ID','0')!=str(a.equipo) or os.environ.get('ROS_LOCALHOST_ONLY')!='1':p.error('Configurar el dominio y localhost del grafo ROS junto al agente; no se cambia automaticamente')
    else:
        a.cfg={}; a.equipo=a.equipo or 2
        if (a.ensayo_ciclo or a.prueba_evidencia) and a.broker:p.error('Ensayo sin broker real')
        if a.prueba_evidencia and a.ensayo_ciclo:p.error('Usa un modo de prueba a la vez')
    return a

def main():
    a=argumentos()
    import rclpy
    from controlador_real import ControladorReal
    from puente_motores import PuenteMotores
    from puente_mqtt import PuenteMQTT
    from rosidl_runtime_py.utilities import get_message
    from rclpy.qos import QoSProfile,ReliabilityPolicy
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu
    from std_msgs.msg import String
    modo='OFICIAL' if a.oficial else 'ENSAYO' if a.ensayo_ciclo else 'PRUEBA_EVIDENCIA' if a.prueba_evidencia else 'SUPERVISION'
    rclpy.init(); c=servidor=mqtt=motores=reloj=ev=video=registro=None
    try:
        c=ControladorReal(a.equipo,a.tamano,a.cfg.get('camara_x_m',0.),a.cfg.get('camara_y_m',0.),lazo_cerrado=a.lazo_cerrado); carrera=c.carrera
        ev=Evidencia(modo); registro=RegistroCarrera(); video=VideoEvidencia(c.vision,ev.ruta/'videos')
        servidor=iniciar_tablero(a.puerto,a.oficial); print('GRANPRIX',modo,'Tablero:',a.puerto,'Evidencia:',ev.ruta,flush=True)
        if a.broker:
            mqtt=PuenteMQTT(a.equipo,a.usuario or f'carrito{a.equipo:02d}',getpass.getpass('Clave MQTT: '));mqtt.auditar=ev.mensaje;mqtt.preparar_last_will();mqtt.conectar(a.broker)
        if a.oficial:
            reloj=RelojOficial(a.ntp); motores=PuenteMotores(c)
        # Sensor subscriptions and standard evidence topic adapters. No alias over existing publisher.
        qos=QoSProfile(depth=5,reliability=ReliabilityPolicy.BEST_EFFORT)
        bat={'v':None,'t':None,'msg':None}; imu={'v':None,'t':None}; subs=[]; pub_odom=pub_bat=pub_med=pub_cal=None
        def recibir_bat(msg):
            v=getattr(msg,'data',getattr(msg,'voltage',None)); bat.update(v=float(v) if isinstance(v,(int,float)) and math.isfinite(v) else None,t=time.monotonic(),msg=msg)
        def recibir_imu(msg):
            ac=msg.linear_acceleration; g=msg.angular_velocity; v=(ac.x,ac.y,ac.z,g.x,g.y,g.z); imu.update(v=tuple(x if math.isfinite(x) else None for x in v),t=time.monotonic())
        subs.append(c.create_subscription(Imu,'/imu',recibir_imu,qos))
        if a.oficial or a.prueba_evidencia:
            pub_med=c.create_publisher(String,'/pit/medicion',10);pub_cal=c.create_publisher(String,'/pit/calibracion',10)
        # Don't start until explicit web click and continuous three-second green countdown.
        cuenta=None; habilitar_desde=None; bag_desde=None; solicitud_inicio=False
        def permiso_inicio():return habilitar_desde is not None and time.monotonic()>=habilitar_desde
        def precondiciones():
            return ev.error is None and video.error is None and c.vision.error is None and ev.bag_vivo() and bag_desde is not None and time.monotonic()-bag_desde>=2 and registro.error is None and registro.perdidos==0 and ev.perdidos==0 and c.vision.ultimo_frame is not None
        ciclo=CicloOficial(c,mqtt,motores,emergencia,reloj.valido,permiso_inicio,precondiciones) if a.oficial else CicloOficial(c,MQTTEnsayo(),MotoresEnsayo(),emergencia,lambda:True) if a.ensayo_ciclo else None
        if a.prueba_evidencia:ev.iniciar_bag()
        orden=Orden(); t0=time.monotonic(); proxima=t0; proximo_sensor=t0; proximo_desc=t0; n_pits=0; ultimo_pit_estado=None; ultimo_odom_pub=None; ultimo_bat_pub=None
        def publicar_evento(accion):
            ev.intervencion('fisica' if accion=='declarar' else 'web','web',accion)
            if mqtt is not None and a.oficial:
                m=dict(v=1,ts=time.time(),equipo=a.equipo,tipo='intervencion',subtipo='fisica' if accion=='declarar' else 'web',declarada=True,detalle=accion)
                mqtt.publicar_orden(Orden(mensajes=((mqtt.raiz+'/evento',m),)))
        while rclpy.ok():
            rclpy.spin_once(c,timeout_sec=.015); ahora=time.monotonic()
            if mqtt is not None:mqtt.procesar()
            seguridad=mqtt.seguridad() if mqtt is not None else dict(autorizado=False,enlace=False,bandera_roja=True)
            reloj_ok=reloj.valido() if reloj else False
            condiciones=bool(a.oficial and seguridad['autorizado'] and seguridad['enlace'] and not seguridad['bandera_roja'] and reloj_ok and c.odom_disponible() and c.vision.error is None and c.vision.ultimo_frame is not None and not emergencia.is_set() and not c.estop and carrera.estado=='ESPERA' and ev.error is None and video.error is None and registro.error is None)
            while True:
                try:accion=acciones.get_nowait()
                except queue.Empty:break
                if accion=='iniciar' and condiciones and cuenta is None and not solicitud_inicio:
                    cuenta=ahora+3; solicitud_inicio=True; ev.iniciar_bag(); bag_desde=ahora
                elif accion in ('estop','reset','reiniciar','declarar'):
                    if hasattr(carrera,'inicio'):publicar_evento(accion)
                    if accion!='declarar':
                        if motores is not None:motores.detener()
                        c.activar_estop(); cuenta=None; habilitar_desde=None
            if not (ciclo and ciclo.iniciado) and solicitud_inicio and not condiciones:
                cuenta=None; habilitar_desde=None; solicitud_inicio=False
            if cuenta is not None and ahora>=cuenta and condiciones:
                habilitar_desde=ahora;cuenta=None
            if emergencia.is_set() and not c.estop:
                if motores is not None:motores.detener()
                c.activar_estop()
            if a.oficial and ciclo.iniciado and (not reloj_ok or not precondiciones() or not seguridad['enlace'] or seguridad['bandera_roja'] or not seguridad['autorizado']):
                orden=ciclo.cancelar('Seguridad o evidencia perdida') if not ciclo.terminado else Orden()
            elif ciclo is not None:orden=ciclo.actualizar()
            c.tf.publicar()
            registro.guardar_eventos(carrera,orden);ev.progreso(carrera)
            # Read asynchronous frame without a second camera read. Always retain video frames while navigating.
            pose,t_pose=c.vision.leer(a.id if ciclo is None or carrera.estado=='ESPERA' else carrera.dock_esperado if carrera.estado=='PIT' else None)
            if a.oficial and pub_med is not None and pose is not None and carrera.estado=='PIT' and ahora>=proximo_sensor:
                msg=String();msg.data=json.dumps(dict(ts=time.time(),estacion=carrera.dock_esperado,dx=pose[0],dy=pose[1],dth=math.degrees(pose[2])));pub_med.publish(msg)
            if pub_cal is not None and len(carrera.pits)>n_pits:
                msg=String();msg.data=json.dumps(dict(ts=time.time(),**carrera.pits[-1]));pub_cal.publish(msg);n_pits=len(carrera.pits)
            if ahora>=proximo_desc:
                tipos=dict(c.get_topic_names_and_types());proximo_desc=ahora+1
                if not bat.get('sub'):
                    for topic in ('/battery','/battery_state'):
                        if len(tipos.get(topic,[]))==1:
                            subs.append(c.create_subscription(get_message(tipos[topic][0]),topic,recibir_bat,qos));bat['sub']=topic;break
                if (a.oficial or a.prueba_evidencia) and pub_odom is None and c.count_publishers('/odom')==0:pub_odom=c.create_publisher(Odometry,'/odom',10)
                if (a.oficial or a.prueba_evidencia) and pub_bat is None and '/battery_state' not in tipos:
                    # Source /battery has unknown units. Do not fabricate BatteryState voltage.
                    pub_bat=False
            if pub_odom is not None and c.msg_odom is not None and c.t_odom!=ultimo_odom_pub and c.odom_disponible():
                pub_odom.publish(c.msg_odom);ultimo_odom_pub=c.t_odom
            crono=max(0,(carrera.ultimo_t if carrera.estado in ('FIN','FALLA') and hasattr(carrera,'ultimo_t') else ahora)-carrera.inicio) if hasattr(carrera,'inicio') else 0.
            grabar=a.prueba_evidencia or (a.oficial and hasattr(carrera,'inicio') and carrera.estado not in ('FIN','FALLA'))
            mostrar=not a.broker or (a.oficial and seguridad['autorizado'] and seguridad['enlace'])
            video.actualizar(carrera.vuelta,ahora-t0 if a.prueba_evidencia else crono,grabar,mostrar)
            if ahora>=proximo_sensor:
                proximo_sensor+=.1
                if proximo_sensor<=ahora:proximo_sensor=ahora+.1
                od=c.odom if c.odom_disponible() else None; im=imu['v'] if imu['t'] is not None and ahora-imu['t']<=.25 else None
                b=bat['v'] if bat['t'] is not None and ahora-bat['t']<=2 else None
                ev.fila('sensores',t=time.time(),x=od[0] if od else None,y=od[1] if od else None,theta=od[2] if od else None,v=c.velocidad_medida if od else None,omega=c.omega_medida if od else None,bateria=b,edad_odom_s=ahora-c.t_odom if c.t_odom is not None else None,edad_imu_s=ahora-imu['t'] if imu['t'] is not None else None,**dict(zip(('ax','ay','az','gx','gy','gz'),im or (None,)*6)))
            if ahora>=proxima:
                proxima=ahora+.4; imagen=video.imagen() if mostrar else None; actualizar_imagen(imagen)
                filas=[dict(numero=v['numero'],sectores=v['sectores'],total=v['t_fin']-v['t_inicio']) for v in carrera.vueltas]; tiempos=[v['total'] for v in filas]
                if carrera.estado!='FIN' and carrera.sectores:filas.append(dict(numero=carrera.vuelta,sectores=carrera.sectores[:],total=None))
                global_pose=None
                if c.tf.map_odom is not None and c.odom_disponible():
                    x,y,th=componer(c.tf.map_odom,c.odom);global_pose=dict(x=x,y=y,theta=th)
                if mqtt is not None:mqtt.publicar_telemetria(global_pose,bat['v'],c.velocidad_medida if c.odom_disponible() else None,omega=c.omega_medida if c.odom_disponible() else None,vuelta=carrera.vuelta,estado=carrera.estado,pieza=carrera.pieza,cd=carrera.cd,ca=carrera.ca)
                bandera='CUADROS' if carrera.estado=='FIN' else 'ROJA' if c.estop or carrera.estado=='FALLA' or seguridad['bandera_roja'] else 'AMARILLA' if carrera.estado=='PIT' and carrera.pit.supervisor.reintentos else 'VERDE'
                actualizar_datos(modo=modo,estado=carrera.estado,vuelta=carrera.vuelta,vueltas_completadas=len(carrera.vueltas),cronometro=crono,tabla_vueltas=filas,tiempos_sectores_s=carrera.sectores[:],ultima_vuelta=tiempos[-1] if tiempos else None,mejor_vuelta=min(tiempos) if tiempos else None,delta=tiempos[-1]-min(tiempos) if tiempos else None,estaciones=estatus_estaciones(carrera,mqtt.estaciones if mqtt else {}),estado_pit=carrera.pit.estado,pieza=carrera.pieza,cd=carrera.cd,ca=carrera.ca,v=c.velocidad_medida if c.odom_disponible() else None,omega=c.omega_medida if c.odom_disponible() else None,odom=c.odom,bateria=bat['v'],pose_tag=pose,video_permitido=mostrar,video_disponible=imagen is not None,mqtt=seguridad['enlace'],autorizado=seguridad['autorizado'],bandera_roja=seguridad['bandera_roja'],bandera=bandera,estop=c.estop,motores_activos=bool(motores and motores.habilitado),puede_iniciar=bool(condiciones and not solicitud_inicio),cuenta_regresiva=math.ceil(max(0,cuenta-ahora)) if cuenta else None,reloj_ok=reloj_ok,latencia_ms=mqtt.latencia_ms if mqtt else None,intervenciones=len(ev.intervenciones),bitacora=ev.intervenciones[-20:],motivo_fallo=carrera.motivo,aviso=('Reset/reinicio: detención y recuperación supervisada; no reinicio automático' if c.estop else ''),velocidad_lineal_calculada=orden.v,velocidad_angular_calculada=orden.w)
                registro.guardar(estado=carrera.estado,vuelta=carrera.vuelta,odom=c.odom,pose_tag=pose,cd=carrera.cd,ca=carrera.ca,v_calculada=orden.v,w_calculada=orden.w,estop=c.estop)
            if (a.diagnostico or a.prueba_evidencia) and ahora-t0>=12:
                print('DIAGNOSTICO',json.dumps(dict(odom=c.odom_disponible(),camara=c.vision.ultimo_frame is not None,error_camara=c.vision.error,bateria=bat['v'],imu=imu['v'] is not None,pose_tag=pose,evidencia=str(ev.ruta))),flush=True);break
    except KeyboardInterrupt:print('Programa detenido')
    finally:
        if motores is not None:motores.cerrar()
        if video is not None:video.cerrar()
        if ev is not None and video is not None and video.error:print('Error video:',video.error)
        if mqtt is not None:mqtt.cerrar()
        if reloj is not None:reloj.cerrar()
        if servidor is not None:servidor.shutdown();servidor.server_close()
        if registro is not None:registro.cerrar(); print('Registro:',registro.ruta,'perdidos:',registro.perdidos,'error:',registro.error)
        if ev is not None:ev.cerrar();print('Evidencia:',ev.ruta)
        if c is not None:c.cerrar()
        if rclpy.ok():rclpy.shutdown()

if __name__=='__main__':main()
