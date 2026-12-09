# Instrucciones para el jueves (equipo 02)

Estado al cerrar el 7 de diciembre y lo que hay que hacer, en orden. Cada paso dice cómo saber que salió bien.

## 0. Qué cambió el 7 de diciembre (resumen)

| Dónde | Cambio | Por qué |
|---|---|---|
| `piloto.py` | Al acercarse al dock sigue **el eje del dock** (no apunta al tag) | Llegaba siempre cruzado: `dy ≈ +8 cm`, ángulo ≈ −12° |
| `piloto.py` | Acople: primero lo barato (girar en el sitio + avanzar recto); si `dy` es grande, reentra | Menos reintentos |
| `piloto.py` | Para a `dy_objetivo = −2 cm` (hacia el brazo) | Con la cuna más cerca, el brazo puede acercarse desde 20 mm |
| `piloto.py` | No reenvía la solicitud mientras la estación está `CAMBIANDO`; empareja resultado con su `id` | Antes reenviaba y la estación la rechazaba |
| `piloto.py` | **No repite** si el brazo falla (`no llegó`): pasa a FALLA | Cada intento gastaba un cubo (el "bucle de 3" en E2) |
| `piloto.py` | Giro: velocidad mínima 0.22 rad/s y salida tolerante (< 6°) | El parche del documento no estaba en ninguna copia |
| `vision_tag.py` | Si no ve tags, busca en la imagen ampliada x2 | No veía E1 desde 1 m |
| `estrategia.py` (estación) | Acepta J6 hasta 12° corto si J1–J5 llegaron (salvo parada); el error dice ángulos objetivo/reales | J6 de E2 se queda ~8° corto |
| `ik.py` (estación) | Castiga soluciones con `|J6| > 150°` | Elegía J6 = 175° y el brazo dejaba de responder |
| `estaciones_E2.yaml` | `z_aproximacion_cuna_mm: 20` (antes 6) | Con un cubo en la pinza chocaba con la cuna |
| `carrito.yaml` / `carrito_practica.yaml` | `tol_pos 0.012`, `tol_ang_deg 5`, `max_reintentos 6`, `dy_objetivo −0.02` | |

Resultado real del 7 de diciembre: **pit de E1 completo en ~22 s**; en E2 el carro se acopló a < 0.5 cm, el brazo sacó A y tomó B, pero falló al ponerlo en la cuna (antes de estos arreglos). **Falta probar E2 con los cambios de la estación.**

## 1. Antes de encender nada (5 min)

1. **Respaldo de la SD del Pi5.** Se está corrompiendo (ext4 `Structure needs cleaning`, `ros2` y `/usr/bin/rm` dañados). Si pueden, cambien la tarjeta. Mínimo: `scp` de `~/respaldo` y de `/root` del contenedor a una laptop.
2. **Bandejas.** E1: 4 cubos A en el almacén. E2: 4 cubos B en el almacén y recepción vacía. Cuna del carro vacía.
3. **Otro grupo.** Hablen con ellos: el 7 de diciembre su `estacion.py` tenía abierto el brazo de E2 (lo detuvimos con permiso) y **todavía tiene el de E4** (dos instancias en `172.32.1.23`). Solo un programa puede usar cada brazo.

## 2. Estaciones

IPs: broker y E2 en `172.32.1.130`, E1 en `172.32.1.15`, E4 en `172.32.1.23` (se llega con `ssh jetson@172.32.1.X` desde la .130).

```bash
# en 172.32.1.130 — broker (si no está corriendo) y E2 con contadores en cero
pgrep -af broker_eq02 || (cd ~/eq02 && setsid nohup python3 broker_eq02.py > ~/broker.log 2>&1 &)
~/eq02/reiniciar_est2.sh cero          # sin "cero" conserva los contadores
grep -v DEBUG ~/est2.log | tail -3     # debe decir "conectado al broker"
```

```bash
# en 172.32.1.15 — E1 con contadores en cero
cd ~/eq02/hoy/estacion && rm -f ~/.granprix_estacion_1.json && \
setsid nohup python3 -m estacion_eq02 --rol 1 --brazo real --puerto-serie /dev/ttyUSB0 \
  --config config/estaciones_este_brazo.yaml --broker 172.32.1.130 --turno abierto > ~/est1.log 2>&1 < /dev/null &
```

