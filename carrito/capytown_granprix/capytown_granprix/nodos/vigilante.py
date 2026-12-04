#!/usr/bin/env python3
"""Vigilante: único nodo que publica /cmd_vel.

Pasa /cmd_vel_piloto a /cmd_vel salvo que:
  * no haya enlace con el broker durante más de 1,5 s (/granprix/enlace),
  * Race Control haya dado bandera roja,
  * el equipo haya pulsado E-stop (se libera con «Reset carrito»),
  * el mando del piloto esté viejo (> 0,3 s).
En esos casos manda cero a 20 Hz. Publica el motivo en /granprix/vigilante.
"""

import json
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool, String


class Vigilante(Node):
    def __init__(self):
        super().__init__('vigilante')
        self.declare_parameter('t_sin_broker', 1.5)
        self.declare_parameter('exigir_broker', True)   # False solo para pruebas sin broker
        self.t_sin_broker = float(self.get_parameter('t_sin_broker').value)
        self.exigir_broker = bool(self.get_parameter('exigir_broker').value)
        self.ultimo_enlace = 0.0
        self.roja = False
        self.estop = False
        self.cmd, self.t_cmd = Twist(), 0.0
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.pub_estado = self.create_publisher(String, '/granprix/vigilante', 10)
        self.create_subscription(Twist, '/cmd_vel_piloto', self._cb_cmd, 10)
        self.create_subscription(Bool, '/granprix/enlace', self._cb_enlace, 10)
        self.create_subscription(String, '/granprix/entrada', self._cb_entrada, 20)
        self.create_subscription(String, '/granprix/orden', self._cb_orden, 10)
        self.create_timer(0.05, self._ciclo)
        self._motivo_prev = None

    def _cb_cmd(self, m):
        self.cmd, self.t_cmd = m, time.time()

    def _cb_enlace(self, m):
        if m.data:
            self.ultimo_enlace = time.time()

    def _cb_entrada(self, m):
        try:
            d = json.loads(m.data)
        except ValueError:
            return
        if d.get('canal') == 'bandera':
            self.roja = d.get('payload', {}).get('bandera') == 'roja'
        elif d.get('canal') == 'carrera_estado':
            fase = d.get('payload', {}).get('fase')
            if fase == 'roja':
                self.roja = True
            elif fase in ('carrera', 'calentamiento', 'pendiente'):
                self.roja = False

    def _cb_orden(self, m):
        if m.data == 'estop':
            self.estop = True
        elif m.data in ('reset', 'reiniciar_vuelta', 'nueva_tanda'):
            self.estop = False

    def _ciclo(self):
        ahora = time.time()
        motivo = ''
        if self.estop:
            motivo = 'E-stop del equipo'
        elif self.roja:
            motivo = 'bandera roja'
        elif self.exigir_broker and ahora - self.ultimo_enlace > self.t_sin_broker:
            motivo = 'sin broker'
        if motivo or ahora - self.t_cmd > 0.3:
            self.pub.publish(Twist())
        else:
            self.pub.publish(self.cmd)
        if motivo != self._motivo_prev:
            if motivo:
                self.get_logger().warn(f'carrito detenido: {motivo}')
            self._motivo_prev = motivo
        self.pub_estado.publish(String(data=json.dumps({'bloqueo': motivo})))


def main():
    from rclpy.signals import SignalHandlerOptions
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    nodo = Vigilante()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.pub.publish(Twist())
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
