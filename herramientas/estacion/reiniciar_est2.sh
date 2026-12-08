#!/bin/bash
# reinicia la estación 2 (eq02) con contadores en cero
for p in $(pgrep -f "[e]stacion_eq02 --rol 2 --brazo real"); do kill -INT $p; done; sleep 3
for p in $(pgrep -f "[e]stacion_eq02 --rol 2 --brazo real"); do kill $p; done; sleep 1
rm -f ~/.granprix_estacion_2.json
cd ~/eq02/capytown_eq02_final-main/estacion
setsid nohup python3 -m estacion_eq02 --rol 2 --brazo real --puerto-serie /dev/ttyUSB0 \
  --config config/estaciones_este_brazo.yaml --broker 127.0.0.1 --turno abierto > ~/est2.log 2>&1 < /dev/null &
