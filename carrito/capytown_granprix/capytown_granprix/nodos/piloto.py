#!/usr/bin/env python3
"""Piloto: máquina de estados de la tanda, planificador, ejecutor, pit y recalibración.

Estados: ESPERA, CUENTA, NAVEGANDO, ACOPLANDO, ESPERANDO, INTERCAMBIO, SALIENDO, FALLA, FIN.

La misión corre en un hilo propio con código secuencial (fácil de leer); rclpy gira en otro.
El ejecutor manda /cmd_vel_piloto; el vigilante decide si pasa a /cmd_vel.

Entradas:  /odom, /pit/medicion (PoseStamped, frame dockN), /granprix/entrada (JSON del puente),
           /granprix/orden (botones del tablero), /granprix/vigilante (JSON), /battery_state
Salidas:   /cmd_vel_piloto, /granprix/salida (JSON para MQTT), /granprix/estado_carrito (JSON
           para el tablero, el grabador y el video), /granprix/registro (filas de CSV),
           /pit/calibracion (Vector3Stamped: x=cd, y=ca), TF map -> odom
"""

import json
import math
import queue
import statistics
import threading
import time

import rclpy
from geometry_msgs.msg import PoseStamped, TransformStamped, Twist, Vector3Stamped
from nav_msgs.msg import Odometry
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import BatteryState
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster

from ..nucleo import mensajes as M
from ..nucleo.calibracion import EstimadorEscalas
from ..nucleo.cronometro import Cronometro
from ..nucleo.geometria import (DOCKS, PIEZA_AL_SALIR, Pose2D, dentro_tolerancia, dock_a_mapa,
                                envolver, siguiente)
from ..nucleo.planificador import plan_tramo


class Interrupcion(Exception):
    """Algo externo cortó la acción en curso (E-stop, reset, reinicio de vuelta)."""

    def __init__(self, tipo, detalle=''):
        super().__init__(f'{tipo}: {detalle}')
        self.tipo = tipo
        self.detalle = detalle


class Falla(Exception):
    """El carrito no puede seguir solo: hace falta un humano."""


class FinTanda(Exception):
    pass


