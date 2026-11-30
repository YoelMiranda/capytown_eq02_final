# Predicción firmada · equipo 02

Se entrega **antes** de la tanda oficial. Parámetros salidos de las vueltas de práctica.

| Parámetro del simulador | Valor | De dónde sale |
|---|---|---|
| Error real de escala, distancia (%) | | (cd de práctica − 1) × 100 |
| Error real de escala, giro (%) | | (ca de práctica − 1) × 100 |
| Ruido por tramo (%) | | |
| Ruido por giro (°) | | |
| Ruido de la medición con tag (cm) | | desviación de `/pit/medicion` con el carrito quieto |
| Paso de calibración α | 0,35 | `carrito.yaml` |
| Tolerancia de acople (cm) | 4 | reto |
| Tiempo de intercambio (s) | | medido en la estación |

Comando: `python herramientas/simular_prediccion.py --sd .. --sa .. --sdd .. --sth .. --tag .. --tswap ..`

| Predicción | Valor |
|---|---|
| Reintentos totales en la tanda | |
| Tiempo por vuelta (s) | |

Firmas: Yoel Miranda · Aaron Cruzado · Joaquín Rodríguez · Simón Contreras

Fecha:
