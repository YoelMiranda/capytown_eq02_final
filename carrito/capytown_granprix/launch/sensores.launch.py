#!/usr/bin/env python3
"""Solo odometría corregida y cámara (para la prueba del cuadrado). El nodo que mueve va aparte."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

PKG = 'capytown_granprix'


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory(PKG), 'config')
    return LaunchDescription([
        Node(package=PKG, executable='odom_corrector', name='odom_corrector', output='screen',
             parameters=[os.path.join(cfg, 'wheel_params.yaml')]),
        Node(package=PKG, executable='vision_tag', name='vision_tag', output='screen',
             parameters=[os.path.join(cfg, 'carrito.yaml'), {'grabar': False}]),
    ])
