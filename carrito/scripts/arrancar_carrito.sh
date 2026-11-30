#!/usr/bin/env bash
# Compila y lanza el carrito en el Pi5. Los argumentos van al launch:
#   ./carrito/scripts/arrancar_carrito.sh
#   ./carrito/scripts/arrancar_carrito.sh sim:=true broker:=localhost
set -eo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WS="${GRANPRIX_WS:-$HOME/granprix_ws}"

export ROS_DOMAIN_ID=20            # el del grupo (vale para todos en el curso)
export ROS_LOCALHOST_ONLY=1        # ROS 2 solo dentro del carrito; entre máquinas, MQTT
export GRANPRIX_EQUIPO=2

if [ -z "${ROS_DISTRO:-}" ]; then
  for d in jazzy humble iron; do
    [ -f "/opt/ros/$d/setup.bash" ] && source "/opt/ros/$d/setup.bash" && break
  done
fi
[ -n "${ROS_DISTRO:-}" ] || { echo "ERROR: no encontré ROS 2 en /opt/ros" >&2; exit 1; }

mkdir -p "$WS/src"
ln -sfn "$REPO/carrito/capytown_granprix" "$WS/src/capytown_granprix"
cd "$WS"
colcon build --symlink-install --packages-select capytown_granprix
source install/setup.bash
echo "== ROS_DOMAIN_ID=$ROS_DOMAIN_ID · tablero en http://$(hostname -I | awk '{print $1}'):8080"
exec ros2 launch capytown_granprix carrito.launch.py "$@"
