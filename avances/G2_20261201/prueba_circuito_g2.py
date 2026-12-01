import math
import time
import argparse
import rclpy
from rclpy.signals import SignalHandlerOptions

from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from nav_msgs.msg import Odometry

from puente_motores import PuenteMotores
from carrito.control_odometria.control_lazo_cerrado import (
    ControlLazoCerrado
)
from carrito.control_odometria.reset_pose import (
    componer, inversa
)


class CircuitoG2(Node):

    def __init__(self):
        super().__init__("circuito_g2")
        self.pose = None
        self.t_pose = None

        self.sub = self.create_subscription(
            Odometry,
            "/odom_raw",
            self.recibir,
            QoSProfile(
                depth=1,
                reliability=ReliabilityPolicy.BEST_EFFORT
            )
        )

    def recibir(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation

        yaw = math.atan2(
            2*(q.w*q.z + q.x*q.y),
            1-2*(q.y*q.y + q.z*q.z)
        )

        pose = (p.x, p.y, yaw)

        if all(map(math.isfinite, pose)):
            self.pose = pose
            self.t_pose = time.monotonic()

    def vigente(self):
        return (
            self.pose is not None
            and self.t_pose is not None
            and 0 <= time.monotonic()-self.t_pose <= .25
        )


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lado", type=float,
        choices=[.3, 1., 2.], default=.3
    )
    args = parser.parse_args()

    print("CIRCUITO AUTONOMO G2")
    print("Lado:", args.lado, "metros")

    if input("Escribe PISTA LIBRE Y AUTORIZADO: ") != \
            "PISTA LIBRE Y AUTORIZADO":
        return

    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    nodo = None
    motor = None

    # Permiso local de ensayo supervisado.
    # No corresponde al modo oficial.
    seguridad = dict(
        autorizado=True,
        enlace=True,
        bandera_roja=False
    )

    try:
        nodo = CircuitoG2()

        inicio = time.monotonic()

        while time.monotonic()-inicio < 3:
            rclpy.spin_once(nodo, timeout_sec=.03)

        if not nodo.vigente():
            raise RuntimeError("Sin odometria")

        if nodo.count_publishers("/cmd_vel") != 0:
            raise RuntimeError("Otro controlador activo")

        if nodo.count_subscribers("/cmd_vel") != 1:
            raise RuntimeError("Suscriptor inesperado")

        motor = PuenteMotores(nodo)

        inicio = time.monotonic()

        while time.monotonic()-inicio < 3:
            rclpy.spin_once(nodo, timeout_sec=.03)

            if (motor.pub.get_subscription_count() == 1
                    and nodo.count_publishers("/cmd_vel") == 1):
                break
        else:
            raise RuntimeError("Motor no disponible")

        for n in (3,2,1):
            print("Inicio en", n, flush=True)
            fin = time.monotonic()+1
            while time.monotonic() < fin:
                rclpy.spin_once(nodo, timeout_sec=.03)

        if not nodo.vigente():
            raise RuntimeError("Odometria vencida")

        origen = inversa(nodo.pose)

        if not motor.habilitar(**seguridad):
            raise RuntimeError("Motor bloqueado")

        L = args.lado

        objetivos = [
            (L,0),
            (L,L),
            (0,L),
            (0,0)
        ]

        for i, (x,y) in enumerate(objetivos,1):

            control = ControlLazoCerrado()
            control.v_max = .06
            control.w_max = .30

            control.iniciar(x,y,time.monotonic())

            print("TRAMO",i,"OBJETIVO:",x,y)

            ultimo_log = 0

            while rclpy.ok():

                rclpy.spin_once(nodo,timeout_sec=.03)
                ahora = time.monotonic()

                if not nodo.vigente():
                    raise RuntimeError("Odometria perdida")

                pose = componer(origen,nodo.pose)

                v,w = control.actualizar(
                    pose,nodo.t_pose,ahora
                )

                if control.estado in ("FALLA","CANCELADO"):
                    raise RuntimeError("Falla de navegacion")

                if not motor.enviar(v,w,**seguridad):
                    raise RuntimeError("Motor bloqueado")

                if ahora-ultimo_log >= .5:
                    print(
                        "Estado:",control.estado,
                        "X:",round(pose[0],3),
                        "Y:",round(pose[1],3),
                        "Yaw:",round(math.degrees(pose[2]),1),
                        flush=True
                    )
                    ultimo_log = ahora

                if control.estado == "FIN":
                    error = math.hypot(
                        x-pose[0],y-pose[1]
                    )

                    print(
                        "TRAMO COMPLETADO:",
                        i,
                        "ERROR ODOMETRICO:",
                        round(error*100,2),"cm"
                    )
                    break
            else:
                raise RuntimeError("ROS detenido")

        print("CUATRO TRAMOS COMPLETADOS")

    except KeyboardInterrupt:
        print("CANCELACION MANUAL")

    finally:
        if motor is not None:
            motor.detener()
            time.sleep(.5)
            motor.cerrar()

        if nodo is not None:
            nodo.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

        print("FIN: COMPROBAR PARADA FISICA")


if __name__ == "__main__":
    main()
