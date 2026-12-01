# GranPrix - Grupo 2 - S-004
## Avances del 1 de diciembre de 2026

### 1. Objetivo

Implementar y validar el desplazamiento autonomo
del RosCar5 mediante odometria, control en lazo
cerrado, reconocimiento AprilTag y PID visual.

### 2. Tecnologias utilizadas

- Python
- ROS 2 Humble
- Docker
- OpenCV
- AprilTag
- Raspberry Pi 5
- Control PID
- Odometria
- MQTT

### 3. Implementaciones realizadas

- Control de navegacion en lazo cerrado.
- Correccion automatica de trayectoria.
- Compensacion odometrica.
- Integracion experimental del PID visual.
- Reconocimiento de estaciones mediante AprilTag.
- Estimacion de distancia y orientacion.
- Control visual de avance, retroceso y giro.
- Proteccion por perdida de referencia visual.
- Cancelacion manual mediante Ctrl+C.
- Programa experimental de aproximacion autonoma.

### 4. Archivos principales

| Archivo | Funcion |
|---|---|
| carrito/control_odometria/control_lazo_cerrado.py | Control de trayectoria |
| navegacion_cerrada.py | Navegacion autonoma |
| odom_compensada.py | Compensacion odometrica |
| carrito/carrera.py | Integracion con la carrera |
| carrito/maquina_pit/coordinador_pit.py | Coordinacion del acople |
| carrito/test_integracion_g2.py | Pruebas de integracion |
| pid_acople.py | Control PID visual |
| controlador_real.py | Integracion con ROS |
| granprix_real.py | Ejecucion principal |
| prueba_fisica_g2.py | Prueba de motores |
| prueba_circuito_g2.py | Circuitos fisicos autonomos |
| visor_apriltag_g2.py | Reconocimiento visual |
| prueba_pid_visual_g2.py | Validacion del PID visual |
| estacionamiento_g2.py | Diagnostico de estacionamiento |
| acople_fisico_g2.py | Aproximacion fisica experimental |
| BITACORA_FISICA_G2.md | Registro de pruebas |

### 5. Resultados fisicos de navegacion

| Circuito | Tramos completados | Distancia nominal | Error odometrico promedio |
|---|---:|---:|---:|
| Cuadrado de 30 cm | 4/4 | 1.2 m | 2.31 cm |
| Cuadrado de 1 m | 4/4 | 4.0 m | 2.26 cm |
| Cuadrado de 2 m | 4/4 | 8.0 m | 2.33 cm |
| TOTAL | 12/12 | 13.2 m | 2.30 cm |

Los errores corresponden a mediciones odometricas,
no a mediciones externas de posicion absoluta.

Durante el circuito de 1 metro hubo una intervencion
manual accidental que debe considerarse al evaluar
el resultado.

### 6. Pruebas automatizadas

- 42 pruebas consideradas.
- 41 pruebas aprobadas.
- 1 prueba omitida por incompatibilidad del entorno.
- 0 pruebas fallidas.

Estos resultados corresponden a la bateria ejecutada
antes de incorporar los ultimos scripts de acople.

### 7. Validacion visual

Se detecto correctamente el AprilTag ID 4,
con Hamming igual a cero.

Se verificaron las siguientes respuestas del PID:

| Comportamiento | Velocidad lineal | Velocidad angular |
|---|---:|---:|
| Avance | 0.020 m/s | 0.100 rad/s |
| Retroceso | -0.020 m/s | -0.100 rad/s |
| Correccion angular | 0.000 m/s | +/-0.100 rad/s |
| Fuera de rango | 0.000 m/s | 0.000 rad/s |

Las respuestas fueron verificadas con la camara real
y los motores desactivados.

El tamano provisional del AprilTag es 0.077 m.
La calibracion metrica definitiva sigue pendiente.

### 8. Seguridad

- Verificacion de disponibilidad de odometria.
- Validacion de vigencia de las mediciones.
- Verificacion de publicadores de cmd_vel.
- Limites de velocidad.
- Watchdog del puente de motores.
- Cancelacion ante perdida de referencia.
- Correccion del manejo de Ctrl+C.

Durante una prueba inicial de 2 metros se detecto
un problema de cancelacion por cierre prematuro
del contexto ROS.

Se corrigio el manejo de senales y posteriormente
se confirmo fisicamente la parada manual.

La proteccion ante una desconexion completa de ROS
o caida del proceso sigue pendiente de validacion.

### 9. Aproximacion autonoma experimental

Se implemento acople_fisico_g2.py con:

- Velocidad maxima de 0.02 m/s.
- Velocidad angular maxima de 0.10 rad/s.
- Limite odometrico de 10 cm.
- Tiempo maximo de movimiento de 5 segundos.
- Validacion de la pose inicial.
- Cancelacion ante perdida de la etiqueta.

Se verifico el arranque del programa dentro de Docker
y el bloqueo de posiciones iniciales fuera del rango.

La aproximacion fisica no llego a ejecutarse debido
a las restricciones de alineacion inicial.

Se identifico una diferencia de altura entre el
AprilTag y la camara que requiere revisar el montaje
y el modelo geometrico.

### 10. Estado final

COMPLETADO:

- Navegacion autonoma fisica.
- Circuitos cuadrados de 30 cm, 1 m y 2 m.
- Control de trayectoria en lazo cerrado.
- Deteccion de AprilTag.
- Estimacion de pose.
- Control PID visual en diagnostico.
- Cancelacion manual fisica.
- Integracion experimental con ROS.
- Registro de resultados.

PENDIENTE:

- Calibracion metrica definitiva de la camara.
- Compensacion geometrica del montaje de la etiqueta.
- Aproximacion autonoma motorizada.
- Acople completo con estaciones.
- Integracion fisica de la carrera completa.

### 11. Conclusion

Se valido fisicamente el desplazamiento autonomo
del RosCar5 mediante control en lazo cerrado,
completando 12 tramos de navegacion con una distancia
nominal acumulada de 13.2 metros.

Tambien se implemento el sistema experimental de
estacionamiento mediante vision artificial y PID,
validando sus respuestas de control sin motores.

El proyecto queda preparado para continuar con
la calibracion geometrica y el acople fisico.

Grupo 2 - S-004
01/12/2026
