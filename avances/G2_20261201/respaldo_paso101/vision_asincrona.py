import time
import threading
from puente_vision_pit import VisionPit


class VisionAsincrona:

    def __init__(self, *args, **kwargs):
        self.camara = VisionPit(*args, **kwargs)
        self.bloqueo = threading.Lock()
        self.fin = threading.Event()

        self.estacion = None
        self.generacion = 0
        self.pedido = 0.0
        self.lectura = (None, None, None, 0.0)
        self.error = None

        self.hilo = threading.Thread(
            target=self.procesar,
            daemon=True
        )
        self.hilo.start()

    def procesar(self):
        try:
            while not self.fin.wait(0.01):
                with self.bloqueo:
                    estacion = self.estacion
                    generacion = self.generacion
                    activo = time.monotonic()-self.pedido <= 0.5

                if estacion is None or not activo:
                    continue

                pose, t_pose = self.camara.leer(estacion)
                frame = self.camara.ultimo_frame

                with self.bloqueo:
                    if generacion == self.generacion:
                        self.lectura = (
                            pose, t_pose, frame,
                            time.monotonic()
                        )

        except Exception as exc:
            with self.bloqueo:
                self.error = str(exc)
                self.lectura = (None, None, None, 0.0)

        finally:
            self.camara.cerrar()

    def leer(self, estacion):
        ahora = time.monotonic()

        with self.bloqueo:
            if (
                estacion != self.estacion
                or ahora-self.pedido > 0.5
            ):
                self.estacion = estacion
                self.generacion += 1
                self.lectura = (None, None, None, 0.0)

            self.pedido = ahora
            pose, t_pose, _, _ = self.lectura

            if t_pose is None or not 0 <= ahora-t_pose <= 0.15:
                return None, None

            return pose, t_pose

    @property
    def ultima_estacion(self):
        with self.bloqueo:
            return self.estacion

    @property
    def ultima_pose(self):
        with self.bloqueo:
            return self.lectura[0]

    @property
    def ultimo_t_pose(self):
        with self.bloqueo:
            return self.lectura[1]

    @property
    def ultimo_frame(self):
        with self.bloqueo:
            if time.monotonic()-self.lectura[3] > 0.5:
                return None
            return self.lectura[2]

    def cerrar(self):
        self.fin.set()
        self.hilo.join(timeout=3)

        if self.hilo.is_alive():
            print("Advertencia: hilo de camara bloqueado")