Si dice `el brazo no responde en /dev/ttyUSB0`: el brazo está apagado o desconectado, u otro programa tiene el puerto. Para ver cuál:
`for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q ttyUSB && cat $p/cmdline; echo; done`.

**Atención:** al matar procesos con `pkill -f` desde `ssh "..."`, el patrón coincide con el propio comando ssh y corta la sesión. Usen el patrón `"[e]stacion_eq02 --rol N"` dentro de un script, como hace `reiniciar_est2.sh`.

Comprobar las estaciones desde el carro: `python3 /root/mqsub.py 4` (en el contenedor; copia en `herramientas/carrito/mqsub.py`) muestra `granprix/estacion/N/estado`. Deben estar en `ESPERANDO`.

## 3. Carro (Pi5 `172.32.1.129`, usuario `pi`, contenedor `ros2_dev`)

```bash
docker exec -it ros2_dev bash
/root/arrancar_practica.sh            # = herramientas/carrito/arrancar_practica.sh
```

- Usa `ROS_DOMAIN_ID=8` (si no, **no llega `/odom_raw`**) y `PYTHONPATH=/root/eq02_parches` (`sitecustomize.py`, que evita que un `egg-info` corrupto tumbe a `puente`).
- Debe listar 7 nodos: `YB_Car_Node grabador odom_corrector piloto puente vigilante vision_tag`, **cada uno una sola vez**. Si salen repetidos: `/root/parar.sh` y arrancar de nuevo (dos pilotos mandan `/cmd_vel` a la vez).
- Si `ros2` falla con `Structure needs cleaning`, usen la ruta absoluta `/usr/local/bin/ros2`.
- Video en vivo: `http://172.32.1.129:8081/video`. Tablero: `:8080`.

## 4. Prueba E1 → E2 (lo primero del jueves)

1. Carro **frente a E1**: hasta 2.5 m antes de la cruz, mirando al tag.
2. En el contenedor:
   ```bash
   source /opt/ros/humble/setup.bash; export ROS_DOMAIN_ID=8
   python3 /root/vigia.py E3 360       # manda «iniciar» y para con estop si va hacia E3
   grep -a "\[piloto\]" /root/carrito_run.log | sed -E 's/.*\]: //' | tail -40
   ```
3. Qué esperar:
   - `E1: lectura …` → como mucho 1–2 reintentos → intercambio.
   - `E2: lectura dx … dy …` cerca de `dy −2 cm` → intercambio OK.
4. Si E2 falla con `no llegó a (…) · obj [...] real [...]`: comparen los dos vectores. La articulación que difiere más de 2.5° es la culpable. Si es J6, ya se tolera hasta 12°.
5. `estop`: `ros2 topic pub --once /granprix/orden std_msgs/msg/String "{data: estop}"`. Para seguir tras una FALLA: `"{data: reset}"` (retoma en la estación cuyo tag ve).

## 5. Medir E2, E3 y E4 (cada brazo, ~20 min)

Las tres configuraciones del repo son plantillas (`sin_medir: true`): el programa no mueve el brazo
real con ellas. **E2 primero: traer el yaml que de verdad usa la Jetson** y compararlo:

```bash
scp jetson@172.32.1.130:~/eq02/hoy/estacion/config/estaciones_este_brazo.yaml estacion/config/E2_jetson.yaml
diff estacion/config/estaciones_E1.yaml estacion/config/E2_jetson.yaml   # ¿son distintos de verdad?
```

En la Jetson de cada estación, con el programa de estación **detenido** y dentro de `estacion/`
(si el repo no está ahí, copien `herramientas/medir_almacen.py`, `calibrar_cuna.py` y
`probar_almacen.py` a la carpeta que contiene `estacion/`):