def _yaw(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Piloto(Node):
    def __init__(self):
        super().__init__('piloto')
        P = self.declare_parameter
        P('equipo', 2)
        P('vueltas', 4)
        P('t_max_tanda', 720.0)
        P('v_lin', 0.10)
        P('v_ang', 0.50)
        P('alpha', 0.35)
        P('cd_inicial', 1.0)
        P('ca_inicial', 1.0)
        P('tol_pos', 0.04)
        P('tol_ang_deg', 6.0)
        P('max_reintentos', 2)
        P('t_max_resultado', 30.0)
        P('muestras_tag', 5)
        P('t_medir', 1.5)
        P('permitir_sin_turno', False)
        P('odom_topic', '/odom')
        P('alcance_tag', 1.2)
        P('dist_tag_dock', 0.40)
        P('estacion_ficticia', False)   # True = solo práctica: no espera a los brazos
        g = lambda n: self.get_parameter(n).value
        self.equipo = int(g('equipo'))
        self.n_vueltas = int(g('vueltas'))
        self.t_max_tanda = float(g('t_max_tanda'))
        self.V = min(float(g('v_lin')), 0.20)
        self.W = min(float(g('v_ang')), 0.80)
        self.tol_pos = float(g('tol_pos'))
        self.tol_ang = float(g('tol_ang_deg'))
        self.max_reintentos = int(g('max_reintentos'))
        self.t_max_resultado = float(g('t_max_resultado'))
        self.muestras = int(g('muestras_tag'))
        self.t_medir = float(g('t_medir'))
        self.sin_turno = bool(g('permitir_sin_turno'))
        self.alcance = float(g('alcance_tag'))
        self.D = float(g('dist_tag_dock'))
        self.ficticia = bool(g('estacion_ficticia'))

        self.lock = threading.Lock()
        self.odom = None            # Pose2D en el marco odom
        self.v = self.w = 0.0
        self.map_odom = Pose2D(0.0, 0.0, 0.0)
        self.mediciones = []        # (t, estacion, Pose2D en dock)
        self.resultados = queue.Queue()
        self.ordenes = queue.Queue()
        self.bloqueado = ''         # motivo del vigilante ('' = libre)
        self.fase = 'pendiente'
        self.equipos_tanda = []
        self.turno = None           # None = nunca llegó granprix/eqNN/turno
        self.bandera_rc = 'verde'
        self.estaciones = {n: {'estado': '—', 't_pit': None, 'antes': None, 'despues': None}
                           for n in (1, 2, 3, 4)}
        self.bateria = None

        self.estado = 'ESPERA'
        self.detalle = ''
        self.cuenta = 0
        self.pieza = None
        self.n_interv = 0
        self.bitacora = []
        self.esperando_humano = False
        self.est = EstimadorEscalas(alpha=float(g('alpha')), cd=float(g('cd_inicial')),
                                    ca=float(g('ca_inicial')))
        self.cron = Cronometro()
        self.ultimo_tramo = None    # (pose inicial medida, dist_odom, giro_odom)
        self.id_solicitud = 0
        self.en_carrera = False

        self.pub_cmd = self.create_publisher(Twist, '/cmd_vel_piloto', 10)
        self.pub_salida = self.create_publisher(String, '/granprix/salida', 20)
        self.pub_estado = self.create_publisher(String, '/granprix/estado_carrito', 10)
        self.pub_registro = self.create_publisher(String, '/granprix/registro', 20)
        self.pub_cal = self.create_publisher(Vector3Stamped, '/pit/calibracion', 10)
        self.tf = TransformBroadcaster(self)

        self.create_subscription(Odometry, g('odom_topic'), self._cb_odom, 50)
        self.create_subscription(PoseStamped, '/pit/medicion', self._cb_medicion, 20)
        self.create_subscription(String, '/granprix/entrada', self._cb_entrada, 50)
        self.create_subscription(String, '/granprix/orden', self._cb_orden, 10)
        self.create_subscription(String, '/granprix/vigilante', self._cb_vigilante, 10)
        self.create_subscription(BatteryState, '/battery_state', self._cb_bateria, 10)
        self.create_timer(0.05, self._publicar_tf)
        self.create_timer(0.2, self._publicar_estado)

    # ------------------------------------------------------------ callbacks
    def _cb_odom(self, m):
        p = m.pose.pose
        with self.lock:
            self.odom = Pose2D(p.position.x, p.position.y, _yaw(p.orientation))
            self.v, self.w = m.twist.twist.linear.x, m.twist.twist.angular.z

    def _cb_medicion(self, m):
        try:
            est = int(m.header.frame_id.replace('dock', ''))
        except ValueError:
            return
        pose = Pose2D(m.pose.position.x, m.pose.position.y, _yaw(m.pose.orientation))
        with self.lock:
            self.mediciones.append((time.time(), est, pose))
            self.mediciones = self.mediciones[-60:]

    def _cb_entrada(self, m):
        try:
            d = json.loads(m.data)
        except ValueError:
            return
        canal, p = d.get('canal'), d.get('payload', {})
        if canal == 'carrera_estado':
            self.fase = p.get('fase', self.fase)
            self.equipos_tanda = p.get('equipos', [])
        elif canal == 'bandera':
            self.bandera_rc = p.get('bandera', 'verde')
        elif canal == 'turno':
            self.turno = bool(p.get('autorizado'))
        elif canal == 'estacion_estado':
            n = d.get('estacion')
            if n in self.estaciones:
                self.estaciones[n]['estado'] = str(p.get('estado', '—')).lower()
        elif canal == 'resultado' and p.get('equipo') == self.equipo:
            self.resultados.put((d.get('estacion'), p))

    def _cb_orden(self, m):
        self.ordenes.put(m.data.strip())

    def _cb_vigilante(self, m):
        try:
            self.bloqueado = json.loads(m.data).get('bloqueo', '')
        except ValueError:
            pass

    def _cb_bateria(self, m):
        self.bateria = round(float(m.voltage), 2)

    # ------------------------------------------------------------ salidas
    def _salida(self, canal, payload, estacion=None):
        self.pub_salida.publish(String(data=json.dumps(
            {'canal': canal, 'estacion': estacion, 'payload': payload})))

    def _registro(self, tabla, fila):
        self.pub_registro.publish(String(data=json.dumps({'tabla': tabla, 'fila': fila})))

    def _evento(self, tipo, subtipo=None, estacion=None, origen=None, detalle=None, declarada=True):
        self._salida('evento', M.evento(self.equipo, tipo, subtipo, declarada, estacion, origen, detalle))

    def creencia(self) -> Pose2D:
        with self.lock:
            o = self.odom or Pose2D(0, 0, 0)
            return self.map_odom.componer(o)

    def reset_pose(self, en_mapa: Pose2D):
        """map -> odom tal que la pose creída sea la medida (REP-105)."""
        with self.lock:
            o = self.odom or Pose2D(0, 0, 0)
            self.map_odom = en_mapa.componer(o.inversa())

    def _publicar_tf(self):
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id, t.child_frame_id = 'map', 'odom'
        mo = self.map_odom
        t.transform.translation.x, t.transform.translation.y = mo.x, mo.y
        t.transform.rotation.z, t.transform.rotation.w = math.sin(mo.th / 2), math.cos(mo.th / 2)
        self.tf.sendTransform(t)

    def _publicar_estado(self):
        b = self.creencia()
        ahora = time.time()
        crono = self.cron.resumen(ahora) if self.cron.t0 else {}
        if self.en_carrera:
            vuelta_n = crono.get('vuelta', 0)
            self._salida('telemetria', M.telemetria(self.equipo, b.x, b.y, b.th, self.v, self.w,
                                                    self.bateria, vuelta_n, self.estado, self.pieza,
                                                    self.est.cd, self.est.ca))
        bandera = 'verde'
        if self.estado == 'FIN':
            bandera = 'cuadros'
        elif self.estado in ('FALLA', 'ESTOP') or self.bandera_rc == 'roja' or self.bloqueado:
            bandera = 'roja'
        elif self.estado == 'ACOPLANDO' and 'reintento' in self.detalle:
            bandera = 'amarilla'
        estado = {
            'equipo': self.equipo, 'estado': self.estado, 'detalle': self.detalle, 'cuenta': self.cuenta,
            'en_carrera': self.en_carrera, 'bandera': bandera, 'bloqueo': self.bloqueado,
            'fase': self.fase, 'turno': self._tengo_turno(),
            'pose': {'x': b.x, 'y': b.y, 'th': b.th}, 'v': self.v, 'w': self.w,
            'bateria': self.bateria, 'pieza': self.pieza, 'cd': self.est.cd, 'ca': self.est.ca,
            'intervenciones': self.n_interv, 'bitacora': self.bitacora[-30:],
            'estaciones': self.estaciones, 'crono': crono, 't': ahora,
        }
        self.pub_estado.publish(String(data=json.dumps(estado)))

    # ------------------------------------------------------------ utilidades de la misión
    def _tengo_turno(self) -> bool:
        if self.sin_turno or self.turno:
            return True
        if self.turno is None:   # Race Control sin tópico turno: se usa la lista de la tanda
            return self.fase in ('calentamiento', 'carrera') and self.equipo in self.equipos_tanda
        return False

    def _intervencion(self, subtipo, detalle, origen='web'):
        self.n_interv += 1
        if self.cron.vueltas:
            self.cron.intervencion()
        t = time.time()
        fila = {'t': t, 'tipo': subtipo, 'origen': origen, 'descripcion': detalle}
        self.bitacora.append({'t': t, 'texto': f'{detalle} ({subtipo}) · interv. {self.n_interv}'})
        self._registro('intervenciones', fila)
        self._evento('intervencion', subtipo=subtipo, origen=origen, detalle=detalle)

    def _nota(self, texto):
        self.get_logger().info(texto)
        self.bitacora.append({'t': time.time(), 'texto': texto})

    def _tick(self):
        """Se llama en todos los bucles: procesa órdenes y límites de tiempo."""
        while True:
            try:
                o = self.ordenes.get_nowait()
            except queue.Empty:
                break
            if o == 'fisica':
                self._intervencion('fisica', 'Toque físico declarado', origen='equipo')
            elif o == 'estop':
                self._intervencion('web', 'E-stop del equipo')
                raise Interrupcion('estop', 'E-stop del equipo')
            elif o == 'reset':
                if self.esperando_humano:
                    self._intervencion('web', 'Reset carrito')
                    raise Interrupcion('reanudar')
                self._intervencion('web', 'Reset carrito')
                raise Interrupcion('reset', 'Reset carrito')
            elif o == 'reiniciar_vuelta':
                self._intervencion('web', 'Reiniciar vuelta')
                raise Interrupcion('reiniciar_vuelta')
        if self.cron.t0 and time.time() - self.cron.t0 > self.t_max_tanda:
            raise FinTanda()
        if self.en_carrera and self.fase == 'fin':
            raise FinTanda()

    def _pausado(self) -> bool:
        return bool(self.bloqueado) or self.bandera_rc == 'roja'

    def _parar(self):
        for _ in range(3):
            self.pub_cmd.publish(Twist())
            time.sleep(0.02)

    def _mandar(self, v, w):
        t = Twist()
        t.linear.x, t.angular.z = float(v), float(w)
        self.pub_cmd.publish(t)

    def _esperar(self, segundos):
        fin = time.time() + segundos
        while time.time() < fin:
            self._tick()
            time.sleep(0.05)

    # ------------------------------------------------------------ ejecutor
    def girar(self, ang_odom: float) -> float:
        """Gira ang_odom rad según la odometría. Devuelve el giro logrado (odom)."""
        if abs(ang_odom) < math.radians(0.5):
            return 0.0
        prev = self.odom.th
        acum = 0.0
        limite = abs(ang_odom) / self.W * 3 + 4
        t_activo = 0.0
        while True:
            self._tick()
            th = self.odom.th
            acum += envolver(th - prev)
            prev = th
            resto = ang_odom - acum
            if abs(resto) < math.radians(0.6):
                break
            if self._pausado():
                time.sleep(0.05)
                continue
            w = math.copysign(min(self.W, max(0.12, 2.0 * abs(resto))), resto)
            self._mandar(0.0, w)
            time.sleep(0.05)
            t_activo += 0.05
            if t_activo > limite:
                self._parar()
                raise Falla(f'el giro no terminó en {limite:.0f} s')
        self._parar()
        time.sleep(0.15)
        th = self.odom.th
        return acum + envolver(th - prev)

    def _tag_nuevo(self, estacion, desde):
        """Última medición del tag de esa estación posterior a `desde`: (t, Pose2D) o None."""
        with self.lock:
            for t, e, p in reversed(self.mediciones):
                if e == estacion and t > desde:
                    return t, p
        return None

    def _al_tag(self, m: Pose2D):
        """Vector carrito -> tag (adelante, izquierda). No depende del ruido del ángulo medido."""
        c, s = math.cos(m.th), math.sin(m.th)
        vx, vy = self.D - m.x, -m.y
        return c * vx + s * vy, -s * vx + c * vy

    def avanzar(self, dist_odom: float, destino=None) -> float:
        """Avanza dist_odom m (negativo = atrás). Con `destino`, corrige rumbo y distancia
        con el tag de esa estación cuando faltan menos de `alcance_tag` m."""
        if abs(dist_odom) < 0.003:
            return 0.0
        sentido = math.copysign(1.0, dist_odom)
        objetivo = abs(dist_odom)
        prev, rumbo = self.odom, self.odom.th
        hecho, uso_tag, t_visto = 0.0, False, time.time()
        limite = objetivo / self.V * 2 + 8
        t_activo, v_prev = 0.0, 0.0
        while True:
            self._tick()
            p = self.odom
            hecho += (p.x - prev.x) * math.cos(prev.th) + (p.y - prev.y) * math.sin(prev.th) if sentido > 0 \
                else -((p.x - prev.x) * math.cos(prev.th) + (p.y - prev.y) * math.sin(prev.th))
            prev = p
            nuevo = self._tag_nuevo(destino, t_visto) if destino is not None else None
            if nuevo is not None:
                t_visto, m = nuevo
                adelante, izquierda = self._al_tag(m)
                falta = adelante - self.D
                if falta < self.alcance:
                    r = p.th + math.atan2(izquierda, adelante) / self.est.ca
                    rumbo = envolver(rumbo + 0.4 * envolver(r - rumbo))
                    obj = hecho + falta / self.est.cd
                    objetivo = obj if not uso_tag else 0.5 * (objetivo + obj)
                    uso_tag = True
            resto = objetivo - hecho
            if resto < 0.005:
                break
            if self._pausado():
                v_prev = 0.0
                time.sleep(0.05)
                continue
            v = min(self.V, max(0.03, 1.2 * resto))
            v = min(v, v_prev + 0.02)                                  # rampa de subida
            w = max(-0.3, min(0.3, 2.0 * envolver(rumbo - p.th)))
            self._mandar(sentido * v, w)
            v_prev = v
            time.sleep(0.05)
            t_activo += 0.05
            if t_activo > limite:
                self._parar()
                raise Falla(f'el avance no terminó en {limite:.0f} s')
        self._parar()
        time.sleep(0.15)
        return sentido * hecho

    # ------------------------------------------------------------ medición con el tag
    def medir(self, estacion: int, t_max=None):
        """Mediana de las mediciones frescas del tag de esa estación (Pose2D en el dock) o None."""
        t_ini = time.time()
        t_max = t_max or self.t_medir
        while time.time() - t_ini < t_max:
            self._tick()
            with self.lock:
                frescas = [p for (t, e, p) in self.mediciones if e == estacion and t >= t_ini]
            if len(frescas) >= self.muestras:
                break
            time.sleep(0.05)
        with self.lock:
            frescas = [p for (t, e, p) in self.mediciones if e == estacion and t >= t_ini]
        if len(frescas) < 2:
            return None
        return Pose2D(statistics.median(p.x for p in frescas), statistics.median(p.y for p in frescas),
                      statistics.median(p.th for p in frescas))

    def medir_o_buscar(self, estacion: int):
        m = self.medir(estacion)
        if m is not None:
            return m
        self._nota(f'E{estacion}: no veo el tag, busco')
        for giro in (math.radians(15), math.radians(-30), math.radians(15)):
            self.girar(giro)
            m = self.medir(estacion)
            if m is not None:
                return m
        return None

    def reacercar(self, m: Pose2D, est: int, atras=0.25):
        """Reintento de acople: retrocede hasta un punto detrás de la cruz y vuelve a entrar.
        Usa giros pequeños (en vez de girar casi 90° para correrse unos centímetros)."""
        vx, vy = -atras - m.x, -m.y              # del carrito al punto de retroceso
        rumbo = math.atan2(-vy, -vx)             # mirando al lado contrario: se llega retrocediendo
        self.girar(envolver(rumbo - m.th) / self.est.ca)
        self.avanzar(-math.hypot(vx, vy))
        self.girar(-rumbo / self.est.ca)
        self.avanzar(atras, destino=est)

    # ------------------------------------------------------------ pit
    def hacer_pit(self, est: int, vuelta_n: int):
        t_llegada = time.time()
        self.estado, self.detalle = 'ACOPLANDO', f'E{est}'
        self.estaciones[est]['estado'] = 'acoplando'
        m = self.medir_o_buscar(est)
        if m is None:
            raise Falla(f'E{est}: no se ve el tag del dock')
        if math.hypot(m.x, m.y) > 0.30 or abs(m.th) > math.radians(30):
            raise Falla(f'E{est}: lectura muy lejos de la cruz, no maniobro')
        medida = dock_a_mapa(est, m)
        antes = m
        if self.ultimo_tramo is not None:
            ini, dist_o, giro_o = self.ultimo_tramo
            reg = self.est.actualizar(ini, medida, dist_o, giro_o)
            self.ultimo_tramo = None
            cal = Vector3Stamped()
            cal.header.stamp = self.get_clock().now().to_msg()
            cal.vector.x, cal.vector.y = self.est.cd, self.est.ca
            self.pub_cal.publish(cal)
            self._nota(f'E{est}: escalas cd {reg["cd"]:.3f} · ca {reg["ca"]:.3f}')
        self.reset_pose(medida)

        self._nota(f'E{est}: dx {m.x * 100:+.1f} cm  dy {m.y * 100:+.1f} cm  ángulo {math.degrees(m.th):+.1f}')

        reintentos = 0
        while not dentro_tolerancia(m, self.tol_pos, self.tol_ang):
            if reintentos >= self.max_reintentos:
                raise Falla(f'E{est}: acople fuera de tolerancia tras {reintentos} reintentos')
            reintentos += 1
            self.detalle = f'E{est} reintento {reintentos}'
            self.estaciones[est]['estado'] = 'reintento'
            self._evento('reintento', estacion=est, detalle='acople')
            self._nota(f'Reintento acople E{est} (auto)')
            self.reacercar(m, est)
            m = self.medir_o_buscar(est)
            if m is None:
                raise Falla(f'E{est}: perdí el tag durante el acople')
            self._nota(f'E{est}: tras reintento dx {m.x * 100:+.1f} cm  dy {m.y * 100:+.1f} cm  '
                       f'ángulo {math.degrees(m.th):+.1f}')
            self.reset_pose(dock_a_mapa(est, m))

        # solicitud a la estación
        ok_resultado = None
        intentos = 0
        if self.ficticia:                # práctica sin brazos ni broker
            self.estado, self.detalle = 'INTERCAMBIO', f'E{est} (ficticio)'
            self._esperar(3.0)
            ok_resultado = {'ok': True, 'pieza_dejo': PIEZA_AL_SALIR[est]}
        while ok_resultado is None:
            self.estado, self.detalle = 'ESPERANDO', f'E{est}'
            self.id_solicitud += 1
            while not self.resultados.empty():
                self.resultados.get_nowait()
            self._salida('solicitud', M.solicitud(self.equipo, est, m.x, m.y, m.th,
                                                  self.pieza,
                                                  vuelta_n, self.id_solicitud), estacion=est)
            t0 = time.time()
            resp = None
            while time.time() - t0 < self.t_max_resultado:
                self._tick()
                try:
                    e, p = self.resultados.get(timeout=0.1)
                except queue.Empty:
                    if self.estaciones[est]['estado'] in ('cambiando', 'intercambiando'):
                        self.estado = 'INTERCAMBIO'
                    continue
                if e == est:
                    resp = p
                    break
            if resp is not None and resp.get('ok'):
                ok_resultado = resp
                break
            intentos += 1
            motivo = (resp or {}).get('motivo') or 'sin respuesta de la estación'
            if intentos > self.max_reintentos:
                raise Falla(f'E{est}: {motivo}')
            self._evento('reintento', estacion=est, detalle=f'solicitud: {motivo}')
            self._nota(f'Reintento solicitud E{est}: {motivo}')
            self._esperar(1.0)

        self.pieza = ok_resultado.get('pieza_dejo')
        # medir otra vez tras el intercambio (el brazo puede haber empujado el carrito)
        m2 = self.medir(est) or m
        self.reset_pose(dock_a_mapa(est, m2))
        t_pit = time.time() - t_llegada
        self.cron.pit_ok()
        self._evento('pit_ok', estacion=est)
        cm = lambda p: round(math.hypot(p.x, p.y) * 100, 2)
        deg = lambda p: round(abs(math.degrees(p.th)), 2)
        self.estaciones[est].update(estado='libre', t_pit=round(t_pit, 1), antes=cm(antes), despues=cm(m2))
        self._registro('pits', {
            'vuelta': vuelta_n, 'estacion': est, 'llegada': t_llegada, 't_pit': round(t_pit, 2),
            'err_pos_antes_cm': cm(antes), 'err_ang_antes_deg': deg(antes),
            'err_pos_despues_cm': cm(m2), 'err_ang_despues_deg': deg(m2),
            'reintentos': reintentos + intentos, 'cd': round(self.est.cd, 4), 'ca': round(self.est.ca, 4),
            'pieza': self.pieza or ''})

    def navegar(self, destino: int):
        self.estado, self.detalle = 'SALIENDO', f'→ E{destino}'
        inicio = self.creencia()          # recién reseteada con la medición del pit
        tramo = plan_tramo(inicio, DOCKS[destino])
        th0 = self.odom.th
        self.girar(tramo.giro / self.est.ca)
        self.estado = 'NAVEGANDO'
        dist_o = self.avanzar(tramo.distancia / self.est.cd, destino=destino)
        giro_o = envolver(self.odom.th - th0)   # giro total: el del inicio más las correcciones
        self.ultimo_tramo = (inicio, dist_o, giro_o)

    # ------------------------------------------------------------ humano
    def esperar_humano(self, estado, motivo):
        self._parar()
        self.estado, self.detalle = estado, motivo
        self._nota(f'{estado}: {motivo}')
        self.esperando_humano = True
        try:
            while True:
                try:
                    self._tick()
                except Interrupcion as e:
                    if e.tipo == 'reanudar':
                        return
                    if e.tipo == 'reiniciar_vuelta':
                        raise
                time.sleep(0.1)
        finally:
            self.esperando_humano = False

    # ------------------------------------------------------------ tanda
    def correr_tanda(self):
        self.en_carrera = True
        self.cron.iniciar(time.time())
        self.n_interv, self.bitacora, self.pieza = 0, [], None
        self.ultimo_tramo = None
        est = 1
        self._nota('Inicio de la tanda')
        m = self.medir(est)              # si E1 está lejos, primero avanza hasta él
        if m is not None:
            falta = self._al_tag(m)[0] - self.D
            if 0.25 < falta < 2.5:
                self.avanzar(falta / self.est.cd, destino=est)
        while True:
            try:
                vuelta_n = self.cron.actual.numero
                self.hacer_pit(est, vuelta_n)
                sig = siguiente(est)
                self.navegar(sig)
                cerrada = self.cron.llegada(sig, time.time())
                if cerrada is not None:
                    self._salida('vuelta', M.vuelta(self.equipo, cerrada.numero, cerrada.inicio, cerrada.fin,
                                                    cerrada.sectores, cerrada.valida, cerrada.intervenciones))
                    self._registro('vueltas', {
                        'vuelta': cerrada.numero, 'inicio': cerrada.inicio, 'fin': cerrada.fin,
                        'tiempo': round(cerrada.tiempo, 2),
                        **{f's{k + 1}': round(s, 2) for k, s in enumerate(cerrada.sectores[:4])},
                        'intervenciones': cerrada.intervenciones, 'valida': cerrada.valida})
                    self._nota(f'Vuelta {cerrada.numero} {"válida" if cerrada.valida else "NO válida"}')
                    if len(self.cron.cerradas()) >= self.n_vueltas:
                        break
                est = sig
            except (Falla, Interrupcion) as e:
                est = self._recuperar(e, est)

    def _recuperar(self, e, est):
        """Espera la ayuda humana (cada botón ya contó su intervención) y decide desde dónde seguir."""
        while True:
            try:
                if isinstance(e, Interrupcion) and e.tipo == 'reiniciar_vuelta':
                    self.esperar_humano('FALLA', 'Coloquen el carrito en E1 y pulsen Reset')
                    self.cron.reiniciar_vuelta(time.time())
                    self.pieza, self.ultimo_tramo = None, None
                    return 1
                if isinstance(e, Interrupcion) and e.tipo == 'reset':
                    # «Reset carrito» en marcha: se para, vuelve a medir y sigue (ya contó 1)
                    self._parar()
                    self.ultimo_tramo = None
                    return self._estacion_destino(est)
                if isinstance(e, Interrupcion):
                    estado, motivo = ('ESTOP' if e.tipo == 'estop' else 'FALLA'), (e.detalle or e.tipo)
                else:
                    estado, motivo = 'FALLA', str(e)
                self.esperar_humano(estado, motivo)
                self.ultimo_tramo = None   # el humano movió el carrito: ese tramo no calibra
                return self._estacion_destino(est)
            except Interrupcion as otra:
                e = otra

    def _estacion_destino(self, est_actual):
        """Tras una ayuda humana: la estación cuyo tag se ve; si no, la que tocaba."""
        for n in (est_actual, siguiente(est_actual)):
            if self.medir(n, t_max=1.0) is not None:
                return n
        return est_actual

    def mision(self):
        while rclpy.ok():
            self.estado, self.detalle = 'ESPERA', 'Esperando «Iniciar»'
            o = None
            try:
                o = self.ordenes.get(timeout=0.2)
            except queue.Empty:
                continue
            if o != 'iniciar':
                if o == 'fisica':
                    self._nota('Toque físico antes del inicio (no cuenta)')
                continue
            if not self._tengo_turno():
                self._nota('«Iniciar» ignorado: el equipo no tiene el turno')
                continue
            if self.odom is None:
                self._nota('«Iniciar» ignorado: no llega /odom')
                continue
            for n in (3, 2, 1):
                self.estado, self.cuenta = 'CUENTA', n
                time.sleep(1.0)
            self.cuenta = 0
            try:
                self.correr_tanda()
            except FinTanda:
                pass
            self._parar()
            self.estado, self.detalle = 'FIN', f'{len(self.cron.cerradas())} vueltas · {self.n_interv} interv.'
            self.en_carrera = False
            while rclpy.ok():
                try:
                    if self.ordenes.get(timeout=0.5) == 'nueva_tanda':
                        break
                except queue.Empty:
                    pass


def main():
    from rclpy.signals import SignalHandlerOptions
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)  # Ctrl+C alcanza a parar
    nodo = Piloto()
    ejecutor = MultiThreadedExecutor(num_threads=3)
    ejecutor.add_node(nodo)
    hilo = threading.Thread(target=ejecutor.spin, daemon=True)
    hilo.start()
    try:
        nodo.mision()
    except KeyboardInterrupt:
        pass
    finally:
        nodo._parar()
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
