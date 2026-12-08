#!/usr/bin/env python3
"""Carrito simulado para probar todo sin hardware (reemplaza la placa, la cámara y odom_corrector).

Integra /cmd_vel con escalas reales distintas de 1 (lo que la odometría no sabe) y ruido.
Publica /odom (lo que el carrito cree), /imu, /battery (Float32) y /pit/medicion cuando el
carrito está cerca de un dock mirando hacia su tag, con ruido de medición.
"""

import math
import random

import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Imu
from std_msgs.msg import Float32

from ..nucleo.geometria import DOCKS, RUMBO_LLEGADA, Pose2D, envolver, mapa_a_dock


class CarritoSimulado(Node):
    def __init__(self):
        super().__init__('carrito_simulado')
        P = self.declare_parameter
        P('escala_dist_real', 1.01)
        P('escala_giro_real', 0.988)
        P('ruido_v', 0.005)
        P('ruido_w', 0.007)
        P('ruido_tag', 0.004)
        P('ruido_tag_deg', 0.4)
        P('semilla', 7)
        P('inicio', [0.0, 0.0, 0.0])        # error inicial (dx, dy, dth°) respecto a la cruz de E1
        g = lambda n: self.get_parameter(n).value
        random.seed(int(g('semilla')))
        self.sd, self.sa = float(g('escala_dist_real')), float(g('escala_giro_real'))
        self.rv, self.rw = float(g('ruido_v')), float(g('ruido_w'))
        self.rt, self.rta = float(g('ruido_tag')), math.radians(float(g('ruido_tag_deg')))
        ini = [float(v) for v in g('inicio')]
        # marco de E1: x del dock = -y del mapa, y del dock = +x del mapa
        self.real = Pose2D(DOCKS[1][0] + ini[1], DOCKS[1][1] - ini[0],
                           RUMBO_LLEGADA[1] + math.radians(ini[2]))
        self.odo = Pose2D(0.0, 0.0, 0.0)
        self.cmd = Twist()
        self.dt = 0.02
        self.pub_odom = self.create_publisher(Odometry, '/odom', 20)
        self.pub_imu = self.create_publisher(Imu, '/imu', 20)
        self.pub_bat = self.create_publisher(Float32, '/battery', 5)
        self.pub_med = self.create_publisher(PoseStamped, '/pit/medicion', 20)
        self.create_subscription(Twist, '/cmd_vel', lambda m: setattr(self, 'cmd', m), 10)
        self.create_timer(self.dt, self._paso)
        self.create_timer(0.1, self._medir)
        self.create_timer(1.0, lambda: self.pub_bat.publish(Float32(data=7.9)))

    def _paso(self):
        v, w = self.cmd.linear.x, self.cmd.angular.z
        vr = v * self.sd * (1 + random.gauss(0, self.rv)) if v else 0.0
        wr = w * self.sa * (1 + random.gauss(0, self.rw)) if w else 0.0
        r = self.real
        self.real = Pose2D(r.x + vr * math.cos(r.th) * self.dt, r.y + vr * math.sin(r.th) * self.dt,
                           envolver(r.th + wr * self.dt))
        o = self.odo
        self.odo = Pose2D(o.x + v * math.cos(o.th) * self.dt, o.y + v * math.sin(o.th) * self.dt,
                          envolver(o.th + w * self.dt))
        m = Odometry()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id, m.child_frame_id = 'odom', 'base_footprint'
        m.pose.pose.position.x, m.pose.pose.position.y = self.odo.x, self.odo.y
        m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(self.odo.th / 2), math.cos(self.odo.th / 2)
        m.twist.twist.linear.x, m.twist.twist.angular.z = v, w
        self.pub_odom.publish(m)
        imu = Imu()
        imu.header = m.header
        imu.angular_velocity.z = wr
        imu.linear_acceleration.z = 9.81
        self.pub_imu.publish(imu)

    def _medir(self):
        for n in DOCKS:
            en_dock = mapa_a_dock(n, self.real)
            # cámara: el tag está a 0,40 m delante de la cruz; se ve si cae dentro del campo
            # visual (±40°), a menos de 1,8 m y con el tag de frente (±60°)
            c, s = math.cos(en_dock.th), math.sin(en_dock.th)
            vx, vy = 0.40 - en_dock.x, -en_dock.y
            adel, izq = c * vx + s * vy, -s * vx + c * vy
            d = math.hypot(adel, izq)
            if adel > 0.15 and d < 1.8 and abs(math.atan2(izq, adel)) < math.radians(40) \
                    and abs(en_dock.th) < math.radians(60):
                k = max(1.0, d / 0.4) ** 2          # el ruido crece con la distancia
                msg = PoseStamped()
                msg.header.stamp = self.get_clock().now().to_msg()
                msg.header.frame_id = f'dock{n}'
                msg.pose.position.x = en_dock.x + random.gauss(0, self.rt * k)
                msg.pose.position.y = en_dock.y + random.gauss(0, self.rt * k)
                th = en_dock.th + random.gauss(0, self.rta * k)
                msg.pose.orientation.z, msg.pose.orientation.w = math.sin(th / 2), math.cos(th / 2)
                self.pub_med.publish(msg)


def main():
    rclpy.init()
    nodo = CarritoSimulado()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
