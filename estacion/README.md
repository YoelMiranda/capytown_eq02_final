# estacion · programa `estacion_eq02`

Un solo programa con el rol por parámetro. Corre en la Jetson de cada JetCobot (`.21` a `.24`).

| Rol | Estación | Qué hace |
|---|---|---|
| 1 | E1 · largada | Toma A del almacén y la deja en la cuna. Mientras espera, deja A agarrada sobre la cuna |
| 2 | E2 · pit 1 | Saca A de la cuna a la bandeja de recepción y pone B |
| 3 | E3 · pit 2 | Saca B y pone C |
| 4 | E4 · meta | Saca C a la bandeja de recepción |

La posición de la cuna se compensa con la pose (dx, dy, dth) que mide el carrito: `geometria.py` la lleva del marco del dock al del brazo, y la IK del parcial (`ik.py` sobre la FK verificada `fk.py`) da los ángulos.

## Archivos

| Archivo | Qué es |
|---|---|
| `estacion_eq02/estrategia.py` | `EstrategiaDeCambio.cambiar(pose, pieza_trae)`, con la interfaz del curso |
| `estacion_eq02/servicio.py` | MQTT, estados (LIBRE, ESPERANDO, CAMBIANDO, LISTA, OFFLINE por Last Will), validación de la solicitud, freno con bandera roja o sin broker > 3 s |
| `estacion_eq02/geometria.py` | Pose del carrito → cuna en el marco del brazo |
| `estacion_eq02/brazo.py`, `ik.py`, `fk.py` | Del parcial: pymycobot con candado y brazo simulado, IK Levenberg-Marquardt y FK |
| `config/estaciones.yaml` | Puntos de cada estación (almacén, recepción, cuna, reposo). **Medir en la mesa** |
| `systemd/granprix-estacion.service` | Plantilla que instala `deploy.sh` |

## Uso

```bash
./deploy.sh                                   # desde la raíz del repo, en la Jetson
cd estacion
python -m estacion_eq02 --rol 2                                    # a mano, brazo real
python -m estacion_eq02 --rol 2 --brazo simulado --broker localhost --turno abierto
python -m estacion_eq02 --rol 1 --probar                           # un cambio con pose (0,0,0), sin MQTT
```

Los contadores del almacén y de la recepción se guardan en `~/.granprix_estacion_N.json` (sobreviven a un reinicio) y vuelven a cero cuando Race Control abre una tanda nueva.

## Pruebas

```bash
pytest estacion/tests
```
