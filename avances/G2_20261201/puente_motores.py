import math
import time
import threading

from geometry_msgs.msg import Twist


class PuenteMotores:

    def __init__(self, nodo):
        self.nodo = nodo
        self.pub = nodo.create_publisher(
            Twist, "/cmd_vel", 10
        )

        self.bloqueo = threading.Lock()
        self.fin = threading.Event()

        self.habilitado = False
        self.emergencia = False
        self.ultimo = 0.0

        self.hilo = threading.Thread(
            target=self.watchdog,
            daemon=True
        )
        self.hilo.start()

    def habilitar(self, autorizado, enlace, bandera_roja):
        with self.bloqueo:
            if (
                self.emergencia
                or not autorizado
                or not enlace
                or bandera_roja
                or self.pub.get_subscription_count() != 1
                or self.nodo.count_publishers("/cmd_vel") != 1
            ):
                return False

            self.habilitado = True
            self.ultimo = time.monotonic()
            return True

    def enviar(self, v, w, autorizado, enlace, bandera_roja):
        with self.bloqueo:
            if not self.habilitado:
                return False

            if (
                self.pub.get_subscription_count() != 1
                or self.nodo.count_publishers("/cmd_vel") != 1
                or not autorizado
                or not enlace
                or bandera_roja
                or not math.isfinite(v)
                or not math.isfinite(w)
                or abs(v) > 0.20
                or abs(w) > 0.80
            ):
                self._detener()
                return False

            msg = Twist()
            msg.linear.x = float(v)
            msg.angular.z = float(w)

            self.pub.publish(msg)
            self.ultimo = time.monotonic()
            return True

    def _detener(self):
        self.emergencia = True
        self.habilitado = False
        self.pub.publish(Twist())

    def detener(self):
        with self.bloqueo:
            self._detener()

    def watchdog(self):
        while not self.fin.wait(0.05):
            with self.bloqueo:
                if self.habilitado:
                    if time.monotonic() - self.ultimo > 0.25:
                        self._detener()

                elif self.emergencia:
                    self.pub.publish(Twist())

    def cerrar(self):
        self.fin.set()
        self.hilo.join()
        self.detener()
