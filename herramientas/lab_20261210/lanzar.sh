ROL=$1; BASE=$2; BRK=$3
for p in $(pgrep -f "[e]stacion_mqtt.py|[p]anel.py|[e]stacion_eq02 --rol $ROL --brazo real"); do kill -INT $p; done; sleep 2
for p in $(pgrep -f "[e]stacion_mqtt.py|[p]anel.py|[e]stacion_eq02 --rol $ROL --brazo real"); do kill $p; done; sleep 1
sudo -n fuser /dev/ttyUSB0 2>&1 | grep -q '[0-9]' && { echo "E$ROL: PUERTO OCUPADO"; exit 1; }
rm -f ~/.granprix_estacion_$ROL.json
cd $BASE || exit 1
setsid nohup python3 -m estacion_eq02 --rol $ROL --brazo real --puerto-serie /dev/ttyUSB0 \
  --config config/estaciones_este_brazo.yaml --broker $BRK --turno abierto > ~/est$ROL.log 2>&1 < /dev/null & disown
sleep 1; echo "E$ROL lanzada"
