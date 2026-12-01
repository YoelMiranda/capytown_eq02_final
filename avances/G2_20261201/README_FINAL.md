# GranPrix · RosCar5 · paquete integrado posterior al paso 101

**Estado: candidato de integración, no certificado para competición.** No ejecuta motores por defecto. La copia base es FINALS004_actual.zip recibida el 26/11/2026. Las dos calibraciones originales permanecen idénticas. Se preservan logs, fuentes, tags, simulador, PC-Race y copias anteriores. Las modificaciones anteriores al paso 101 están en el ZIP y las versiones inmediatamente anteriores a esta integración se guardan en `respaldo_paso101/`. No se ha cambiado el contrato del curso, ni sus límites, ni los archivos de PC-Race.

## 1. Instalar sin sobrescribir

Descargar `FINALS004_final.zip` en Windows. Desde **PowerShell de Windows**, no desde VNC:

```powershell
scp "$HOME\Downloads\FINALS004_final.zip" pi@10.42.0.1:/home/pi/FINALS004_final.zip
```

Desde la terminal de la Raspberry Pi (`pi@roscar5:~ $`):

```bash
docker cp /home/pi/FINALS004_final.zip ros2_dev:/tmp/FINALS004_final.zip
docker exec ros2_dev python3 -m zipfile -t /tmp/FINALS004_final.zip
docker exec ros2_dev bash -c 'test ! -e /root/FINALS004_final && python3 -m zipfile -e /tmp/FINALS004_final.zip /root'
docker exec -it -w /root/FINALS004_final ros2_dev bash
```

El proyecto `/root/FINALS004` permanece intacto. Los comandos anteriores no mueven el robot. No borrar la copia anterior. No restaurar el respaldo salvo necesidad.

## 2. Primera verificación conjunta (SIN MOVIMIENTO)

```bash
python3 -m unittest carrito.test_integracion carrito.maquina_pit.test_maquina_pit carrito.control_odometria.test_reset_recalibracion test_seguridad_real test_paquete_final -v
python3 -u granprix_real.py --diagnostico --id 2 --tamano 0.028
```

El primer comando usa mocks para hardware, no publica a ROS. En Python 3.10 la prueba de contrato PC-Race puede omitirse por StrEnum; no actualizar Python del contenedor. El segundo abre cámara/ROS/HTTP en modo de supervisión y termina solo aproximadamente a los 12 segundos. Colocar el tag visible, pero no es necesario mover el robot. Revisar el JSON `DIAGNOSTICO`, los CSV, el log y la disponibilidad de los sensores. El tamaño de 2.8 cm es el marcador de práctica medido por el usuario; carrera oficial: 6 cm. La IP 10.42.0.1 corresponde a la conexión de desarrollo anterior, no a la IP oficial.

Para abrir el tablero continuamente sin mover el robot:

```bash
python3 -u granprix_real.py --id 2 --tamano 0.028
```

Abrir http://10.42.0.1:8080 si la red de desarrollo sigue igual. Ctrl+C para cerrar. Para verificar grabación real de video y bag durante 12 s SIN MOVIMIENTO (no es evidencia oficial):

```bash
python3 -u granprix_real.py --prueba-evidencia --id 2 --tamano 0.028
```

Revisar `evidencias/prueba_evidencia_.../`, `ros2 bag info` y `video_estado.json`; medir cuadros reales / duración. El escritor no inventa cuadros para llegar a 15 fps. El sensor `/battery` conserva valor original; no se inventa el voltaje para `/battery_state`. Si el driver no publica `/battery_state`, se necesita confirmar sus unidades y crear un adaptador con el tipo oficial. `/odom` se replica desde el mensaje original `/odom_raw` solo si no existe otro publicador. `/pit/medicion` y `/pit/calibracion` se publican como String JSON; confirmar los tipos exigidos por el repositorio general.

## 3. Pruebas físicas pendientes (no ejecutar en bloque)

