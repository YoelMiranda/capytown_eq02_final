#!/usr/bin/env python3
"""Grabador: los cinco CSV de la evidencia (reto, sección 9) en <evidencia_dir>/.

  sensores.csv        10 Hz: t, x, y, theta, v, w, ax, ay, az, gx, gy, gz, bateria
  vueltas.csv         una fila por vuelta (llega de /granprix/registro)
  pits.csv            una fila por parada
  intervenciones.csv  una fila por intervención
  mensajes.csv        todo lo publicado y recibido por MQTT (/granprix/mensajes)

También republica la batería como sensor_msgs/BatteryState en /battery_state, porque el
bag del reto pide ese tópico y la placa de Yahboom la publica con otro tipo.
El video lo graba vision_tag y el bag lo lanza el launch (ros2 bag record).
"""

import csv
import json
import math
import os
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import BatteryState, Imu
from std_msgs.msg import Float32, String, UInt16

COLUMNAS = {
    'sensores': ['t', 'x', 'y', 'theta', 'v', 'w', 'ax', 'ay', 'az', 'gx', 'gy', 'gz', 'bateria'],
    'vueltas': ['vuelta', 'inicio', 'fin', 'tiempo', 's1', 's2', 's3', 's4', 'intervenciones', 'valida'],
    'pits': ['vuelta', 'estacion', 'llegada', 't_pit', 'err_pos_antes_cm', 'err_ang_antes_deg',
             'err_pos_despues_cm', 'err_ang_despues_deg', 'reintentos', 'cd', 'ca', 'pieza'],
    'intervenciones': ['t', 'tipo', 'origen', 'descripcion'],
    'mensajes': ['t', 'direccion', 'topico', 'contenido'],
}


def _yaw(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Grabador(Node):
    def __init__(self):
        super().__init__('grabador')
        P = self.declare_parameter
        P('evidencia_dir', os.path.expanduser('~/granprix_evidencia/actual'))
        P('odom_topic', '/odom')
        P('imu_topic', '/imu')
        P('bateria_topic', '/battery')
        P('bateria_tipo', 'float32')     # float32 | uint16_decivoltios | battery_state
        g = lambda n: self.get_parameter(n).value
        self.dir = g('evidencia_dir')
        os.makedirs(self.dir, exist_ok=True)
        self.archivos, self.escritores = {}, {}
        for nombre, cols in COLUMNAS.items():
            f = open(os.path.join(self.dir, f'{nombre}.csv'), 'w', newline='', encoding='utf-8')
            w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
            w.writeheader()
            self.archivos[nombre], self.escritores[nombre] = f, w
        self.odom, self.imu, self.bateria = None, None, None
        self.pub_bat = self.create_publisher(BatteryState, '/battery_state', 10)
        self.create_subscription(Odometry, g('odom_topic'), lambda m: setattr(self, 'odom', m), 20)
        self.create_subscription(Imu, g('imu_topic'), lambda m: setattr(self, 'imu', m), qos_profile_sensor_data)
        tipo = g('bateria_tipo')
        if tipo == 'battery_state':
            self.create_subscription(BatteryState, g('bateria_topic'), lambda m: self._bat(m.voltage), 10)
        elif tipo == 'uint16_decivoltios':
            self.create_subscription(UInt16, g('bateria_topic'), lambda m: self._bat(m.data / 10.0), 10)
        else:
            self.create_subscription(Float32, g('bateria_topic'), lambda m: self._bat(m.data), 10)
        self.create_subscription(String, '/granprix/registro', self._cb_registro, 50)
        self.create_subscription(String, '/granprix/mensajes', self._cb_mensaje, 200)
        self.create_timer(0.1, self._muestrear)
        self.create_timer(2.0, self._flush)
        self.get_logger().info(f'evidencia en {self.dir}')

    def _bat(self, voltios):
        self.bateria = float(voltios)
        m = BatteryState()
        m.header.stamp = self.get_clock().now().to_msg()
        m.voltage = self.bateria
        self.pub_bat.publish(m)

    def _muestrear(self):
        fila = {'t': round(time.time(), 3), 'bateria': self.bateria}
        if self.odom:
            p, tw = self.odom.pose.pose, self.odom.twist.twist
            fila.update(x=round(p.position.x, 4), y=round(p.position.y, 4),
                        theta=round(_yaw(p.orientation), 4), v=round(tw.linear.x, 4), w=round(tw.angular.z, 4))
        if self.imu:
            a, gy = self.imu.linear_acceleration, self.imu.angular_velocity
            fila.update(ax=round(a.x, 3), ay=round(a.y, 3), az=round(a.z, 3),
                        gx=round(gy.x, 4), gy=round(gy.y, 4), gz=round(gy.z, 4))
        self.escritores['sensores'].writerow(fila)

    def _cb_registro(self, m):
        d = json.loads(m.data)
        if d.get('tabla') in self.escritores:
            self.escritores[d['tabla']].writerow(d['fila'])
            self.archivos[d['tabla']].flush()

    def _cb_mensaje(self, m):
        self.escritores['mensajes'].writerow(json.loads(m.data))

    def _flush(self):
        for f in self.archivos.values():
            f.flush()

    def cerrar(self):
        for f in self.archivos.values():
            f.close()


def main():
    rclpy.init()
    nodo = Grabador()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.cerrar()
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
