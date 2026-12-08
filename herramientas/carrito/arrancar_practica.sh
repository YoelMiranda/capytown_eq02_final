#!/bin/bash
source /opt/ros/humble/setup.bash; source /root/eq02_ws/install/setup.bash
export ROS_DOMAIN_ID=8 PYTHONPATH=/root/eq02_parches:$PYTHONPATH
/root/parar.sh > /dev/null
cd /root
setsid nohup /usr/local/bin/ros2 launch capytown_granprix carrito.launch.py broker:=172.32.1.130 sin_turno:=true \
  estacion_ficticia:=false bag:=false params:=/root/eq02_practica.yaml > /root/carrito_run.log 2>&1 < /dev/null &
sleep 12
/usr/local/bin/ros2 node list
grep -E "ERROR|error|Traceback" /root/carrito_run.log | head
