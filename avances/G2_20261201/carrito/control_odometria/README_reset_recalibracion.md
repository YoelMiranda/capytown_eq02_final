# Reset de pose y recalibración (prototipo matemático)

Extraer el ZIP en la raíz GranPrix-main. No sustituye archivos anteriores.
Depende de calibrador.py del paso 8. Ejecutar desde la raíz:

    py -3.12 -m unittest carrito.control_odometria.test_reset_recalibracion -v

## Integración pendiente
- `pose_en_mapa(estacion, pose_dock)` transforma pose relativa (centro del robot, x hacia delante, y hacia izquierda, yaw positivo antihorario) a map. Los docks provisionales vienen del PDF; sustituir por geometría oficial validada cuando esté disponible.
- `calcular_map_odom(pose_map, pose_odom)` calcula la transformación map->odom; el nodo ROS 2 debe publicarla usando odometría y pose visual sincronizadas. No modificar /odom ni publicar tf duplicadas.
- `recalibrar_tramo(...)` usa la pose medida al salir y la primera pose de llegada antes de corregir, ambas en map. El resultado se aplica al próximo tramo. No utilizar la pose final corregida para estimar la escala del movimiento anterior. El denominador es distancia/cd o giro/ca, porque el ejecutor compensó el comando.
- El giro neto aproxima el giro real si la deriva durante la recta es pequeña. La distancia es el desplazamiento neto, no la longitud de una trayectoria curva. Omitir mediciones no fiables; los umbrales son provisionales. Faltan límites de escala validados físicamente y rechazo de outliers.
- No conecta ROS 2, cámara ni MQTT; no mueve el robot. Antes de usar en hardware, validar marcos, dimensiones de cámara y signos, y conectar el vigilante y la confirmación de reset al coordinador del pit. No hay dock_frames.yaml en el ZIP original revisado.
