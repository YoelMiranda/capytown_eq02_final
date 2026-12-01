import json
import time
import queue
import threading
from pathlib import Path


class RegistroCarrera:

    def __init__(self):
        carpeta = Path("logs_reales")
        carpeta.mkdir(exist_ok=True)

        self.ruta = carpeta / (
            f"carrera_{time.time_ns()}.jsonl"
        )

        self.cola = queue.Queue(maxsize=1024)
        self.fin = threading.Event()
        self.perdidos = 0
        self.eventos_guardados = set()
        self.ultimo_estado = None
        self.error = None

        self.hilo = threading.Thread(
            target=self.escribir, daemon=True
        )
        self.hilo.start()

    def guardar(self, **datos):
        datos["ts"] = time.time()
        datos["monotonic"] = time.monotonic()

        try:
            self.cola.put_nowait(datos)
        except queue.Full:
            self.perdidos += 1

    def guardar_eventos(self, carrera, orden):

        def registrar(clave, **datos):
            if clave not in self.eventos_guardados:
                self.guardar(**datos)
                self.eventos_guardados.add(clave)

        for vuelta in carrera.vueltas:
            numero = vuelta["numero"]

            registrar(
                ("vuelta", numero),
                tipo="vuelta",
                datos=vuelta
            )

            for i, tiempo in enumerate(vuelta["sectores"], 1):
                registrar(
                    ("sector", numero, i),
                    tipo="sector",
                    vuelta=numero,
                    origen=i,
                    destino=i % 4 + 1,
                    tiempo=tiempo
                )

        for i, tiempo in enumerate(carrera.sectores, 1):
            registrar(
                ("sector", carrera.vuelta, i),
                tipo="sector",
                vuelta=carrera.vuelta,
                origen=i,
                destino=i % 4 + 1,
                tiempo=tiempo
            )

        for i, pit in enumerate(carrera.pits):
            registrar(
                ("pit", i),
                tipo="pit",
                datos=pit
            )

        for topico, mensaje in orden.mensajes:
            self.guardar(
                tipo="mensaje",
                topico=topico,
                mensaje=mensaje
            )

        if carrera.estado != self.ultimo_estado:
            self.guardar(
                tipo="cambio_estado",
                anterior=self.ultimo_estado,
                actual=carrera.estado,
                motivo=carrera.motivo
            )
            self.ultimo_estado = carrera.estado

    def escribir(self):
        try:
            with self.ruta.open("a") as archivo:
                while not self.fin.is_set() or not self.cola.empty():
                    try:
                        datos = self.cola.get(timeout=0.1)
                    except queue.Empty:
                        continue

                    try:
                        linea = json.dumps(
                            datos, allow_nan=False
                        )
                        archivo.write(linea + "\\n".replace("\\n", "\n"))
                        archivo.flush()
                    except (TypeError, ValueError):
                        self.perdidos += 1

        except OSError as exc:
            self.error = str(exc)

    def cerrar(self):
        self.fin.set()
        self.hilo.join(timeout=2)
