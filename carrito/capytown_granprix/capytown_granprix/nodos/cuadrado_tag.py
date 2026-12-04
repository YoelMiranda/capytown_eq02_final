#!/usr/bin/env python3
"""Prueba de pista: recorre el cuadrado leyendo los AprilTag, sin brazos, broker ni Race Control.

Posición de salida: sobre la cruz de E1 y MIRANDO al tag 1.
En cada estación: se alinea con el tag, espera `t_pit` s y gira 90° a la izquierda.
En cada recta: avanza por odometría y, cuando ve el tag de destino, corrige rumbo y distancia.

Publica /cmd_vel directo: NO correr junto con carrito.launch.py. Ctrl+C detiene el carrito.
"""

import math
import statistics
import time

import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node

from ..nucleo.geometria import Pose2D, dentro_tolerancia, envolver, siguiente
from ..nucleo.planificador import plan_acople


class Abortar(Exception):
    pass


def _yaw(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class CuadradoTag(Node):
    def __init__(self):
        super().__init__('cuadrado_tag')
        P = self.declare_parameter
        P('lado', 2.0)              # m entre cruces
        P('vueltas', 1)
        P('v_lin', 0.10)
        P('v_ang', 0.50)
        P('v_min', 0.03)            # subir si el carrito no arranca al final de la recta
        P('w_min', 0.12)            # subir si no termina de girar
        P('escala_dist', 1.0)       # medido / pedido (si pide 2 m y hace 1,9 -> 0.95)
        P('escala_giro', 1.0)       # medido / pedido (si pide 90° y hace 80° -> 0.89)
        P('t_pit', 2.0)
        P('usar_camara', True)      # False = cuadrado solo con odometría (primera prueba)
        P('dist_tag_dock', 0.40)    # igual que en carrito.yaml
        P('alcance_tag', 1.2)       # m que faltan para empezar a usar el tag
        g = lambda n: self.get_parameter(n).value
        self.lado = float(g('lado'))
        self.vueltas = int(g('vueltas'))
        self.V = min(float(g('v_lin')), 0.20)
        self.W = min(float(g('v_ang')), 0.80)
        self.v_min, self.w_min = float(g('v_min')), float(g('w_min'))
        self.cd, self.ca = float(g('escala_dist')), float(g('escala_giro'))
        self.t_pit = float(g('t_pit'))
        self.camara = bool(g('usar_camara'))
        self.D = float(g('dist_tag_dock'))
        self.alcance = float(g('alcance_tag'))
        self.odom, self.t_odom = None, 0.0
        self.meds = {}              # estacion -> (n, t, Pose2D)
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Odometry, '/odom', self._cb_odom, 20)
        self.create_subscription(PoseStamped, '/pit/medicion', self._cb_med, 20)

    def _cb_odom(self, m):
        p = m.pose.pose
        self.odom = Pose2D(p.position.x, p.position.y, _yaw(p.orientation))
        self.t_odom = time.monotonic()

    def _cb_med(self, m):
        try:
            e = int(m.header.frame_id.replace('dock', ''))
        except ValueError:
            return
        n = self.meds.get(e, (0, 0, None))[0] + 1
        pose = Pose2D(m.pose.position.x, m.pose.position.y, _yaw(m.pose.orientation))
        self.meds[e] = (n, time.monotonic(), pose)

    # ------------------------------------------------------------ básicos
    def paso(self, dt=0.05):
        fin = time.monotonic() + dt
        while time.monotonic() < fin:
            if not rclpy.ok():
                raise Abortar('ROS se cerró')
            rclpy.spin_once(self, timeout_sec=0.01)

    def mandar(self, v=0.0, w=0.0):
        t = Twist()
        t.linear.x, t.angular.z = float(v), float(w)
        self.pub.publish(t)

    def parar(self):
        for _ in range(5):
            self.mandar()
            time.sleep(0.02)

    def vigilar_odom(self):
        if time.monotonic() - self.t_odom > 0.5:
            raise Abortar('dejó de llegar /odom')

    def girar(self, angulo_real):
        """Gira en el sitio (positivo = izquierda)."""
        objetivo = angulo_real / self.ca
        if abs(objetivo) < math.radians(1.0):
            return
        prev, acum = self.odom.th, 0.0
        limite = time.monotonic() + abs(objetivo) / self.W * 3 + 4
        while True:
            self.paso()
            self.vigilar_odom()
            acum += envolver(self.odom.th - prev)
            prev = self.odom.th
            resto = objetivo - acum
            if abs(resto) < math.radians(0.8) or resto * objetivo < 0:
                break
            if time.monotonic() > limite:
                raise Abortar('el giro no termina (revisar w_min)')
            self.mandar(0.0, math.copysign(min(self.W, max(self.w_min, 2.0 * abs(resto))), resto))
        self.parar()
        self.paso(0.3)

    def avanzar(self, dist_real, destino=None):
        """Recta de dist_real m (negativa = atrás). Con `destino`, corrige con ese tag.

        Devuelve True si llegó a usar el tag.
        """
        objetivo = dist_real / self.cd       # en metros de odometría
        sentido = 1.0 if objetivo >= 0 else -1.0
        objetivo = abs(objetivo)
        hecho, prev, rumbo = 0.0, self.odom, self.odom.th
        n_visto = self.meds.get(destino, (0, 0, None))[0]
        uso_tag = False
        limite = time.monotonic() + objetivo / self.V * 2 + 8
        while True:
            self.paso()
            self.vigilar_odom()
            o = self.odom
            hecho += math.hypot(o.x - prev.x, o.y - prev.y)
            prev = o
            if destino is not None and destino in self.meds and self.meds[destino][0] != n_visto:
                n_visto, _, m = self.meds[destino]
                # vector carrito -> tag en el marco del carrito (no depende del ruido del ángulo)
                c, s = math.cos(m.th), math.sin(m.th)
                vx, vy = self.D - m.x, -m.y
                adelante, izquierda = c * vx + s * vy, -s * vx + c * vy
                falta = adelante - self.D
                if falta < self.alcance:
                    rumbo_nuevo = o.th + math.atan2(izquierda, adelante) / self.ca
                    rumbo = envolver(rumbo + 0.4 * envolver(rumbo_nuevo - rumbo))
                    objetivo_nuevo = hecho + falta / self.cd
                    objetivo = objetivo_nuevo if not uso_tag else 0.5 * (objetivo + objetivo_nuevo)
                    uso_tag = True
            resto = objetivo - hecho
            if resto < 0.005:
                break
            if time.monotonic() > limite:
                raise Abortar('el avance no termina (revisar v_min)')
            v = min(self.V, max(self.v_min, 1.2 * resto))
            w = max(-0.3, min(0.3, 2.0 * envolver(rumbo - o.th)))
            self.mandar(sentido * v, w)
        self.parar()
        self.paso(0.3)
        return uso_tag

    # ------------------------------------------------------------ tag
    def medir(self, est, t_max=2.0, muestras=5):
        n0 = self.meds.get(est, (0, 0, None))[0]
        lista, ultimo = [], n0
        fin = time.monotonic() + t_max
        while time.monotonic() < fin and len(lista) < muestras:
            self.paso()
            if est in self.meds and self.meds[est][0] != ultimo:
                ultimo = self.meds[est][0]
                lista.append(self.meds[est][2])
        if len(lista) < 2:
            return None
        return Pose2D(statistics.median(p.x for p in lista), statistics.median(p.y for p in lista),
                      statistics.median(p.th for p in lista))

    def medir_o_buscar(self, est):
        m = self.medir(est)
        for grados in (15, -30, 15):
            if m is not None:
                break
            self.get_logger().warn(f'E{est}: no veo el tag, busco')
            self.girar(math.radians(grados))
            m = self.medir(est)
        return m

    def acoplar(self, est):
        if not self.camara:
            return
        for intento in range(3):
            m = self.medir_o_buscar(est)
            if m is None:
                raise Abortar(f'E{est}: no se ve el tag {est}')
            self.get_logger().info(f'E{est}: dx {m.x * 100:+.1f} cm  dy {m.y * 100:+.1f} cm  '
                                   f'ángulo {math.degrees(m.th):+.1f}°')
            if math.hypot(m.x, m.y) > 0.25 or abs(m.th) > math.radians(25):
                raise Abortar(f'E{est}: lectura muy lejos de la cruz, no maniobro; acomodar a mano')
            if dentro_tolerancia(m):
                if abs(m.th) > math.radians(2):
                    self.girar(-m.th)        # dejar el rumbo fino antes de la siguiente recta
                return
            if intento == 2:
                raise Abortar(f'E{est}: sigue fuera de 4 cm / 6° tras 2 reintentos')
            for tr in plan_acople(m):
                self.girar(tr.giro)
                self.avanzar(tr.distancia)

    # ------------------------------------------------------------ recorrido
    def correr(self):
        t0 = time.monotonic()
        while self.odom is None:
            self.paso()
            if time.monotonic() - t0 > 10:
                raise Abortar('no llega /odom (ver ros2 topic list)')
        est = 1
        m = self.medir(est) if self.camara else None
        if m is not None:    # si el tag 1 está lejos, primero avanza hasta él
            falta = math.cos(m.th) * (self.D - m.x) - math.sin(m.th) * m.y - self.D
            if 0.25 < falta < 2.5:
                self.get_logger().info(f'E1: el tag está lejos, avanzo {falta:.2f} m')
                self.avanzar(falta, destino=est)
        self.acoplar(est)
        for tramo in range(4 * self.vueltas):
            sig = siguiente(est)
            self.get_logger().info(f'== E{est} -> E{sig}: giro 90° izquierda y avanzo {self.lado} m')
            self.girar(math.pi / 2)
            uso = self.avanzar(self.lado, destino=sig if self.camara else None)
            if self.camara and not uso:
                self.get_logger().warn(f'E{sig}: no vi el tag durante la recta')
            est = sig
            self.acoplar(est)
            self.paso(self.t_pit)
        self.get_logger().info('Recorrido terminado')


def main():
    from rclpy.signals import SignalHandlerOptions
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)  # Ctrl+C alcanza a parar
    nodo = CuadradoTag()
    try:
        nodo.correr()
    except Abortar as e:
        nodo.get_logger().error(f'DETENIDO: {e}')
    except KeyboardInterrupt:
        pass
    finally:
        try:
            nodo.parar()
            nodo.destroy_node()
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == '__main__':
    main()
