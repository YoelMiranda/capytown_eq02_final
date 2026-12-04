#!/usr/bin/env bash
# Prueba del cuadrado en el Pi5 (usar DOS terminales):
#   ./carrito/scripts/prueba_cuadrado.sh sensores        # terminal 1: odometría + cámara
#   ./carrito/scripts/prueba_cuadrado.sh mover [params]  # terminal 2: mueve el carrito
# Ejemplos de params:  -p usar_camara:=false   -p lado:=1.0   -p escala_giro:=0.95
set -eo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WS="${GRANPRIX_WS:-$HOME/granprix_ws}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
if [ -z "${ROS_DISTRO:-}" ]; then
  for d in jazzy humble iron; do
    [ -f "/opt/ros/$d/setup.bash" ] && source "/opt/ros/$d/setup.bash" && break
  done
fi
[ -n "${ROS_DISTRO:-}" ] || { echo "ERROR: no encontré ROS 2 en /opt/ros" >&2; exit 1; }

case "${1:-}" in
  sensores)
    mkdir -p "$WS/src"
    ln -sfn "$REPO/carrito/capytown_granprix" "$WS/src/capytown_granprix"
    cd "$WS"
    colcon build --symlink-install --packages-select capytown_granprix
    source install/setup.bash
    exec ros2 launch capytown_granprix sensores.launch.py
    ;;
  mover)
    shift
    source "$WS/install/setup.bash"
    if [ $# -gt 0 ]; then
      exec ros2 run capytown_granprix cuadrado_tag --ros-args "$@"
    fi
    exec ros2 run capytown_granprix cuadrado_tag
    ;;
  *)
    echo "Uso: $0 sensores | mover [-p nombre:=valor ...]" >&2; exit 1 ;;
esac
