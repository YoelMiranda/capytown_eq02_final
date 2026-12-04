# Prueba del cuadrado con tags (sin brazos ni Race Control)

Probado solo en simulación. La primera vez, con alguien listo para levantar el carrito.

## Preparar la pista
- Imprimir `docs/tags/tags_granprix_A4.pdf` al 100 %. El cuadro negro debe medir 60 mm.
- Cruces (desde la esquina de la zona de 2,8 x 2,8 m): E1 (40,40), E2 (240,40), E3 (240,240), E4 (40,240) cm.
- Cada tag va en el borde, a 40 cm delante de su cruz, a la altura de la cámara:
  tag 1 al sur de E1, tag 2 al este de E2, tag 3 al norte de E3, tag 4 al oeste de E4.
- El carrito empieza sobre la cruz de E1 MIRANDO al tag 1.

## En el robot (dentro de la carpeta del proyecto)
```bash
pip install pupil-apriltags --break-system-packages
python3 -c "import cv2"            # si falla: pip install opencv-python-headless --break-system-packages
export ROS_DOMAIN_ID=20
ros2 topic list                    # deben salir /odom_raw y /cmd_vel
```

Terminal 1: `bash carrito/scripts/prueba_cuadrado.sh sensores`
Terminal 2, en este orden (Ctrl+C detiene):

1. Ruedas en el aire o espacio libre, cuadrado chico sin cámara:
   `bash carrito/scripts/prueba_cuadrado.sh mover -p usar_camara:=false -p lado:=0.5`
2. Cámara: abrir `http://IP_DEL_ROBOT:8081/video` y ver que marque E1.
3. Una vuelta completa: `bash carrito/scripts/prueba_cuadrado.sh mover`
4. Cuatro vueltas: `bash carrito/scripts/prueba_cuadrado.sh mover -p vueltas:=4`

## Ajustes
| Síntoma | Qué hacer |
|---|---|
| Pide 2 m y recorre 1,90 | `-p escala_dist:=0.95` |
| Pide 90° y gira 85° | `-p escala_giro:=0.944` |
| No arranca o no termina de girar | `-p v_min:=0.05 -p w_min:=0.25` |
| Ve el tag pero los ángulos salen al revés | `signo_yaw: -1.0` en `carrito.yaml` |
