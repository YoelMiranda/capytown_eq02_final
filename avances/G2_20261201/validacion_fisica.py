"""Pruebas locales acotadas. SIN --ejecutar no importa ROS ni publica velocidades.
No sustituye el paro físico, la comprobación del firmware ni la vigilancia humana.
"""
import argparse,math,time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('accion',choices=['recta','giro','watchdog','acople']);p.add_argument('--ejecutar',action='store_true');p.add_argument('--id',type=int,choices=range(1,5),default=2);p.add_argument('--tamano',type=float,default=.028);p.add_argument('--camara-x',type=float,default=0);p.add_argument('--camara-y',type=float,default=0)
    a=p.parse_args()
    if not a.ejecutar:
        print('SOLO PLAN: no se crean publicadores. Con --ejecutar PUEDE MOVER EL ROBOT.');return
    print('PELIGRO DE MOVIMIENTO: desconecta cualquier otro controlador; deja un operador junto a la parada fisica.')
    if a.accion=='watchdog':print('Eleva y asegura las ruedas sin contacto con el suelo antes de continuar.')
    if a.accion=='acople':print('Solo tras comprobar pose metrica, montaje y signo de giro. Sin JetCobot ni piezas.')
    if input('Escribe ZONA LIBRE Y PARADA DISPONIBLE para continuar: ')!='ZONA LIBRE Y PARADA DISPONIBLE':return
    if a.accion=='acople' and input('Escribe POSE VALIDADA si verificaste distancias y angulos: ')!='POSE VALIDADA':return
    import rclpy
    from controlador_real import ControladorReal
    from puente_motores import PuenteMotores
    from carrito.maquina_pit.acople_fino import acople_valido,corregir_acople
    rclpy.init(); c=m=None
    try:
        c=ControladorReal(2,a.tamano,a.camara_x,a.camara_y)
        inicio=time.monotonic()
        while time.monotonic()-inicio<3:
            rclpy.spin_once(c,timeout_sec=.03)
            if a.accion=='acople':c.vision.leer(a.id)
        if not c.odom_disponible() or c.count_publishers('/cmd_vel')!=0:raise RuntimeError('Odometria no disponible u otro publicador de velocidad')
        if a.accion=='acople':
            pose,_=c.vision.leer(a.id)
            if pose is None or math.hypot(*pose[:2])>.15 or abs(pose[2])>math.radians(20):raise RuntimeError('Pose inicial fuera de zona de prueba')
        m=PuenteMotores(c); inicio=time.monotonic()
        while time.monotonic()-inicio<2:
            rclpy.spin_once(c,timeout_sec=.02)
            if m.pub.get_subscription_count()==1 and c.count_publishers('/cmd_vel')==1:break
        # Prueba local aislada; no usa Race Control ni estaciones.
        seguridad=dict(autorizado=True,enlace=True,bandera_roja=False)
        if not c.odom_disponible() or not m.habilitar(**seguridad):raise RuntimeError('No se pudo habilitar prueba')
        inicio=time.monotonic(); duracion=5 if a.accion=='acople' else 1
        while time.monotonic()-inicio<duracion:
            rclpy.spin_once(c,timeout_sec=.02)
            if not c.odom_disponible():break
            if a.accion=='watchdog':
                inicio_mov = time.monotonic()

                while time.monotonic()-inicio_mov < .8:
                    rclpy.spin_once(c, timeout_sec=.02)

                    if not c.odom_disponible():
                        raise RuntimeError("Odometria perdida")

                    if not m.enviar(.10, 0., **seguridad):
                        raise RuntimeError("Orden rechazada")

                    time.sleep(.04)

                print("Ordenes de movimiento enviadas")
                time.sleep(.6)
                print("Watchdog latch:", m.emergencia)
                break
            if a.accion=='acople':
                pose,_=c.vision.leer(a.id)
                if pose is None or math.hypot(*pose[:2])>.18 or abs(pose[2])>math.radians(25):break
                if acople_valido(*pose):print('ACOPLE MEDIDO:',pose);break
                v,w=corregir_acople(*pose);v=max(-.04,min(.04,v));w=max(-.20,min(.20,w))
            else:v,w=(.05,0.) if a.accion=='recta' else (0.,.50)
            if not m.enviar(v,w,**seguridad):break
            time.sleep(.02)
    except KeyboardInterrupt:print('Parada solicitada')
    finally:
        if m is not None:m.cerrar()
        if c is not None:c.cerrar()
        if rclpy.ok():rclpy.shutdown()
        print('Fin de prueba. Verifica fisicamente que el robot este detenido.')
if __name__=='__main__':main()
