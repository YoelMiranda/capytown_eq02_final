#!/usr/bin/env bash
# Despliega el programa de estación del equipo 02 en una Jetson del JetCobot.
#
#   ./deploy.sh                          # rol según la IP (.21 -> E1 ... .24 -> E4), brazo real
#   ./deploy.sh --tag v1.0-final         # primero hace checkout del tag (día de carrera)
#   ./deploy.sh --rol 3 --simulado       # para probar sin brazo
#   ./deploy.sh --sin-systemd            # sin sudo: lo deja corriendo con nohup
#
# Sirve para los dos modos del curso: si las Jetson hacen `git pull` del tag del equipo
# (lo que dice el reto) o si Race Control copia la carpeta por SSH (lo que dice el repo base).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROL=auto
TAG=""
BROKER=192.168.50.10
EXTRA=""
SYSTEMD=1

while [ $# -gt 0 ]; do
  case "$1" in
    --rol) ROL="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --broker) BROKER="$2"; shift 2 ;;
    --simulado) EXTRA="--brazo simulado"; shift ;;
    --turno-abierto) EXTRA="$EXTRA --turno abierto"; shift ;;
    --sin-systemd) SYSTEMD=0; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "opción desconocida: $1" >&2; exit 2 ;;
  esac
done

cd "$REPO"
echo "== repo: $REPO"
if [ -n "$TAG" ]; then
  git fetch --tags --force origin
  git checkout -q "$TAG"
  echo "== checkout $TAG ($(git rev-parse --short HEAD))"
fi
git submodule update --init --depth 1 >/dev/null 2>&1 || echo "(aviso: no se pudo actualizar vendor/granprix; la estación no lo necesita)"

if [ "$ROL" = auto ]; then
  IP=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep '^192\.168\.50\.' | head -1 || true)
  ULT=${IP##*.}
  if [ -n "$IP" ] && [ "$ULT" -ge 21 ] && [ "$ULT" -le 24 ]; then
    ROL=$((ULT - 20))
  else
    echo "ERROR: la IP ($IP) no es de una estación (.21 a .24). Usen --rol N." >&2
    exit 1
  fi
fi
case "$ROL" in 1|2|3|4) ;; *) echo "ERROR: rol inválido: $ROL" >&2; exit 1 ;; esac
echo "== estación E$ROL · broker $BROKER ${EXTRA:+· $EXTRA}"

# venv con los paquetes del sistema (en la Jetson numpy/OpenCV vienen con JetPack)
[ -x .venv/bin/python ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install -q --disable-pip-version-check -r estacion/requirements.txt
( cd estacion && ../.venv/bin/python -c "import estacion_eq02.estrategia, estacion_eq02.servicio, yaml; print('== imports ok')" )

if [ "$SYSTEMD" = 1 ] && sudo -n true 2>/dev/null; then
  sudo mkdir -p /etc/granprix
  printf 'GRANPRIX_ROL=%s\nGRANPRIX_BROKER=%s\nGRANPRIX_EXTRA=%s\n' "$ROL" "$BROKER" "$EXTRA" | sudo tee /etc/granprix/estacion.env >/dev/null
  if [ -n "${GRANPRIX_MQTT_CLAVE:-}" ]; then
    echo "GRANPRIX_MQTT_CLAVE=$GRANPRIX_MQTT_CLAVE" | sudo tee -a /etc/granprix/estacion.env >/dev/null
  fi
  sudo chmod 600 /etc/granprix/estacion.env
  sed "s#@REPO@#$REPO#g; s#@USUARIO@#$(id -un)#g" estacion/systemd/granprix-estacion.service \
    | sudo tee /etc/systemd/system/granprix-estacion.service >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable --now granprix-estacion >/dev/null 2>&1 || true
  sudo systemctl restart granprix-estacion
  sleep 4
  if systemctl is-active --quiet granprix-estacion; then
    echo "== OK: granprix-estacion activo (logs: journalctl -u granprix-estacion -f)"
  else
    echo "ERROR: el servicio no arrancó" >&2
    sudo journalctl -u granprix-estacion -n 30 --no-pager >&2
    exit 1
  fi
else
  PID_FILE="$HOME/.granprix_estacion.pid"
  if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    kill "$(cat "$PID_FILE")" || true
    sleep 1
  fi
  cd estacion
  # shellcheck disable=SC2086
  nohup ../.venv/bin/python -m estacion_eq02 --rol "$ROL" --broker "$BROKER" $EXTRA \
    > "$HOME/granprix_estacion.log" 2>&1 &
  echo $! > "$PID_FILE"
  sleep 4
  if kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "== OK: estación corriendo (pid $(cat "$PID_FILE"), log: ~/granprix_estacion.log)"
  else
    echo "ERROR: la estación se cerró. Últimas líneas del log:" >&2
    tail -n 30 "$HOME/granprix_estacion.log" >&2
    exit 1
  fi
fi
