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

**Sospecha para revisar primero en E2:** `estaciones_E2.yaml` quedó, salvo `z_aproximacion_cuna_mm`,
idéntico a `estaciones_E1.yaml` (mismos 4 puntos de `almacen_mm`, mismo `correccion_cuna_mm`,
mismo `yaw_brazo_deg`). E1 y E2 son JetCobots distintos: es muy probable que el archivo de E2
se haya copiado del de E1 como punto de partida y no se haya llegado a remedir en su propia
mesa antes de salir del laboratorio. Esto explicaría por qué falló al poner el cubo en la cuna
el 7 de diciembre. **Antes de dar por buena la estación E2: correr `medir_almacen.py` en su
mesa real** (igual que con E1), no asumir que los números de hoy ya son de E2. Detalle y más
hallazgos de una simulación sin hardware en `PENDIENTES.md` punto 0.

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

## 5. Medir las posiciones de los cubos con la cámara del JetCobot (pendiente)

Lo urgente: **`estaciones_E2.yaml` tiene los puntos de almacén, recepción y `correccion_cuna` copiados de E1.** Por eso E2 no toma los B de donde están. Opciones:

- **Rápido (15 min por brazo, recomendado para el jueves):** `python3 ~/eq02/medir_almacen.py`, adaptado a E2 y E4. Se sostiene el brazo, se pone la pinza alrededor de cada cubo y se pulsa Enter. Así se midió E1, y funciona.
- **Con cámara (lo que pediste):** necesita calibrar la cámara de la muñeca.
  1. Imprimir un tablero de ajedrez (9×6, cuadros de 20 mm) y pegarlo plano en la mesa.
  2. Con la estación detenida, correr `herramientas/vision/captura_handeye.py` apuntando al tablero, desde unas 15 poses.
  3. Con eso se calculan intrínsecos y la pose cámara→brida (`cv2.calibrateCamera` + `cv2.calibrateHandEye`). Después cada cubo o marca se mide desde una foto alta: rayo de la cámara cortado con el plano de la mesa.
  
  Ya están los barridos de E1 y E2 (`evidencia/vision_20261207/`, con la pose de la brida en `poses.json`), listos para cuando exista la calibración. El intento del 7 de diciembre con el AprilTag de un cubo falló: el centrado perdía el tag.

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
| `estacion/config/estaciones_E1.yaml`, `estaciones_E2.yaml` | Configuración real de cada brazo (en las Jetson se llama `estaciones_este_brazo.yaml`) |
| `estacion/config/estaciones_E3.yaml`, `estaciones_E4.yaml` (8 dic) | Mismo formato, todavía SIN MEDIR (placeholder del template, con `z_cuna_mm` ya bajado 20 mm por lo que dice la simulación) — sobrescribir el jueves con `medir_almacen.py` |
| `herramientas/simular_carrera_integrada.py` (8 dic) | Simula una tanda completa (IK, estrategia y servicio reales, sin ROS ni mesa) para encontrar errores de lógica y comparar mitigaciones antes de gastar tiempo de laboratorio. Ver `PENDIENTES.md` punto 0 |

## 7. Problemas conocidos

- **Calibración de la cámara del carro.** `fx 352` y `fy 471` no son coherentes. La pose es estable en reposo (±0.1 cm) pero tiene errores sistemáticos de ~2 cm en `dy` según desde dónde mire. Calibrar con tablero mejoraría el acople.
- **E3** está OFFLINE (compartida): no se ha probado E2 → E3 → E4.
- **Reloj.** El contenedor del carro va unas 4 h adelantado (sin NTP).
- **E4:** nuestra estación no estaba corriendo y el brazo lo tiene el otro grupo.
