# CapyTown eq02 · GranPrix Delivery Semiautónomo

Reto final de CapyTown · Robótica 2026-II · Universidad ESAN · sección S-003.

| | |
|---|---|
| Integrantes | Yoel Miranda Trinidad, Aaron Cruzado, Joaquín Rodríguez, Simón Contreras |
| Equipo | 02 |
| IP del carrito | `192.168.50.102` |
| Tablero de Pits | http://192.168.50.102:8080 (video en vivo en el puerto 8081) |
| `ROS_DOMAIN_ID` | 20, con `ROS_LOCALHOST_ONLY=1` |
| Sensores usados | Encoders (odometría corregida con `odom_corrector` de RC-0), IMU, cámara (AprilTag). LiDAR: no se usa |
| Odometría visual | No (el bono queda como mejora opcional) |
| Altura de la cuna | **POR MEDIR** (entre 9 y 12 cm; se declara aquí) |
| Tag de entrega | `v1.0-final` |

## Qué hay en el repositorio

| Carpeta | Qué es |
|---|---|
| [`carrito/`](carrito/README.md) | Paquete ROS 2 `capytown_granprix` del Pi5: visión de tag, piloto (máquina de estados, pit y recalibración), vigilante, puente MQTT, tablero web, grabador y un carrito simulado |
| [`estacion/`](estacion/README.md) | Programa de estación `estacion_eq02` (un solo programa, rol 1 a 4) para las Jetson de los JetCobot |
| `deploy.sh` | Despliega la estación en una Jetson (rol por IP, venv y servicio systemd) |
| [`herramientas/`](herramientas) | Validador de evidencia, simulador para la predicción firmada y copia de evidencia |
| [`docs/`](docs) | Plantillas de la predicción firmada y del informe |
| `evidencia/` | Aquí se copia la evidencia de la tanda oficial |
| `vendor/granprix` | Repositorio del curso como submódulo, **sin modificar** |
| [`DECISIONES.md`](DECISIONES.md) | Cómo resolvimos las diferencias entre el reto y el repositorio del curso |
| [`PENDIENTES.md`](PENDIENTES.md) | Lo que falta medir y probar con el hardware |

## Arranque rápido

```bash
git clone --recurse-submodules https://github.com/YoelMiranda/capytown_eq02_final.git
cd capytown_eq02_final

# pruebas (sin ROS ni hardware)
pip install -r estacion/requirements-dev.txt pydantic
pytest

# carrito (en el Pi5)
pip install -r carrito/capytown_granprix/requirements.txt --break-system-packages
./carrito/scripts/arrancar_carrito.sh

# estación (en cada Jetson)
./deploy.sh                      # rol según la IP .21 a .24
```

### Probar todo en una laptop sin hardware

Hacen falta ROS 2 y Mosquitto (`sudo apt install mosquitto`).

```bash
# 1) Race Control del curso
cd vendor/granprix/pc-race && pip install -e . && GRANPRIX_MQTT_HOST=localhost pc-race
# 2) las cuatro estaciones con brazo simulado
for n in 1 2 3 4; do (cd estacion && python -m estacion_eq02 --rol $n --brazo simulado --broker localhost &); done
# 3) el carrito simulado
./carrito/scripts/arrancar_carrito.sh sim:=true broker:=localhost
# 4) en el tablero del juez (http://127.0.0.1:8080) creen una tanda con el equipo 2 y pasen a carrera;
#    en el tablero del carrito pulsen «Iniciar». Si Race Control usa el 8080, cambien
#    GRANPRIX_API_PORT=8090 para el del juez.
```

## Predicción firmada

```bash
python herramientas/simular_prediccion.py --sd <error distancia %> --sa <error giro %>
```

Copien los reintentos y el tiempo por vuelta de «Pit con reset y recalibración» en [`docs/prediccion_firmada.md`](docs/prediccion_firmada.md).
