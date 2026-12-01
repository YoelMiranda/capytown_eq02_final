
# Pruebas fisicas - 01/12/2026

## PF-G2-001: Activacion de motores

- Robot: RosCar5.
- Script: prueba_fisica_g2.py.
- Velocidad ordenada: 0.04 m/s.
- Duracion programada: 1 segundo.
- Pulso completado segun terminal.

## PF-G2-002: Circuito autonomo reducido

- Script: prueba_circuito_g2.py.
- Algoritmo: ControlLazoCerrado.
- Sensor: /odom_raw.
- Actuador: PuenteMotores.
- Lado del circuito: 0.30 m.
- Recorrido nominal: 1.20 m.
- Velocidad lineal maxima: 0.06 m/s.
- Velocidad angular maxima: 0.30 rad/s.
- Tolerancia odometrica: 2.5 cm.

| Tramo | Objetivo X,Y (m) | Error odometrico |
|-------|------------------|------------------|
| 1 | 0.30, 0.00 | 2.42 cm |
| 2 | 0.30, 0.30 | 2.23 cm |
| 3 | 0.00, 0.30 | 2.39 cm |
| 4 | 0.00, 0.00 | 2.21 cm |

- Tramos completados: 4/4.
- Error promedio: 2.3125 cm.
- Error maximo: 2.42 cm.
- Resultado: APROBADO EN NAVEGACION ODOMETRICA.

### Observaciones presenciales

El robot completo el circuito fisicamente.
Presento pequenas desviaciones durante el recorrido
y realizo correcciones autonomas de trayectoria.

### Limitaciones

Los errores registrados proceden de la odometria.
Falta medicion independiente sobre el suelo.
No se utilizaron AprilTags ni intercambio de piezas.
No se valido la orientacion final.
No corresponde a una carrera oficial completa.


## PF-G2-003: Circuito autonomo de 1 metro

Fecha: 01/12/2026
Robot: RosCar5
Equipo: G2 S-004

- Algoritmo: ControlLazoCerrado.
- Script: prueba_circuito_g2.py.
- Lado: 1 metro.
- Recorrido nominal: 4 metros.
- Velocidad lineal maxima: 0.06 m/s.
- Velocidad angular maxima: 0.30 rad/s.
- Tolerancia: 2.50 cm.

| Tramo | Error odometrico |
|-------|------------------|
| 1 | 2.25 cm |
| 2 | 2.47 cm |
| 3 | 1.84 cm |
| 4 | 2.47 cm |

- Tramos completados: 4/4.
- Error promedio: 2.2575 cm.
- Error maximo: 2.47 cm.
- Resultado: COMPLETADO CON OBSERVACIONES.

Observaciones:
- Se reporto una intervencion fisica accidental.
- Se observaron irregularidades durante un giro.
- El controlador continuo hasta completar el circuito.
- La prueba no acredita autonomia sin intervenciones.
- Falta medir el error fisico con una referencia externa.


## PF-G2-004: Circuito de 2 metros

Fecha: 01/12/2026
Robot: RosCar5

- Navegacion fisica iniciada correctamente.
- Comportamiento favorable observado por el operador.
- Prueba interrumpida por espacio fisico insuficiente.
- Se detecto un fallo de parada mediante Ctrl+C.
- ROS invalido el contexto antes de publicar velocidad cero.
- Robot detenido posteriormente.

Resultado: PRUEBA PARCIAL.
Incidencia critica: corregir parada de emergencia.
No repetir hasta solucionar el fallo de seguridad.


## PF-G2-005: Circuito completo de 2 metros

Fecha: 01/12/2026
Equipo: G2 S-004
Robot: RosCar5

- Script: prueba_circuito_g2.py.
- Algoritmo: ControlLazoCerrado.
- Sensor: /odom_raw.
- Lado: 2 metros.
- Recorrido nominal: 8 metros.
- Velocidad lineal maxima: 0.06 m/s.
- Velocidad angular maxima: 0.30 rad/s.
- Tolerancia odometrica: 2.5 cm.

| Tramo | Error odometrico |
|-------|------------------|
| 1 | 2.29 cm |
| 2 | 2.40 cm |
| 3 | 2.41 cm |
| 4 | 2.23 cm |

- Tramos completados: 4/4.
- Error promedio: 2.3325 cm.
- Error maximo: 2.41 cm.
- Resultado: CIRCUITO COMPLETADO.

Correcciones realizadas:
- Manejo de interrupciones de ROS mediante
  SignalHandlerOptions.NO.
- Contexto ROS permanece activo ante Ctrl+C,
  comprobado mediante prueba sin motores.

Limitaciones:
- Pendiente validar parada de emergencia fisica.
- Pendiente verificar error mediante medicion externa.
- No se utilizaron AprilTags ni intercambio de piezas.
- No se valido la orientacion final.


## PF-G2-006: Reconocimiento visual

Fecha: 01/12/2026
Robot: RosCar5

- Apertura de camara ejecutada.
- Diagnostico visual: SIN_TAG.
- Motores desactivados.
- Resultado: DETECCION NO CONSEGUIDA.
- Se prepara visor independiente en tiempo real.


## PF-G2-007: Reconocimiento exitoso de AprilTag

Fecha: 01/12/2026
Robot: RosCar5
Equipo: G2 S-004

- Script: visor_apriltag_g2.py.
- Familia: tag36h11.
- ID detectado: 4.
- Hamming: 0.
- Detecciones consecutivas exitosas.
- Motores desactivados.
- Resultado: RECONOCIMIENTO VISUAL EXITOSO.

