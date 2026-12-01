import time
import rclpy
from rclpy.node import Node
from puente_motores import PuenteMotores


def main():

    print("PRUEBA FISICA G2")
    print("Velocidad: 0.04 m/s")
    print("Duracion: 1 segundo")
    print("Todas las ruedas deben estar elevadas.")
    print("Supervisor presencial obligatorio.")

    if input("Escribe RUEDAS ELEVADAS Y AUTORIZADO: ") != \
            "RUEDAS ELEVADAS Y AUTORIZADO":
        return

    rclpy.init()
    nodo = None
    motores = None

    # Permiso local exclusivo para ensayo en banco,
    # no representa autorizacion oficial MQTT.
    seguridad = dict(
        autorizado=True,
        enlace=True,
        bandera_roja=False
    )

    try:
        nodo = Node("prueba_fisica_g2")

        inicio = time.monotonic()

        while time.monotonic()-inicio < 2:
            rclpy.spin_once(nodo, timeout_sec=.05)

        if nodo.count_publishers("/cmd_vel") != 0:
            raise RuntimeError("Otro controlador activo")

        if nodo.count_subscribers("/cmd_vel") != 1:
            raise RuntimeError("Suscriptor motor inesperado")

        motores = PuenteMotores(nodo)

        inicio = time.monotonic()

        while time.monotonic()-inicio < 3:
            rclpy.spin_once(nodo, timeout_sec=.05)

            if (motores.pub.get_subscription_count() == 1
                    and nodo.count_publishers("/cmd_vel") == 1):
                break
        else:
            raise RuntimeError("Motor no disponible")

        for n in (3, 2, 1):
            print("Inicio en", n, flush=True)
            time.sleep(1)

        if not motores.habilitar(**seguridad):
            raise RuntimeError("Motor no habilitado")

        inicio = time.monotonic()

        while time.monotonic()-inicio < 1:

            if not motores.enviar(.04, 0., **seguridad):
                raise RuntimeError("Orden rechazada")

            rclpy.spin_once(nodo, timeout_sec=.02)
            time.sleep(.03)

        print("PULSO COMPLETADO")

    except KeyboardInterrupt:
        print("PRUEBA INTERRUMPIDA")

    finally:
        if motores is not None:
            motores.detener()
            time.sleep(.5)
            motores.cerrar()

        if nodo is not None:
            nodo.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

        print("FIN: VERIFICAR PARADA FISICA")


if __name__ == "__main__":
    main()
