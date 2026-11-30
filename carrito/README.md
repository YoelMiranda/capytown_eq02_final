# carrito · paquete ROS 2 `capytown_granprix`

Corre en el Pi5 del Yahboom MicroROS-Pi5 (IP `192.168.50.102`). `ROS_DOMAIN_ID=20` y `ROS_LOCALHOST_ONLY=1`: ROS 2 vive dentro del carrito y todo lo que sale va por MQTT.

## Nodos

| Nodo | Qué hace | Algoritmo del reto |
|---|---|---|
| `vision_tag` | AprilTag 36h11 (pupil-apriltags), pose del carrito en el marco del dock (`/pit/medicion`), video por vuelta y video en vivo en `:8081` | Visión de tag, parte del registro |
| `piloto` | Máquina de estados (ESPERA, CUENTA, NAVEGANDO, ACOPLANDO, ESPERANDO, INTERCAMBIO, SALIENDO, FALLA, FIN) con tiempo límite. Planifica cada tramo (giro = atan2 − θ, distancia = hipotenusa), lo ejecuta con φ/ca y L/cd sobre la odometría, hace el acople fino (≤ 4 cm y 6°, 2 reintentos), la solicitud a la estación, el reset de `map → odom` y la recalibración de cd y ca con filtro exponencial y paso limitado | Planificador, ejecutor, estimador de calibración, reset de pose, acople fino, máquina de estados |
| `vigilante` | Único publicador de `/cmd_vel`. Manda cero si se pierde el broker 1,5 s, si hay bandera roja o si se pulsó E-stop | Vigilante |
| `puente` | Único nodo con red: ROS 2 ↔ MQTT y el Tablero de Pits en `:8080` (FastAPI) | Puente y web |
| `grabador` | `sensores.csv` a 10 Hz, `vueltas.csv`, `pits.csv`, `intervenciones.csv` y `mensajes.csv`. Republica la batería como `/battery_state` | Registro |
| `odom_corrector` | El de RC-0: `/odom_raw` → `/odom` con el radio y la separación calibrados | — |
| `carrito_simulado` | Reemplaza la placa y la cámara para probar sin hardware (`sim:=true`) | — |

El bag lo graba el launch con `ros2 bag record`. La evidencia de cada arranque queda en `~/granprix_evidencia/<fecha_hora>/`.

## Uso

```bash
./carrito/scripts/arrancar_carrito.sh                       # robot real
./carrito/scripts/arrancar_carrito.sh sim:=true broker:=localhost
./carrito/scripts/arrancar_carrito.sh sim:=true broker:=localhost exigir_broker:=false sin_turno:=true   # sin Race Control
```

Argumentos del launch: `sim`, `broker`, `exigir_broker`, `sin_turno`, `bag`, `params` (otro YAML) y `evidencia_base`.

## Marcos

- `map`: origen en la esquina de la zona de 2,8 × 2,8 m, con x hacia E2 e y hacia E4. Los docks están en (0,4; 0,4), (2,4; 0,4), (2,4; 2,4) y (0,4; 2,4).
- Marco del dock: origen en la cruz, x en el rumbo de llegada, y a la izquierda. Es el marco de la `pose` (dx, dy, dth) que va en la solicitud.

## Pit (secuencia)

1. Mide la pose con el tag (mediana de 5 lecturas). Si no lo ve, lo busca girando ±15°.
2. Con la pose medida y la del pit anterior, actualiza cd y ca (solo si el tramo fue limpio).
3. Resetea `map → odom` con la pose medida.
4. Si está fuera de 4 cm o 6°: va a la cruz (o retrocede) y alinea el rumbo, hasta 2 veces. Cada intento publica `evento` `reintento`, que no cuenta como intervención.
5. Publica la `solicitud` y espera el `resultado`. Si sale `ok=false`, reintenta.
6. Vuelve a medir, resetea y sale al siguiente dock.

Si algo falla dos veces, queda en FALLA y espera «Reset carrito» (1 intervención).

## Tablero (http://IP:8080)

Tiene los bloques que pide el reto:

- **Control:** Iniciar (solo con el turno, con cuenta 3-2-1), Reset carrito, Reiniciar vuelta, Declarar toque físico y el E-STOP rojo siempre visible.
- **Cronometraje:** cronómetro, vuelta n/4, última vuelta, mejor vuelta y delta. Sectores con los colores de la F1.
- **Estaciones:** estado de E1 a E4, tiempo de pit y error antes y después.
- **Carrito:** pieza, escalas, v, ω, batería, latencia y video en vivo.
- **Banderas.**
- **Intervenciones:** contador y bitácora.

## Pruebas

```bash
pytest carrito/capytown_granprix/test
```

Cubren la geometría (cámara → dock → map), el planificador y el acople, la convergencia de las escalas, el cronómetro con los colores, y que cada mensaje valida contra el contrato del curso.