Observacion:
El diagnostico anterior solicitaba ID 2,
mientras la etiqueta presente era ID 4.

Pendiente: validar estimacion de pose y acople.


## PF-G2-008: Diagnostico de acople visual

Fecha: 01/12/2026
Robot: RosCar5
Estacion: 4

- AprilTag reconocido correctamente.
- Hamming: 0.
- Se corrigio el ID solicitado de 2 a 4.
- Diagnostico favorable reportado por el operador.
- Pendiente registrar valores numericos de pose.
- Pendiente acople fisico mediante PID.


## PF-G2-009: PID conectado a vision real

Fecha: 01/12/2026
Robot: RosCar5
Estacion: 4

- Script: prueba_pid_visual_g2.py.
- Deteccion y estimacion de pose exitosas.
- DX aproximado: 21.17 cm.
- DY aproximado: -0.64 cm.
- Error angular aproximado: -2.18 grados.
- Estado: FUERA_DE_RANGO.
- Velocidad lineal: 0 m/s.
- Velocidad angular: 0 rad/s.
- Mediciones visuales estables.
- Bloqueo por distancia maxima funcionando.
- Motores desactivados durante todo el ensayo.

Resultado: PROTECCION DE RANGO VALIDADA.

Pendiente:
- Validar escala y signos de la pose.
- Validar correcciones dentro del rango.
- Validar parada fisica de emergencia.
- Ejecutar acople autonomo fisico.


## PF-G2-010: Respuesta del PID a vision real

Fecha: 01/12/2026
Robot: RosCar5
Estacion: 4

- Reconocimiento continuo de AprilTag.
- Estimacion dinamica de pose.
- Correccion lineal observada: -0.04 m/s.
- Correccion angular maxima: 0.20 rad/s.
- Correcciones angulares intermedias observadas.
- Bloqueo lineal ante desalineacion.
- Velocidades cero fuera del rango permitido.
- Velocidades cero ante perdida del AprilTag.
- Motores desactivados durante el diagnostico.

Resultado: PID VISUAL FUNCIONAL EN DIAGNOSTICO.

Pendiente:
- Validar signos y escala de coordenadas.
- Validar parada fisica de emergencia.
- Ejecutar estacionamiento autonomo real.


## PF-G2-011: Reconocimiento de posicion de acople

Fecha: 01/12/2026
Robot: RosCar5
Estacion: 4

- DX representativo: 0.40 cm.
- DY representativo: -2.52 cm.
- Error angular: -1.42 grados.
- Error total estimado: 2.55 cm.
- Estado: ACOPLADO.
- Velocidades V y W iguales a cero.
- Correcciones angulares en ambos sentidos.
- Bloqueo por perdida del AprilTag confirmado.
- Manejo de interrupciones actualizado en
  prueba_pid_motor.py.

Resultado: POSICION DE ACOPLE RECONOCIDA.

Limitaciones:
- Motores desactivados durante el ensayo.
- Escala fisica pendiente de validacion.
- Avance positivo pendiente de comprobar.
- Parada fisica de emergencia pendiente.


## PF-G2-012: Validacion de cancelacion manual

Fecha: 01/12/2026
Robot: RosCar5

- Cancelacion mediante Ctrl+C durante un giro.
- Angulo antes de cancelar: 55 grados.
- Contexto ROS conservado durante la parada.
- Sin excepciones de publicacion.
- Parada fisica confirmada por el operador.

Resultado: CANCELACION MANUAL EXITOSA.

Pendiente: validar parada ante perdida
de comunicacion o caida del proceso.


## PF-G2-013: Estimacion directa de pose

Fecha: 01/12/2026
Estacion: 4
Robot: RosCar5

- Z estimada: 27.78 cm.
- X estimada: -2.79 cm.
- Angulo estimado: 3.95 grados.
- Mediciones consecutivas estables.
- Deteccion visual exitosa.
- Motores desactivados.
- Pendiente comparar con medicion fisica.


## PF-G2-014: Verificacion de escala visual

Fecha: 01/12/2026
Estacion: 4

Mediciones utilizando una misma imagen:

| Tamano configurado | Distancia Z |
|-------------------|-------------|
| 2.8 cm | 19.72 cm |
| 4.0 cm | 28.18 cm |
| 5.0 cm | 35.22 cm |
| 6.0 cm | 42.26 cm |

- Angulo constante: 3.27 grados.
- Respuesta proporcional de la escala.
- Motores desactivados.
- Pendiente medir tamano real del AprilTag.
- Calibracion metrica definitiva pendiente.


## PF-G2-015: Ajuste de escala visual

- Estacion: 4.
- Tamano anterior: 2.8 cm.
- Tamano provisional corregido: 7.7 cm.
- Referencia: ancho del Motorola Moto G77.
- Medicion aproximada del operador.
- Pendiente validacion metrica definitiva.


## PF-G2-016: Control visual bidireccional

Fecha: 01/12/2026
Estacion: 4
Script: estacionamiento_g2.py

- Tamano provisional del tag: 7.7 cm.
- Avance positivo: 0.020 m/s.
- Retroceso: -0.020 m/s.
- Giros en ambos sentidos: +/-0.100 rad/s.
- Bloqueo fuera de rango confirmado.
- Perdida de pose detectada correctamente.
- Motores desactivados durante el ensayo.

Resultado: CONTROL VISUAL BIDIRECCIONAL VALIDADO.
Pendiente: aproximacion fisica limitada.
Escala metrica definitiva pendiente.

