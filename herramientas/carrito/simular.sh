#!/bin/bash
# tanda simulada aislada del carro real
source /opt/ros/humble/setup.bash; source /root/eq02_ws/install/setup.bash
export ROS_DOMAIN_ID=77 ROS_LOCALHOST_ONLY=1
INI=${1:-"[-0.10, 0.08, -10.0]"}
DUR=${2:-150}
cd /tmp; rm -f sim_*.log
ros2 run capytown_granprix carrito_simulado --ros-args -p "inicio:=$INI" > sim_carro.log 2>&1 &
ros2 run capytown_granprix vigilante --ros-args -p exigir_broker:=false > sim_vig.log 2>&1 &
ros2 run capytown_granprix piloto --ros-args --params-file /root/eq02_practica.yaml -p permitir_sin_turno:=true -p estacion_ficticia:=true > sim_piloto.log 2>&1 &
sleep 6
ros2 topic pub --once /granprix/orden std_msgs/msg/String "{data: iniciar}" > /dev/null
sleep $DUR
pkill -f "capytown_granprix/(piloto|vigilante|carrito_simulado)"; sleep 1
sed -E 's/^\[INFO\] \[[0-9.]+\] \[piloto\]: //' sim_piloto.log | grep -v "^$"