- Sin movimiento: `python3 validar_pose_real.py --tamano 0.028 --id 2` verifica a distancias medidas con regla. Después repetir con tag oficial 6 cm, incluyendo 28 cm, distintos ángulos y desplazamientos; validar los signos y offsets físicos x/y del montaje. `solvePnP` utiliza K/dist originales, no corrige una calibración intrínseca incorrecta. Criterio preliminar del diagnóstico: error <=2 cm, ángulo <=3° y detección >=80%; el requisito final del curso es norma de posición <=4 cm y ángulo <=6° medidos externamente.
- **PUEDE MOVER EL ROBOT:** `validacion_fisica.py` prepara pruebas locales de recta, giro, watchdog y acople. Por defecto solo muestra el plan. No usar `--ejecutar` hasta que el operador confirme zona libre, parada física, ningún otro publicador y, para watchdog, ruedas elevadas de manera segura. Las pruebas son cortas y limitadas. Comprobar también el timeout independiente del firmware al perder el proceso/PC, no solo el watchdog de Python. Para acople, validar primero pose y signos; no probar bajo la mesa ni cerca del brazo. No se comunica con estaciones ni Race Control. No es una autorización para carrera.
- Verificar rectas de 2 m y giros repetibles solo si las mediciones reales previas no bastan; `ca=.8074` y `cd=1` siguen siendo provisionales. Validar parada física, cámara, cuna y LiDAR. No usar el resultado simulado como evidencia física.
- Probar el adaptador real de las estaciones con el guardián del curso. `estacion/app_equipo/fabrica.py` entrega la estrategia existente para E1–E4. El ZIP no contiene el supervisor/puerto físico, geometría oficial `dock_frames.yaml`, `deploy.sh` ni el validador del repositorio general; no inventar posiciones de articulaciones. El contrato que viene en el proyecto indica que el equipo NO accede directamente al brazo o broker de estación. Ajustar la firma de fábrica al puerto real cuando esté disponible. No instalar la estación simulada como brazo oficial.
- Confirmar equipo NN, credenciales, WiFi, IP, ROS_DOMAIN_ID y ROS_LOCALHOST_ONLY con el docente y el agente micro-ROS. La configuración observada del robot es dominio 20; no cambiarla unilateralmente. Sincronizar el reloj del host con el servidor 192.168.50.10. `python3 reloj_oficial.py` mide el offset y un límite conservador; no modifica la hora. NTP común debe estar dentro de 50 ms, y el modo oficial bloquea si no hay una medición reciente válida.

## 4. Modo oficial: bloqueado hasta verificaciones reales

No hay archivo `configuracion_oficial.json` aprobado. La plantilla `configuracion_oficial.example.json` está deliberadamente incompleta: equipo, offsets, hashes y verificaciones pendientes. Completar solo después de pruebas físicas reales. Las huellas SHA-256 se obtienen con `sha256sum calibracion_camara.json calibracion_roscar5.json`. Si se cambia una calibración, revalidarla. El ejecutable exige `--oficial`, equipo explícito, broker oficial, configuración aprobada, dominio/localhost correctos, reloj reciente válido, turno, bandera verde, cámara, odometría, evidencia y un clic autorizado en Iniciar seguido de 3 segundos de cuenta regresiva. El acceso web oficial usa clave de sesión impresa en consola; distribuir solo al equipo. No es TLS; usar exclusivamente en red de confianza. El video se permite solo con turno vigente y clave; no se transmite por MQTT.

**La ejecución oficial puede mover el robot; no ejecutarla hasta completar las comprobaciones.**

- E-STOP, pérdida de autorización, rojo, watchdog, odometría caducada y fallo del registro detienen y enclavan el controlador. No se reanuda automáticamente después de rojo o fallo. El paro de software no sustituye el paro físico.
- Los controles `Reset carrito` y `Reiniciar vuelta` registran una intervención y solicitan una parada enclavada. No se implementa recuperación automática ni reinicio de vuelta sobre un intercambio incierto; requiere acordar protocolo de recuperación con el juez y comprobar físicamente la pieza. Este es un requisito funcional pendiente, no un reinicio automático terminado.
- La bandera/turno provienen del contrato incluido. El tópico de estado propio `granprix/eqNN/estado` se usa para Last Will/ONLINE/OFFLINE y debe verificarse con el broker real. La publicación QoS1 aceptada por Paho significa encolado, no entrega confirmada por el destinatario; el pit espera el resultado. La sonda SUBACK de 0.5 s mide ida y vuelta a broker, no latencia de cada comando. El watchdog de 250 ms es una decisión conservadora previa, no una garantía física.

## 5. Evidencias y entrega

- `evidencias/<modo>_<hora>/`: `sensores.csv` (objetivo 10 Hz), `vueltas.csv`, `pits.csv`, `intervenciones.csv`, `mensajes.csv`, `videos/lapNN.mp4`, `bags/tanda/`, estado de registros y video. Campos vacíos = dato no disponible; `valida` se calcula localmente al completar el núcleo, no es decisión del juez. No se inventan intervenciones del juez ni mediciones. Los controles web y declaraciones locales quedan en la bitácora; los eventos del juez se deben reconciliar con Race Control al cierre. El cronómetro y sectores locales se muestran en web; ranking oficial independiente.
- Verificar tasas de grabación y sensores, video real por vuelta y todas las filas con el validador oficial cuando esté disponible. El modo de prueba y el simulador nunca se presentan como evidencia de tanda.
- Pendiente entrega académica: completar equipo/integrantes, IP y altura medida de la cuna en README; incorporar `vendor/granprix` oficial sin alterarlo; probar `deploy.sh` en las 4 Jetson; predicción firmada en el simulador oficial del docente; informe.pdf de 2 páginas tras la tanda real; tag `v1.0-final`. No generar resultados físicos ficticios.

## 6. Pruebas realizadas fuera del robot

Consultar `PRUEBAS_PAQUETE_FINAL.txt`. Son pruebas de núcleo, simulación y dobles de ROS/MQTT, matemática sintética de pose, CSV, watchdog y HTTP local. No se ha ejecutado la cámara, Paho contra el broker, ROS 2, rosbag o el brazo de este entorno. Los 37 tests anteriores del núcleo pasan, siete de seguridad y nueve nuevos (53 en total). La calibración física y la compatibilidad final solo se comprueban en el RosCar5.
