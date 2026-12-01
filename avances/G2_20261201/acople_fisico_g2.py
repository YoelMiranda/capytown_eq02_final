import cv2
import math
import time
import rclpy

from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import QoSProfile, ReliabilityPolicy
from nav_msgs.msg import Odometry

from acople_visual_real import medir_dock
from pid_acople import PIDAcople
from puente_motores import PuenteMotores


class AcopleG2(Node):

    def __init__(self):
        super().__init__("acople_fisico_g2")
        self.pose = None
        self.t_odom = 0.

        self.sub = self.create_subscription(
            Odometry, "/odom_raw", self.recibir,
            QoSProfile(
                depth=1,
                reliability=ReliabilityPolicy.BEST_EFFORT
            )
        )

    def recibir(self, msg):
        p = msg.pose.pose.position

        if math.isfinite(p.x) and math.isfinite(p.y):
            self.pose = (p.x, p.y)
            self.t_odom = time.monotonic()


def main():

    print("ACOPLE FISICO G2 - ESTACION 4")
    print("ENSAYO LOCAL SUPERVISADO")
    print("Velocidad maxima: 0.02 m/s")
    print("Limite odometrico: 0.10 m")
    print("Tiempo maximo: 5 segundos")

    if input("Escribe AUTORIZADO: ") != "AUTORIZADO":
        return

    rclpy.init(
        signal_handler_options=SignalHandlerOptions.NO
    )

    nodo = None
    motor = None
    cam = None
    pid = PIDAcople()

    seguridad = dict(
        autorizado=True,
        enlace=True,
        bandera_roja=False
    )

    try:
        nodo = AcopleG2()

        cam = cv2.VideoCapture(0)
        cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not cam.isOpened():
            raise RuntimeError("SIN CAMARA")

        inicio = time.monotonic()

        while time.monotonic()-inicio < 3:
            rclpy.spin_once(nodo, timeout_sec=.02)
            cam.read()

        if nodo.pose is None:
            raise RuntimeError("SIN ODOMETRIA")

        if nodo.count_publishers("/cmd_vel") != 0:
            raise RuntimeError("OTRO CONTROLADOR ACTIVO")

        if nodo.count_subscribers("/cmd_vel") != 1:
            raise RuntimeError("MOTOR NO DISPONIBLE")

        motor = PuenteMotores(nodo)

        inicio = time.monotonic()

        while time.monotonic()-inicio < 3:
            rclpy.spin_once(nodo, timeout_sec=.02)
            cam.read()

            if (motor.pub.get_subscription_count() == 1
                    and nodo.count_publishers("/cmd_vel") == 1):
                break
        else:
            raise RuntimeError("SIN ENLACE MOTOR")

        for n in (3, 2, 1):
            print("Inicio en", n, flush=True)
            fin = time.monotonic()+1

            while time.monotonic() < fin:
                rclpy.spin_once(nodo, timeout_sec=.02)
                cam.read()

        captura = time.monotonic()
        ok, frame = cam.read()

        if not ok:
            raise RuntimeError("SIN IMAGEN")

        pose = medir_dock(frame, 4, .077, 0., 0.)

        if (pose is None
                or not all(map(math.isfinite, pose))
                or time.monotonic()-captura > .25):
            raise RuntimeError("POSE NO VALIDA")

        dx, dy, ang = pose

        print(
            f"POSE INICIAL: DX={dx*100:.2f}cm "
            f"DY={dy*100:.2f}cm "
            f"ANG={math.degrees(ang):.2f}",
            flush=True
        )

        if not (-.14 <= dx <= -.06
                and abs(dy) <= .02
                and abs(ang) <= math.radians(5)):
            raise RuntimeError(
                "COLOCA EL ROBOT CENTRADO FRENTE AL TAG"
            )

        if time.monotonic()-nodo.t_odom > .25:
            raise RuntimeError("ODOMETRIA VENCIDA")

        anterior = nodo.pose
        recorrido = 0.

        if not motor.habilitar(**seguridad):
            raise RuntimeError("MOTOR BLOQUEADO")

        inicio = time.monotonic()

        while time.monotonic()-inicio < 5:

            rclpy.spin_once(nodo, timeout_sec=.01)

            if time.monotonic()-nodo.t_odom > .25:
                print("PARADA: SIN ODOMETRIA")
                break

            recorrido += math.hypot(
                nodo.pose[0]-anterior[0],
                nodo.pose[1]-anterior[1]
            )

            anterior = nodo.pose

            if recorrido >= .10:
                print("PARADA: LIMITE ODOMETRICO")
                break

            captura = time.monotonic()
            ok, frame = cam.read()

            if not ok:
                print("PARADA: SIN IMAGEN")
                break

            pose = medir_dock(frame, 4, .077, 0., 0.)
            ahora = time.monotonic()

            if (pose is None
                    or not all(map(math.isfinite, pose))
                    or ahora-captura > .25
                    or ahora-nodo.t_odom > .25
                    or ahora-inicio >= 5):
                print("PARADA: POSE O TIEMPO INVALIDO")
                break

            dx, dy, ang = pose
            error = math.hypot(dx, dy)

            if error <= .04 and abs(ang) <= math.radians(6):
                print("OBJETIVO VISUAL ALCANZADO")
                break

            if (error > .18
                    or abs(ang) > math.radians(10)
                    or abs(dy) > .04
                    or dx >= 0):
                print("PARADA: FUERA DE ZONA SEGURA")
                break

            v, w = pid.calcular(pose, ahora)

            v = max(0., min(.02, v))
            w = max(-.10, min(.10, w))

            if not motor.enviar(v, w, **seguridad):
                print("PARADA: MOTOR BLOQUEADO")
                break

            print(
                f"DX={dx*100:.2f}cm | "
                f"DY={dy*100:.2f}cm | "
                f"V={v:.3f} W={w:.3f} | "
                f"RECORRIDO={recorrido*100:.2f}cm",
                flush=True
            )

        print("APROXIMACION FINALIZADA")

    except KeyboardInterrupt:
        print("CANCELACION MANUAL")

    finally:
        try:
            if motor is not None:
                motor.detener()
                time.sleep(.5)
                motor.cerrar()
        finally:
            if cam is not None:
                cam.release()

            if nodo is not None:
                nodo.destroy_node()

            if rclpy.ok():
                rclpy.shutdown()

        print("FIN: COMPROBAR PARADA FISICA")


if __name__ == "__main__":
    main()
