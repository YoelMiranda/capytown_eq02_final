# Pendientes

El código está completo y probado sin hardware (`pytest`: núcleo del carrito, contrato, estación y herramientas). Lo que sigue solo se puede hacer con el carrito, los brazos y la mesa reales. Están en orden.

## 0. Antes de nada (8 dic, sin hardware): 3 cosas que hay que saber para el jueves

`herramientas/simular_carrera_integrada.py` corre la estrategia de cambio, la IK y el servicio
real de las 4 estaciones (brazo simulado, sin ROS ni mesa) para encontrar esto SIN gastar
tiempo de laboratorio. No reemplaza probar con el brazo real — solo evita llegar a depurar
código el jueves en vez de medir.

- [ ] **`estaciones_E2.yaml` probablemente no tiene las medidas de E2.** Es byte a byte igual
  a `estaciones_E1.yaml` (mismo `correccion_cuna_mm`, mismos 4 puntos de `almacen_mm`, mismo
  `yaw_brazo_deg`/`yaw_pinza_deg`/`yaw_almacen_deg`) salvo `z_aproximacion_cuna_mm` (6→20, el
  único cambio que sí se documentó en `INSTRUCCIONES_JUEVES.md`). E1 y E2 son JetCobots
  distintos en IPs distintas (`172.32.1.15` vs `.130`): que coincidan a la décima de mm en 4
  puntos de almacén no es posible por casualidad. Lee como si el 7 de dic se haya copiado el
  archivo de E1 como punto de partida para E2 y no se haya llegado a remedir antes de salir del
  laboratorio (coincide con que el propio `INSTRUCCIONES_JUEVES.md` dice "falta probar E2 con
  los cambios de la estación"). **Antes de confiar en E2: correr `medir_almacen.py` en su mesa
  real** (igual que se hizo para E1) y no asumir que lo que hay ahí ya es de E2.
- [ ] **El "alcance en los extremos" (punto 3 de abajo) no es un caso raro: con las medidas
  reales de E1/E2, la IK falla con el carrito en cualquier pose dentro de la tolerancia normal
  de acople (±4 cm, ±6°) en ~40-50% de los casos**, casi todos con el carrito corrido hacia
  `+dy`. De las 3 mitigaciones que ya estaban anotadas aquí, **no son equivalentes**:
  - mover la cuna de 11 a 9 cm (la que parece más obvia) **empeora** el alcance en E1 (45%→80%)
    y en E2 (40%→70%); no conviene tocar la ménsula con esta expectativa.
  - achicar `tol_pos` del carrito a 3 cm ayuda en E1/E3/E4 pero no cambia nada en E2.
  - **bajar `z_cuna_mm` ~20 mm es lo único que ayudó de forma consistente en las 4 estaciones**
    (fallo bajó a 0-20%). Ya se aplicó como punto de partida en `estaciones_E3.yaml` y
    `estaciones_E4.yaml` (225→205 mm) — de todos modos hay que medir y ajustar en la mesa.
  - combinar mitigaciones no suma: `tol_pos 3cm + cuna 9cm` salió peor que cualquiera de las
    dos solas (hasta 95% de fallo en E2). No asumir que "más correcciones = mejor".
- [ ] **El tiempo de cambio del brazo puede estar pasado del presupuesto de 10 s del punto 3.3**
  en una tanda simulada completa: E1 ~4 s, E4 ~7 s, pero E2 ~9 s (máximo 22 s) y E3 ~15 s
  (máximo 21 s) de promedio. Antes de medir, probar subiendo `velocidad` (ahora 30 de 100 en
  todas las estaciones) y confirmar con el brazo real si el presupuesto de 10 s se cumple.

## 1. Hardware (primero: es lo que más tarda)

- [ ] **Ménsula y cuna.** Ménsula lateral derecha de 8 × 8 cm con cuna cónica para cubos de 25 mm, con la cuna a 11 cm del centro del carrito. Medir la altura de la cuna (entre 9 y 12 cm) y escribirla en el `README.md`. Altura total del carrito ≤ 12,5 cm.
- [ ] Imprimir `docs/tags/tags_granprix_A4.pdf` al 100 % (IDs 1 a 4, cuadro negro de 60 mm; también están en PNG y SVG). Medir el cuadro negro con regla → `tamano_tag` en `carrito/capytown_granprix/config/carrito.yaml`. Si el curso pone sus propios tags en los docks, se usan esos.
## 2. Carrito (Pi5)

- [ ] Instalar dependencias: `pip install -r carrito/capytown_granprix/requirements.txt --break-system-packages`.
- [ ] Revisar los tópicos de la placa: `ros2 topic list`. El launch espera `/odom_raw` → `odom_corrector` → `/odom`, `/imu` y la batería en `/battery`. Ajustar `bateria_topic` y `bateria_tipo` del grabador según `ros2 topic info /battery`.
- [ ] Copiar en `config/wheel_params.yaml` el radio y la separación calibrados en RC-0 (ahora están los valores por defecto).
- [ ] **Calibrar la cámara** (tablero de ajedrez con OpenCV o `camera_calibration` de ROS) y poner `fx fy cx cy` y `distorsion` en `carrito.yaml`. Sin esto la pose sale aproximada.
- [ ] **Enfoque a 28 cm.** Con el carrito en la cruz de D1, el tag debe verse nítido.
- [ ] Medir `cam_x` (cámara delante del centro) y `cam_y`.
- [ ] **Prueba de signos.** Con el carrito en la cruz: `ros2 topic echo /pit/medicion` debe dar ~0. Si lo adelantan 2 cm, `x` sube a +0,02. Si lo corren a la izquierda, `y` sube. Si lo giran a la izquierda (antihorario), el yaw sube. Si el yaw sale al revés: `signo_yaw: -1.0`.
- [ ] Prueba con el carrito simulado: `./carrito/scripts/arrancar_carrito.sh sim:=true broker:=localhost exigir_broker:=false sin_turno:=true`, abrir el tablero y pulsar «Iniciar».
- [ ] Prueba del vigilante: apagar el broker en plena vuelta; el carrito debe pararse en 1,5 s.
- [ ] Poner en `cd_inicial` y `ca_inicial` las escalas que muestre el tablero después de unas vueltas de práctica.

## 3. Estación (cada Jetson)

- [ ] Clonar el repo en la Jetson y correr `./deploy.sh --simulado` para ver que el servicio arranca.
- [ ] Prueba sin MQTT: `cd estacion && python -m estacion_eq02 --rol 1 --brazo real --probar`.
- [ ] **Medir en la mesa** y ajustar `estacion/config/estaciones.yaml`:
  - `yaw_brazo_deg`: hacia dónde mira el x del brazo respecto al rumbo del carrito en el dock.
  - `brazo_en_dock` (si el curso entrega `docks/dock_frames.yaml`, copiar de ahí).
  - `z_cuna_mm`: z de la brida para agarrar el cubo en la cuna (con el carrito en la cruz).
  - `almacen_mm` y `recepcion_mm`: las 4 ranuras de cada bandeja.
  - `yaw_pinza_deg` si la pinza no muerde el cubo de frente.
- [ ] **Alcance en los extremos.** Con la IK, el punto más cercano (carrito 4 cm hacia el brazo, cuna a 140 mm) no sale a `z_cuna_mm = 60`. Probar con el brazo real. Ver punto 0 arriba: de las 3 mitigaciones (bajar `z_cuna_mm`, mover la cuna a 9 cm, achicar `tol_pos` a 3 cm), la simulación dice que mover la cuna a 9 cm empeora el problema en E1/E2 — empezar por bajar `z_cuna_mm`.
- [ ] Medir cuánto tarda un cambio completo. El pit tiene que durar ≤ 10 s desde que el carrito frena hasta que arranca. Si no alcanza, subir `velocidad` y bajar `t_pinza_s`. E1 ya deja el cubo listo sobre la cuna mientras espera.

## 4. Integración y día de carrera

- [ ] Sincronizar el reloj con el NTP de Race Control (chrony con `server 192.168.50.10 iburst`).
- [ ] Vuelta completa con Race Control del curso (`vendor/granprix/pc-race`) y las 4 estaciones.
- [ ] Ensayos de 4 vueltas. Anotar cada intervención y su causa (va al informe).
- [ ] Predicción firmada: `python herramientas/simular_prediccion.py --sd .. --sa ..` → `docs/prediccion_firmada.md`.
- [ ] Al terminar la tanda: `./herramientas/copiar_evidencia.sh` en el Pi5 y luego commit (los videos pueden ser pesados: ver `evidencia/README.md`).
- [ ] `git tag v1.0-final && git push origin v1.0-final`.
- [ ] Informe de 2 páginas (`docs/informe_plantilla.md` → `informe.pdf`).

## Preguntas para el profesor

1. ¿Quién publica `granprix/estacion/<n>/turno` y `granprix/eqNN/turno`? (Tenemos un respaldo con `carrera/estado`, ver `DECISIONES.md` #6.)
2. ¿Despliegue por `git pull` del tag o por SSH desde Race Control? (`deploy.sh` sirve para los dos.)
3. ¿Usuarios y claves del broker para `carrito02` y `estacionN`? (Van en `GRANPRIX_MQTT_CLAVE`.)
4. ¿Cuándo salen la estación simulada, el guardián, `dock_frames.yaml` y el validador oficial?
