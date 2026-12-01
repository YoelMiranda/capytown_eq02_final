import json
import math
import time
from collections import deque
import paho.mqtt.client as mqtt


class PuenteMQTT:

    def __init__(self, equipo, usuario, clave):
        if equipo not in range(1, 11):
            raise ValueError("Equipo invalido")

        self.equipo = equipo
        self.raiz = f"granprix/eq{equipo:02d}"
        self.conectado = False
        self.ultimo_ack = None
        self.ultima_sonda = 0.0

        self.turno = False
        self.tanda_turno = None
        self.tanda = None
        self.fase = None
        self.bandera = "roja"
        self.resultados = deque(maxlen=32)
        self.estaciones = {}
        self.latencia_ms = None
        self.sondas = {}
        self.auditar = lambda *a: None
        self.mensajes_invalidos = 0
        self.ultimo_ts = {}

        self.cliente = mqtt.Client(
            client_id=f"carrito{equipo:02d}",
            protocol=mqtt.MQTTv311
        )

        self.cliente.username_pw_set(usuario, clave)

        self.cliente.on_connect = self.al_conectar
        self.cliente.on_disconnect = self.al_desconectar
        self.cliente.on_message = self.al_recibir
        self.cliente.on_subscribe = self.al_confirmar

    def limpiar(self):
        self.conectado = False
        self.ultimo_ack = None
        self.turno = False
        self.tanda_turno = None
        self.tanda = None
        self.fase = None
        self.bandera = "roja"
        self.resultados.clear()
        self.estaciones.clear()
        self.sondas.clear()
        self.ultimo_ts.clear()

    def preparar_last_will(self):
        mensaje = {
            "v": 1,
            "ts": time.time(),
            "equipo": self.equipo,
            "estado": "OFFLINE"
        }

        self.cliente.will_set(
            self.raiz + "/estado",
            json.dumps(mensaje),
            qos=1,
            retain=True
        )

    def conectar(self, host="192.168.50.10", puerto=1883):
        self.cliente.connect(host, puerto, keepalive=1)

    def al_conectar(self, cliente, datos, flags, rc):
        self.limpiar()

        if rc != 0:
            return

        self.conectado = True

        cliente.subscribe([
            ("granprix/carrera/estado", 1),
            ("granprix/carrera/bandera", 1),
            (self.raiz + "/turno", 1),
            ("granprix/estacion/+/resultado", 1),
            ("granprix/estacion/+/estado", 1)
        ])
        self._publicar(self.raiz+"/estado", dict(v=1,ts=time.time(),equipo=self.equipo,estado="ONLINE"),1,True)

    def al_desconectar(self, cliente, datos, rc):
        self.limpiar()

    def al_confirmar(self, cliente, datos, mid, qos):
        if qos and all(q in (0, 1, 2) for q in qos):
            self.ultimo_ack = time.monotonic()
            t = self.sondas.pop(mid, None)
            if t is not None:self.latencia_ms = (self.ultimo_ack-t)*1000

    def mensaje_valido(self, mensaje):
        try:
            m = json.loads(mensaje.payload)

            if not isinstance(m, dict):
                return False

            if type(m.get("v")) is not int or m["v"] != 1:
                return False

            ts = m.get("ts")

            if type(ts) not in (int, float):
                return False

            if not math.isfinite(ts):
                return False

            t = mensaje.topic

            if t == "granprix/carrera/estado":
                return (
                    isinstance(m.get("tanda"), str)
                    and m.get("fase") in (
                        "pendiente", "calentamiento",
                        "carrera", "roja", "fin"
                    )
                )

            if t == "granprix/carrera/bandera":
                return m.get("bandera") in ("verde", "roja")

            if t == self.raiz + "/turno":
                return (
                    type(m.get("autorizado")) is bool
                    and (
                        m.get("tanda") is None
                        or isinstance(m["tanda"], str)
                    )
                )

            if t.endswith("/estado") and t.startswith("granprix/estacion/"):
                return len(t.split("/"))==4 and t.split("/")[2] in ("1","2","3","4") and m.get("estado") in ("LIBRE","ESPERANDO","CAMBIANDO","LISTA","OFFLINE")

            if t.endswith("/resultado"):
                partes = t.split("/")

                return (
                    len(partes) == 4
                    and partes[:2] == ["granprix", "estacion"]
                    and partes[2] in ("1", "2", "3", "4")
                    and type(m.get("equipo")) is int
                    and m["equipo"] in range(1, 11)
                    and type(m.get("ok")) is bool
                    and m.get("pieza_dejo") in (
                        None, "A", "B", "C"
                    )
                )

            return False

        except (ValueError, TypeError, OverflowError):
            return False

    def al_recibir(self, cliente, datos, mensaje):
        getattr(self,"auditar",lambda *a: None)("RX",mensaje.topic,mensaje.payload.decode("utf-8",errors="replace"),"recibido")
        if not self.mensaje_valido(mensaje):
            self.mensajes_invalidos = getattr(
                self, "mensajes_invalidos", 0
            ) + 1
            return

        self._procesar_mensaje(cliente, datos, mensaje)

    def _procesar_mensaje(self, cliente, datos, mensaje):
        try:
            m = json.loads(mensaje.payload)
            if not isinstance(m, dict):
                return
            if m.get("v") != 1:
                return
            if not math.isfinite(m["ts"]):
                return
        except (ValueError, TypeError, KeyError):
            return

        t = mensaje.topic
        if not hasattr(self,"ultimo_ts"): self.ultimo_ts = {}
        if t in ("granprix/carrera/estado", "granprix/carrera/bandera", self.raiz+"/turno"):
            if m["ts"] < self.ultimo_ts.get(t,-math.inf):return
            self.ultimo_ts[t]=m["ts"]

        if t == "granprix/carrera/estado":
            if self.tanda != m.get("tanda"):
                self.bandera = "roja"
            self.tanda = m.get("tanda")
            self.fase = m.get("fase")

        elif t == "granprix/carrera/bandera":
            if m.get("bandera") == "roja":
                self.bandera = "roja"
            elif m.get("bandera") == "verde" and not mensaje.retain and self.tanda is not None and m["ts"]>=self.ultimo_ts.get("granprix/carrera/estado",math.inf):
                self.bandera = "verde"

        elif t == self.raiz + "/turno":
            self.turno = m.get("autorizado") is True
            self.tanda_turno = m.get("tanda")

        elif t.endswith("/estado") and t.startswith("granprix/estacion/"):
            self.estaciones[int(t.split("/")[2])] = m["estado"]

        elif t.endswith("/resultado"):
            if mensaje.retain or m.get("equipo") != self.equipo:
                return

            partes = t.split("/")

            if len(partes) == 4 and partes[2] in ("1", "2", "3", "4"):
                self.resultados.append((int(partes[2]), m))

    def procesar(self):
        rc = self.cliente.loop(timeout=0.01)

        if rc != mqtt.MQTT_ERR_SUCCESS:
            self.limpiar()
            return

        ahora = time.monotonic()

        if self.conectado and ahora-self.ultima_sonda >= 0.5:
            rc,mid = self.cliente.subscribe("granprix/estacion/+/resultado",qos=1)
            if rc == mqtt.MQTT_ERR_SUCCESS:
                self.sondas[mid] = ahora
            self.sondas = {k:t for k,t in self.sondas.items() if ahora-t<=2}
            self.ultima_sonda = ahora

    def seguridad(self):
        enlace = (
            self.conectado
            and self.ultimo_ack is not None
            and time.monotonic()-self.ultimo_ack <= 1.5
        )

        autorizado = (
            self.turno
            and self.tanda is not None
            and self.tanda == self.tanda_turno
            and self.fase == "carrera"
        )

        return {
            "autorizado": autorizado,
            "enlace": enlace,
            "bandera_roja": self.bandera != "verde"
        }

    def entregar_resultados(self, carrera):
        aceptados = 0

        while self.resultados:
            estacion, mensaje = self.resultados.popleft()
            seguridad = self.seguridad()

            if (
                not seguridad["autorizado"]
                or not seguridad["enlace"]
                or seguridad["bandera_roja"]
            ):
                self.resultados.clear()
                break

            if carrera.estado != "PIT":
                continue

            if carrera.pit.estado != "INTERCAMBIO":
                continue

            if estacion != carrera.pit.estacion:
                continue

            if mensaje.get("equipo") != self.equipo:
                continue

            if carrera.recibir_resultado(
                estacion,
                mensaje,
                time.monotonic(),
                **seguridad
            ):
                aceptados += 1

        return aceptados

    def _publicar(self,topico,mensaje,qos=1,retain=False):
        info=self.cliente.publish(topico,json.dumps(mensaje,allow_nan=False),qos=qos,retain=retain)
        ok=info.rc==mqtt.MQTT_ERR_SUCCESS
        self.auditar("TX",topico,mensaje,"encolado" if ok else "rechazado")
        return ok

    def publicar_orden(self, orden):
        for topico,mensaje in orden.mensajes:
            if not self._publicar(topico,mensaje):return False
        return True

    def publicar_telemetria(self, pose, bateria, velocidad, **extras):
        if not self.seguridad()["enlace"]:return False
        return self._publicar(self.raiz+"/telemetria",dict(v=1,ts=time.time(),equipo=self.equipo,pose=pose,bateria=bateria,velocidad=velocidad,**extras),0)

    def cerrar(self):
        if self.conectado:
            self._publicar(self.raiz+"/estado",dict(v=1,ts=time.time(),equipo=self.equipo,estado="OFFLINE"),1,True)
            self.cliente.loop(timeout=.05)
        self.cliente.disconnect()
        self.limpiar()
