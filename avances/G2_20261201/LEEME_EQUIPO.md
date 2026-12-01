# GranPrix — versión integrada de desarrollo

**Estado: simulación funcional, no lista para la tanda física.** Este ZIP reúne el repositorio del profesor sin editar sus archivos originales, los scripts RC-1 de `exp_recta_v2` (conservados como referencia) y los módulos desarrollados. No es el tag `v1.0-final` oficial. No sustituye las plantillas del curso.

## 1. En Windows

Extrae el ZIP a una carpeta distinta de tu avance anterior. Abre PowerShell en la carpeta `GranPrix-main` que contiene este documento. No copies archivos manualmente. Utiliza Python 3.12, ya instalado en tu equipo.

```
py -3.12 -m unittest carrito.maquina_pit.test_maquina_pit carrito.control_odometria.test_reset_recalibracion carrito.test_integracion -v
```

Se esperan 37 pruebas correctas si está instalado pydantic 2. Si solo se omite `test_contrato_original` por falta de pydantic, instala `py -3.12 -m pip install "pydantic>=2.6,<3"` y repite. Los módulos matemáticos no requieren ROS, cámara, broker ni dependencias externas.

```
py -3.12 -m carrito.simulacion --equipo 2 --cd-real 0.98 --ca-real 0.98
```

Equipo 2 es un ejemplo modificable. Debe terminar `FIN, 4/4 vueltas, 16 pits` en la planta simplificada. Los archivos de `resultados_simulados/` son explícitamente de simulación. Abre `resultados_simulados/tablero_simulado.html` para reproducir el recorrido. No conectar al carrito ni usar `cuadrado_controller.py` antiguo para la carrera.

## 2. Mapa de módulos

- `carrito/control_odometria/`: ruta, planificador, ejecutor temporal en lazo abierto, navegación, calibrador, reset map→odom y recalibración por tramo. `core_cuadrado.py` y `cuadrado_controller.py` son los originales RC-1, no se ejecutan en el flujo nuevo.
- `carrito/camara_apriltag/`: reutiliza `estacion/herramientas/herramienta_apriltag.py` para filtrar ID y transformar pose aproximada. Para comprobar imágenes se requieren las dependencias originales de la herramienta. La simulación integral usa pose sintética perfecta, no procesa imágenes.
- `carrito/maquina_pit/`: control proporcional, dos reintentos completos, máximo 10 s, solicitud V1 y espera resultado, medición final y confirmación del reset.
- `carrito/carrera.py`: conecta los módulos, arranca en E1, ejecuta 4 vueltas E1→E2→E3→E4→E1, registra el estado, las escalas y emite mensajes de contrato V1. Cada vuelta comprende 4 pits (E1 carga, E2 y E3 cambio, E4 descarga); el retorno vacío cierra la vuelta, la siguiente carga E1 comienza la próxima. El último retorno no carga una pieza extra.
- `estacion/app_equipo/`: estrategia de cuatro roles y puerto lógico de retirar/colocar; brazo simulado. El adaptador real debe implementar este puerto con la interfaz oficial del curso. No incluye cinemática, MoveIt2 ni posiciones inventadas.
- `carrito/simulacion.py`: planta de uniciclo simplificada con escala constante y estación simulada en memoria. Los mensajes son compatibles con los modelos `pc-race/contrato/modelos.py`, no se publican en un broker real.
- `carrito/tablero_simulado.py`: HTML de reproducción local, no tablero de control del Pi5.

## 3. Bloqueos y decisiones

El PDF del reto, páginas 4–9, y `docs/arquitectura/03-microros-pi5-carrito.md` requieren ROS 2, TF, cámara y hardware real. En el ZIP original no están `granprix_msgs`, `granprix_carrito` ni sus launch, puente MQTT, vigilante, grabador, supervisor/guardián de estación, `dock_frames.yaml`, adaptador de brazo, `deploy.sh` definitivo o validador de evidencia. `04-despliegue-ssh.md` explícitamente es un diseño sin código. No se han inventado ni sustituido estos componentes del curso. La rúbrica en el PDF está cortada al final. El contrato V1 del ZIP no exige ID/vuelta en solicitud/resultado aunque el PDF los menciona; se ha seguido el código real del ZIP sin editarlo. Confirmar la versión definitiva con el profesor.

Pendiente antes de ejecutar hardware:
1. Obtener plantilla oficial y verificar versión ROS 2, tópicos, TF, interfaz de mensajes, placa micro-ROS, mux y vigilante. Conectar el núcleo `Carrera` a una capa ROS 2 que tome muestras sincronizadas, use reloj monotónico, publique las órdenes a través del mux y confirme realmente el reset de TF ANTES de salir (el núcleo actual confirma solo su transformación interna). Asegurar publicación de cero incluso en desconexión, cierre o excepción; validar timeout de 1.5 s del enlace real.
2. Calibrar cámara real (intrínsecos y montaje), posición de cuna, tags oficiales, signos de pose y enfoque a 28 cm; la transformación plana presupone cámara horizontal. Medir y validar ganancias, velocidades y maniobras de acople, espacio libre y visibilidad del tag; nunca asumir que la prueba sintética valida las físicas.
3. Usar puente MQTT del curso con autorización, estado de carrera, banderas y latidos reales. Validar contrato final y correlación/duplicados. La prueba en memoria no verifica red ni Race Control en ejecución.
4. Obtener puerto `BrazoJetCobot`, geometría de cada estación y supervisor/guardián. Implementar retirada/colocación con MoveIt2 y compensación en marco del brazo; probar alcance y parada de seguridad antes de usar piezas reales.
5. Integrar tablero web oficial (HTTP, 2 Hz, controles, video, indicadores, intervención oficial); grabador de video, rosbag2 y CSV oficiales, reloj NTP, evidencia real; ejecutar validador del curso y preparar predicción e informe de resultados reales. El HTML y CSV de este ZIP solo son simulados.
6. Crear fork/submódulo, README con integrantes, IP, sensores, altura de cuna, y versión de entrega cuando el curso confirme sus archivos. No presentar simulación como evidencia oficial.

Parámetros de diseño provisionales: v=0.10 m/s, ω=0.5 rad/s en tramos (referencia PDF); alpha=.2; vigencia pose .25 s; ventana de corrección 2 s; escala aceptable [.7,1.3]. No están validados físicamente. Las escalas se estiman con desplazamiento neto y giro neto antes de la corrección (aproximación que ignora deriva durante recta). La simulación ideal no incluye aceleración, latencia, patinaje variable, oclusión, alcance ni colisiones. Un error grande puede acabar en FALLA correctamente; no se garantiza una tanda real exitosa.
