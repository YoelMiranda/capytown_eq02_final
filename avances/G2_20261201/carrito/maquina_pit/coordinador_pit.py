"""Máquina de pit sin dependencias ROS. El adaptador futuro ejecuta sus salidas.

ahora y fecha de muestra: mismo reloj monotónico. ts: reloj común NTP (Unix).
La pose es (dx, dy, dth) en marco dock, en metros y radianes.
No usar como controlador físico sin validar cámara, mux y seguridad.
"""
import math
from dataclasses import dataclass
from .acople_fino import acople_valido, corregir_acople
from pid_acople import PIDAcople
from .supervisor_acople import SupervisorAcople
from .mensajes_pit import PIEZAS, solicitud_pit, evento_pit


@dataclass
class Salida:
    estado: str
    v: float = 0.0
    w: float = 0.0
    mensajes: tuple = ()
    pose_reset: tuple | None = None


class CoordinadorPit:
    def __init__(self, duracion_intento=2.0, vigencia_pose=0.25, pid_activo=False):
        if not (math.isfinite(duracion_intento) and 0 < duracion_intento < 10
                and math.isfinite(vigencia_pose) and 0 < vigencia_pose < 10):
            raise ValueError("Tiempos invalidos")
        self.duracion_intento = duracion_intento
        self.vigencia_pose = vigencia_pose
        self.supervisor = SupervisorAcople()
        self.pid_activo = pid_activo
        self.pid = PIDAcople()
        self.ultimo_pid_t = None
        self.orden_pid = (0.0, 0.0)
        self.estado = "ESPERA"
        self.motivo = None

    def iniciar(self, equipo, estacion, pieza, ahora):
        if self.estado not in ("ESPERA", "SALIENDO"):
            raise RuntimeError("Pit activo o en falla")
        if equipo not in range(1, 11) or estacion not in PIEZAS:
            raise ValueError("Equipo o estacion invalido")
        if not math.isfinite(ahora):
            raise ValueError("Reloj invalido")
        self.equipo, self.estacion, self.pieza = equipo, estacion, pieza
        self.inicio = self.ultimo_t = ahora
        self.supervisor.reiniciar()
        self.reiniciar_pid()
        self.estado = "ACOPLANDO"
        self.fin_intento = None
        self.medicion_desde = ahora
        self.pose_antes = self.pose_despues = None
        self.pose_solicitud = None
        self.ts_solicitud = None
        self.motivo = None
        if pieza != PIEZAS[estacion][0]:
            self._falla("Pieza de entrada incorrecta")

    def reiniciar_pid(self):
        self.pid.reset()
        self.ultimo_pid_t = None
        self.orden_pid = (0.0, 0.0)

    def _falla(self, motivo):
        self.reiniciar_pid()
        self.estado, self.motivo = "FALLA", motivo
        return Salida(self.estado)

    def _seguro(self, ahora, autorizado, enlace, bandera_roja):
        if self.estado in ("ESPERA", "FALLA", "SALIENDO"):
            return False
        if not math.isfinite(ahora) or ahora < self.ultimo_t:
            self._falla("Reloj invalido")
            return False
        self.ultimo_t = ahora
        if bandera_roja or not enlace or not autorizado:
            self._falla("Parada de seguridad")
            return False
        if ahora - self.inicio >= 10.0:
            self._falla("Tiempo de pit agotado")
            return False
        return True

    def _pose_util(self, pose, t_pose, ahora):
        return (pose is not None and t_pose is not None and len(pose) == 3
                and all(math.isfinite(a) for a in pose)
                and math.isfinite(t_pose) and t_pose >= self.medicion_desde
                and 0 <= ahora - t_pose <= self.vigencia_pose)

    def actualizar(self, ahora, ts, pose=None, t_pose=None, *, autorizado, enlace, bandera_roja):
        if not self._seguro(ahora, autorizado, enlace, bandera_roja):
            return Salida(self.estado)
        if not math.isfinite(ts):
            return self._falla("Hora NTP invalida")
        if self.estado == "ACOPLANDO":
            # Separa los intentos completos de los fotogramas individuales.
            if self.fin_intento is not None and ahora >= self.fin_intento:
                self.fin_intento = None
                self.medicion_desde = ahora
                self.reiniciar_pid()
                return Salida(self.estado)
            if not self._pose_util(pose, t_pose, ahora):
                self.reiniciar_pid()
                return Salida(self.estado)
            if self.pose_antes is None:
                self.pose_antes = tuple(pose)
            if acople_valido(*pose):
                self.reiniciar_pid()
                self.pose_solicitud = tuple(pose)
                self.ts_solicitud = ts
                self.estado = "INTERCAMBIO"
                mensaje = solicitud_pit(self.equipo, self.estacion, pose, self.pieza, ts)
                return Salida(self.estado, mensajes=(mensaje,))
            mensajes = ()
            if self.fin_intento is None:
                if self.supervisor.evaluar(pose) == "FALLA":
                    return self._falla("Dos reintentos agotados")
                self.fin_intento = ahora + self.duracion_intento
                mensajes = (evento_pit(self.equipo, self.estacion, "reintento", ts),)
            if not self.pid_activo:
                v, w = corregir_acople(*pose)
                return Salida(self.estado, v, w, mensajes)
            if self.ultimo_pid_t is None or t_pose > self.ultimo_pid_t:
                self.orden_pid = self.pid.calcular(pose, t_pose)
                self.ultimo_pid_t = t_pose
            elif t_pose < self.ultimo_pid_t:
                self.reiniciar_pid()
            v, w = self.orden_pid
            return Salida(self.estado, v, w, mensajes)
        if self.estado == "MEDICION_FINAL" and self._pose_util(pose, t_pose, ahora):
            if not acople_valido(*pose):
                return self._falla("Pose fuera de tolerancia tras el intercambio")
            self.pose_despues = tuple(pose)
            self.estado = "RESET_PENDIENTE"
            return Salida(self.estado, pose_reset=self.pose_despues)
        if self.estado == "RESET_PENDIENTE":
            return Salida(self.estado, pose_reset=self.pose_despues)
        return Salida(self.estado)

    def recibir_resultado(self, estacion, mensaje, ahora, *, autorizado, enlace, bandera_roja):
        if not self._seguro(ahora, autorizado, enlace, bandera_roja):
            return False
        if self.estado != "INTERCAMBIO" or estacion != self.estacion:
            return False
        ts = mensaje.get("ts")
        if (mensaje.get("v") != 1 or mensaje.get("equipo") != self.equipo
                or not isinstance(ts, (int, float)) or not math.isfinite(ts)
                or ts < self.ts_solicitud or type(mensaje.get("ok")) is not bool):
            return False
        if not mensaje["ok"] or mensaje.get("pieza_dejo") != PIEZAS[self.estacion][1]:
            self._falla("Intercambio fallido o pieza incorrecta")
            return False
        self.pieza = mensaje.get("pieza_dejo")
        self.estado = "MEDICION_FINAL"
        self.medicion_desde = ahora
        return True

    def confirmar_reset(self, ahora, ts, ok, *, autorizado, enlace, bandera_roja):
        """Llamar solo tras reset map->odom y actualización cd/ca reales."""
        if not self._seguro(ahora, autorizado, enlace, bandera_roja):
            return Salida(self.estado)
        if self.estado != "RESET_PENDIENTE":
            return Salida(self.estado)
        if ok is not True or not math.isfinite(ts):
            return self._falla("Reset o recalibracion fallida")
        self.estado = "SALIENDO"
        return Salida(self.estado, mensajes=(evento_pit(self.equipo, self.estacion, "pit_ok", ts),))

    def cancelar(self):
        return self._falla("Cancelado")
