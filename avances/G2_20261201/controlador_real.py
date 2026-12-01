import math
import time
import rclpy

from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from nav_msgs.msg import Odometry

from carrito.carrera import Carrera, Orden
from vision_asincrona import VisionAsincrona as VisionPit
from puente_tf import PuenteTF
from tf2_ros import Buffer, TransformListener, TransformException
from rclpy.time import Time


class ControladorReal(Node):

    def __init__(self, equipo, tamano_tag=0.06, camara_x=0., camara_y=0., lazo_cerrado=False):
        super().__init__("granprix_real")

        self.carrera = Carrera.desde_calibracion(equipo, lazo_cerrado=lazo_cerrado)
        self.vision = VisionPit(tamano_tag=tamano_tag, camara_x=camara_x, camara_y=camara_y)

        self.tf = PuenteTF(self)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(
            self.tf_buffer, self, spin_thread=False
        )
        self.reset_tf_pendiente = None
        self.estop = False
        self.velocidad_medida = None
        self.omega_medida = None
        self.msg_odom = None
        self.odom = None
        self.t_odom = None

        qos = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.BEST_EFFORT
        )

        self.sub = self.create_subscription(
            Odometry,
            "/odom_raw",
            self.recibir_odom,
            qos
        )

    def recibir_odom(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation

        theta = math.atan2(
            2*(q.w*q.z + q.x*q.y),
            1-2*(q.y*q.y + q.z*q.z)
        )

        pose = (p.x, p.y, theta)

        if all(math.isfinite(x) for x in pose):
            velocidad = msg.twist.twist.linear.x
            self.velocidad_medida = (
                velocidad if math.isfinite(velocidad) else None
            )
            self.omega_medida = msg.twist.twist.angular.z if math.isfinite(msg.twist.twist.angular.z) else None
            self.msg_odom = msg
            self.odom = pose
            self.t_odom = time.monotonic()

    def odom_disponible(self):
        return (
            self.odom is not None
            and self.t_odom is not None
            and 0 <= time.monotonic()-self.t_odom <= 0.25
        )

    def activar_estop(self):
        self.estop = True
        return self.carrera.cancelar("Parada de emergencia")

    def iniciar_carrera(self, autorizado, enlace, bandera_roja):

        if self.estop or not self.odom_disponible():
            return False

        return self.carrera.iniciar(
            time.monotonic(),
            time.time(),
            autorizado=autorizado,
            enlace=enlace,
            bandera_roja=bandera_roja
        )

    def ciclo(self, autorizado, enlace, bandera_roja):

        if self.estop:
            return Orden()

        if self.carrera.estado in ("ESPERA", "FIN", "FALLA"):
            return Orden()

        if not self.odom_disponible():
            return self.carrera.cancelar("Odometria perdida")

        if not autorizado or not enlace or bandera_roja:
            return self.carrera.cancelar("Seguridad")

        pose, t_pose = None, None

        if self.carrera.estado == "PIT":
            pose, t_pose = self.vision.leer(
                self.carrera.dock_esperado
            )

        if not self.odom_disponible():
            return self.carrera.cancelar("Odometria vencida")

        return self.carrera.actualizar(
            time.monotonic(),
            time.time(),
            self.odom,
            pose,
            t_pose,
            reset_real=self.confirmar_reset,
            t_odom=self.t_odom,
            autorizado=autorizado,
            enlace=enlace,
            bandera_roja=bandera_roja
        )

    def confirmar_reset(self, transformacion):
        objetivo = tuple(transformacion)

        if self.reset_tf_pendiente is None:
            sello = self.get_clock().now().nanoseconds

            if not self.tf.resetear(objetivo):
                return False

            self.reset_tf_pendiente = (
                objetivo, time.monotonic(), sello
            )
            return None

        esperado, inicio, sello = self.reset_tf_pendiente

        if esperado != objetivo:
            return False

        if time.monotonic() - inicio > 1.0:
            return False

        try:
            tf = self.tf_buffer.lookup_transform(
                "map", "odom_frame", Time()
            )

            p = tf.transform.translation
            q = tf.transform.rotation

            theta = math.atan2(
                2*(q.w*q.z + q.x*q.y),
                1-2*(q.y*q.y + q.z*q.z)
            )

            error = theta - objetivo[2]
            error = math.atan2(
                math.sin(error), math.cos(error)
            )

            recibido = (
                tf.header.stamp.sec * 1000000000
                + tf.header.stamp.nanosec
            )

            if (
                recibido >= sello
                and abs(p.x-objetivo[0]) < 0.0001
                and abs(p.y-objetivo[1]) < 0.0001
                and abs(error) < 0.0001
            ):
                self.reset_tf_pendiente = None
                return True

        except TransformException:
            pass

        self.tf.publicar()
        return None

    def cerrar(self):
        self.vision.cerrar()
        self.destroy_node()
