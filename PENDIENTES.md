# Pendientes

El código está completo y probado sin hardware (`pytest`: núcleo del carrito, contrato, estación y herramientas). Lo que sigue solo se puede hacer con el carrito, los brazos y la mesa reales. Están en orden.

## 0. Revisión del 9 de diciembre (sin hardware)

- **Bug corregido en E1 (precarga).** Si la IK no llegaba a la cuna, el reintento abría la pinza
  en reposo con el cubo A en la mano (cubo al suelo) y sacaba otro del almacén. Ahora la estación
  revisa con la IK los puntos de la cuna **antes de mover nada**; si no llega, responde «cuna fuera
  de alcance… reacomoden el carrito» (el piloto lo trata como reintento, no como FALLA) y conserva
  el cubo precargado. Además nunca abre la pinza para tomar si ya sostiene un cubo.
- **Alcance real de E1.** Con `estaciones_E1.yaml`, la cuna se alcanza en toda la ventana de
  acople del carrito (`dy_objetivo −2 cm ± 1,2 cm`, ± 5°). Deja de alcanzarse si el carrito queda
  en `dy ≳ 0` (para soltar) o `dy ≳ +1 cm` (para agarrar), es decir ~1 cm de margen. El error
  sistemático de ~2 cm en `dy` de la cámara del carrito se come ese margen: **calibrar la cámara del
  carrito** sigue siendo importante.
- **No bajar `z_cuna_mm` en el yaml para «ganar alcance»:** es la altura medida de la cuna; bajarla
  sin bajar la cuna física hace que la pinza choque con el carrito. **Mover la cuna de 11 a 9 cm
  empeora** el alcance (la aleja del brazo).
- **E2, E3 y E4 no están medidas.** `estaciones_E2.yaml` es la de E1 salvo `z_aproximacion_cuna_mm`
  (la generó `armar_pista.py`), con las 4 ranuras de recepción en el mismo punto. E2, E3, E4 y el
  `estaciones.yaml` genérico llevan `sin_medir: true`: el programa no mueve el brazo real con esa
  línea (salvo `--forzar`).
- **Tiempo de pit.** En la simulación, con `velocidad: 30`, E2 tarda ~20 s y E3 ~17 s en el cambio
  (presupuesto: 10 s). Probar subir `velocidad` cuando E2/E3 ya estén medidas.
- Herramientas nuevas: `herramientas/calibrar_cuna.py` (yaw_brazo, corrección, z y yaw de pinza a
  partir de 2–3 poses del carrito), `herramientas/medir_almacen.py` ahora sirve para cualquier
  estación y bandeja, y `herramientas/simular_carrera_integrada.py` simula con la ventana real del
  carrito. Paso a paso en `INSTRUCCIONES_JUEVES.md` §5.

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
- [ ] **Alcance en los extremos.** Ver punto 0: en E1 la cuna se alcanza en toda la ventana del carrito con ~1 cm de margen. Si en otra estación no llega: acercar `dy_objetivo` al brazo o achicar `tol_pos_m` de la estación (no bajar `z_cuna_mm` ni mover la cuna a 9 cm).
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