```bash
N=3                                         # 2, 3 o 4
cp -n config/estaciones_E$N.yaml config/estaciones_este_brazo.yaml   # -n: no pisa uno ya medido
# 1) cuna: carrito con la cuna y un cubo, en 2-3 poses (cruz, +5 cm y -5 cm sobre el eje del dock).
#    Para cada pose escriban lo que da `ros2 topic echo /pit/medicion` (dx dy en m, dth en °).
python3 ../herramientas/calibrar_cuna.py --rol $N
# 2) bandejas (E2 y E3: almacén y recepción; E4: solo recepción; --caja si es una caja)
python3 ../herramientas/medir_almacen.py --rol $N --bandeja almacen      # no en E4
python3 ../herramientas/medir_almacen.py --rol $N --bandeja recepcion
# 3) revisar el yaml, BORRAR la línea `sin_medir: true` y probar
python3 ../herramientas/probar_almacen.py --rol $N --bandeja almacen
python3 -m estacion_eq02 --rol $N --brazo real --puerto-serie /dev/ttyUSB0 --probar
```

Qué mirar:
- `calibrar_cuna.py` imprime `residuo_mm` (debería ser < 10 mm) y `escala` (~1,0). Si no, la pose
  que escribieron no era la del carrito en ese momento: repitan.
- Para comparar, E1 quedó con `yaw_brazo_deg −16,9`, `correccion_cuna_mm [−14,6, 52,3]`,
  `z_cuna_mm 203,8`. Otra mesa puede dar otros valores, pero si salen 30 cm distintos algo está mal.
- `medir_almacen.py` avisa si las alturas de las ranuras varían > 8 mm (en E1 varían 14 mm: vale
  la pena repasar las ranuras 3 y 4 con `probar_almacen.py`).
- Al terminar, copien `config/estaciones_este_brazo.yaml` al repo como `estaciones_E$N.yaml` y hagan commit.
  El programa de estación usa `estaciones_este_brazo.yaml` por defecto si existe (ya no hace falta `--config`).

**Con cámara (opcional, después):** calibración mano-ojo con tablero 9×6 y `herramientas/vision/`;
los barridos de E1 y E2 están en `evidencia/vision_20261207/`.

## 6. Herramientas que se subieron

| Archivo | Qué hace |
|---|---|
| `herramientas/carrito/arrancar_practica.sh`, `parar.sh` | Arranca/para todo el stack del carro (dominio 8, parche de la SD) |
| `herramientas/carrito/vigia.py` | Manda `iniciar` (o `reset` con `RESET`) y hace estop al ir hacia la estación indicada, por tiempo, o al caer en FALLA |
| `herramientas/carrito/simular.sh` | Tanda simulada aislada (`ROS_DOMAIN_ID=77`, localhost) para probar el piloto **sin mover el carro** |
| `herramientas/carrito/diag_tag.py`, `ruido_tag.py` | Qué tags ve la cámara y la pose; ruido de la medición en reposo |
| `herramientas/carrito/sitecustomize.py` | Ignora metadatos de Python ilegibles (SD corrupta) |
| `herramientas/estacion/reiniciar_est2.sh`, `broker_eq02.py` | Reinicio seguro de E2; broker MQTT del equipo |
| `herramientas/vision/barrido.py`, `calib.py`, `captura_handeye.py` | Fotos de la mesa desde la muñeca con la pose de la brida |
| `estacion/config/estaciones_E1.yaml` … `estaciones_E4.yaml` | Configuración de cada brazo (en las Jetson se llama `estaciones_este_brazo.yaml`). Solo E1 está medida; E2–E4 dicen `sin_medir: true` |
| `herramientas/calibrar_cuna.py` (9 dic) | Calcula `yaw_brazo_deg`, `correccion_cuna_mm`, `z_cuna_mm` y `yaw_pinza_deg` midiendo la cuna en 2–3 poses del carrito |
| `herramientas/medir_almacen.py` (9 dic) | Mide almacén o recepción de cualquier estación (`--rol`, `--bandeja`, `--caja`) |
| `herramientas/simular_carrera_integrada.py` | Simula las 4 estaciones sin hardware con la ventana de acople real del carrito |

## 7. Problemas conocidos

- **Calibración de la cámara del carro.** `fx 352` y `fy 471` no son coherentes. La pose es estable en reposo (±0.1 cm) pero tiene errores sistemáticos de ~2 cm en `dy` según desde dónde mire. Calibrar con tablero mejoraría el acople.
- **E3** está OFFLINE (compartida): no se ha probado E2 → E3 → E4.
- **Reloj.** El contenedor del carro va unas 4 h adelantado (sin NTP).
- **E4:** nuestra estación no estaba corriendo y el brazo lo tiene el otro grupo.
