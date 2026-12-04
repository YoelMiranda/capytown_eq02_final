#!/usr/bin/env python3
"""Lanza todo el carrito.

  ros2 launch capytown_granprix carrito.launch.py                 # robot real
  ros2 launch capytown_granprix carrito.launch.py sim:=true       # sin hardware
  ros2 launch capytown_granprix carrito.launch.py sim:=true broker:=localhost exigir_broker:=false

La evidencia de cada arranque queda en ~/granprix_evidencia/<fecha_hora>/ (videos, bags y CSV).
"""

import os
from datetime import datetime

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

PKG = 'capytown_granprix'
TOPICOS_BAG = ['/odom', '/odom_raw', '/cmd_vel', '/cmd_vel_piloto', '/tf', '/tf_static', '/imu',
               '/battery_state', '/pit/medicion', '/pit/calibracion', '/scan',
               '/granprix/estado_carrito', '/granprix/salida', '/granprix/entrada']


def _armar(context):
    a = lambda n: LaunchConfiguration(n).perform(context)
    sim = a('sim').lower() == 'true'
    share = get_package_share_directory(PKG)
    params = a('params') or os.path.join(share, 'config', 'carrito.yaml')
    ruedas = os.path.join(share, 'config', 'wheel_params.yaml')
    evid = os.path.join(os.path.expanduser(a('evidencia_base')), datetime.now().strftime('%Y%m%d_%H%M%S'))
    os.makedirs(evid, exist_ok=True)
    comun = {'evidencia_dir': evid}

    nodos = [
        Node(package=PKG, executable='piloto', name='piloto', output='screen',
             parameters=[params, {'permitir_sin_turno': a('sin_turno').lower() == 'true',
                                 'estacion_ficticia': a('estacion_ficticia').lower() == 'true'}]),
        Node(package=PKG, executable='vigilante', name='vigilante', output='screen',
             parameters=[params, {'exigir_broker': a('exigir_broker').lower() == 'true'}]),
        Node(package=PKG, executable='grabador', name='grabador', output='screen',
             parameters=[params, comun]),
    ]
    if a('red').lower() == 'true':      # MQTT y tablero web
        nodos.append(Node(package=PKG, executable='puente', name='puente', output='screen',
                          parameters=[params, {'broker': a('broker')}]))
    if sim:
        nodos.append(Node(package=PKG, executable='carrito_simulado', name='carrito_simulado', output='screen'))
    else:
        nodos += [
            Node(package=PKG, executable='odom_corrector', name='odom_corrector', output='screen',
                 parameters=[ruedas]),
            Node(package=PKG, executable='vision_tag', name='vision_tag', output='screen',
                 parameters=[params, comun]),
        ]
    if a('bag').lower() == 'true':
        nodos.append(ExecuteProcess(cmd=['ros2', 'bag', 'record', '-o', os.path.join(evid, 'bags', 'tanda')]
                                    + TOPICOS_BAG, output='log'))
    return nodos


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('sim', default_value='false'),
        DeclareLaunchArgument('params', default_value=''),
        DeclareLaunchArgument('broker', default_value='192.168.50.10'),
        DeclareLaunchArgument('exigir_broker', default_value='true'),
        DeclareLaunchArgument('sin_turno', default_value='false'),
        DeclareLaunchArgument('bag', default_value='true'),
        DeclareLaunchArgument('red', default_value='true'),
        DeclareLaunchArgument('estacion_ficticia', default_value='false'),
        DeclareLaunchArgument('evidencia_base', default_value='~/granprix_evidencia'),
        OpaqueFunction(function=_armar),
    ])
