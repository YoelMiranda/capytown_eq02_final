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
        g = lambda n: self.get_parameter(n).value
        random.seed(int(g('semilla')))
        self.sd, self.sa = float(g('escala_dist_real')), float(g('escala_giro_real'))
        self.rv, self.rw = float(g('ruido_v')), float(g('ruido_w'))
        self.rt, self.rta = float(g('ruido_tag')), math.radians(float(g('ruido_tag_deg')))
        self.real = Pose2D(DOCKS[1][0] + 0.01, DOCKS[1][1] - 0.01, RUMBO_LLEGADA[1] + math.radians(1.5))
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
            if math.hypot(en_dock.x, en_dock.y) < 0.20 and abs(en_dock.th) < math.radians(35):
                msg = PoseStamped()
                msg.header.stamp = self.get_clock().now().to_msg()
                msg.header.frame_id = f'dock{n}'
                msg.pose.position.x = en_dock.x + random.gauss(0, self.rt)
                msg.pose.position.y = en_dock.y + random.gauss(0, self.rt)
                th = en_dock.th + random.gauss(0, self.rta)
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
