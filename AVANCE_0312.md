# Avance en laboratorio · 3 de diciembre

## Carrito
- `vision_tag` lee los tags con OpenCV si no hay `pupil_apriltags` (robot sin internet).
- La cámara del primer robot entregaba la imagen aplastada: `fx: 352`, `fy: 471`. **Verificar en cada robot.**
- Modo de prueba `cuadrado_tag` (ver PRUEBA_CUADRADO.md): 4 vueltas de 1 m y 1 vuelta de 2 m completas.
- `piloto`: corrige con el tag durante la recta (1 vuelta válida en práctica).
- `piloto`: nuevo reintento de acople (retrocede y vuelve a entrar). Probado solo en simulación.
- Lanzar con `ros2 launch` args `red:=false` y `estacion_ficticia:=true` para practicar sin brazos.
  `sin_turno` y `exigir_broker` no pisan el YAML: usar una copia del YAML con `params:=`.

## JetCobot (E1)
- El brazo está en `/dev/ttyUSB0`. Cerrar antes los programas que usen el puerto (con permiso).
- Puntos en `estacion/config/puntos_E1.json`. Las 4 ranuras salieron iguales: volver a medir.
- La cuna quedó alta para el brazo: montar el brazo sobre su mesa y volver a medir.

## Pendiente
Escala de distancia que baja (medir lados), E2 a E4, MQTT con Race Control, evidencia e informe.
