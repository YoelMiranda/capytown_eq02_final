import time
import math
import rclpy
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import Twist
from carrito.carrera import Carrera
from carrito.control_odometria.ejecutor_tramo import EjecutorTramo

carrera = Carrera.desde_calibracion()
cd, ca = carrera.cd, carrera.ca

print("Calibracion cargada:", cd, ca)

rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
node = rclpy.create_node("cuadrado_granprix")
pub = node.create_publisher(Twist, "/cmd_vel", 10)

ejecutor = EjecutorTramo()
activo = False

def verificar():
    if pub.get_subscription_count() == 0:
        raise RuntimeError("Conexion perdida")

    if node.count_publishers("/cmd_vel") > 1:
        raise RuntimeError("Otro controlador activo")

def movimiento(giro, distancia):
    ejecutor.iniciar(giro, distancia, cd, ca)
    limite = time.monotonic() + ejecutor.t_giro + ejecutor.t_recta + 2

    while ejecutor.estado != "FIN":
        verificar()

        if time.monotonic() >= limite:
            raise RuntimeError("Tiempo de seguridad agotado")

        v, w = ejecutor.actualizar(time.monotonic())

        cmd = Twist()
        cmd.linear.x = v
        cmd.angular.z = w
        pub.publish(cmd)
        time.sleep(0.05)

    for _ in range(10):
        verificar()
        pub.publish(Twist())
        time.sleep(0.05)

try:
    limite = time.monotonic() + 10

    while pub.get_subscription_count() == 0:
        if time.monotonic() >= limite:
            raise RuntimeError("No hay receptor")
        rclpy.spin_once(node, timeout_sec=0.1)

    verificar()
    activo = True

    for lado in range(1, 5):
        print("Lado", lado, "- Recta de 2 metros")
        movimiento(0.0, 2.0)

        print("Lado", lado, "- Giro de 90 grados")
        movimiento(math.pi/2, 0.0)

    print("Secuencia del cuadrado completada")

finally:
    ejecutor.cancelar()

    if activo:
        for _ in range(20):
            pub.publish(Twist())
            time.sleep(0.05)

    print("Programa finalizado")
    node.destroy_node()
    rclpy.shutdown()
