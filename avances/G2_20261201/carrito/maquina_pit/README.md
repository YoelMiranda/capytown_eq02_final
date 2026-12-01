# Máquina de pit — GranPrix

Copiar esta carpeta dentro de `GranPrix-main/carrito/`. No modifica los archivos del profesor ni `control_odometria` o `camara_apriltag`.

Desde la raíz del repositorio ejecutar:

```powershell
py -3.12 -m unittest carrito.maquina_pit.test_maquina_pit -v
```

## Archivos
- `acople_fino.py`: tolerancia y corrección proporcional (conserva las funciones anteriores, añade validación de valores no finitos).
- `supervisor_acople.py`: límite de dos intentos completos.
- `mensajes_pit.py`: tópicos y payloads del contrato V1 del ZIP del profesor; radianes internos, grados en MQTT.
- `coordinador_pit.py`: acople, solicitud, resultado, nueva medición y confirmación de reset/recalibración. Límite total de 10 s. Devuelve órdenes, no mueve el robot ni publica MQTT directamente.
- `test_maquina_pit.py`: pruebas simuladas con biblioteca estándar.

## Integración pendiente
La documentación `docs/arquitectura/03-microros-pi5-carrito.md` exige ROS 2, puente MQTT, twist_mux y reset map->odom. Este paquete implementa el núcleo Python, no sustituye esos nodos. El adaptador deberá iniciar el pit al frenar, invocar `actualizar` periódicamente con pose reciente del ID correcto en el marco del dock, respetar la prioridad del vigilante y enviar las órdenes y los mensajes devueltos. Los argumentos de seguridad deben venir de datos reales, no valores fijos. El resultado se debe validar mediante el contrato del profesor y entregar con la estación de su tópico. Solo llamar `confirmar_reset` tras aplicar realmente el reset y actualizar cd/ca. No permitir que otro nodo mueva el robot durante el pit. Los tiempos monotónicos deben provenir del mismo reloj; `ts` es tiempo Unix sincronizado por NTP. No existe ID de solicitud obligatorio en los modelos del ZIP, así que se filtra por estación, equipo y tiempo; la correlación perfecta de duplicados requeriría soporte del contrato oficial. El PDF menciona ID/vuelta, pero el ZIP V1 no los requiere; no se modifica el contrato. Registrar las poses antes/después, escalas, eventos y tiempos en el grabador futuro. El reset no se ejecuta aquí.

## Decisiones provisionales
- Ventana de corrección de 2 s por intento y vigencia de pose de 0.25 s; ajustar tras pruebas. Dos intentos máximos y límite total 10 s.
- Si se pierde el tag, se ordena velocidad cero hasta obtener una medición nueva o agotar el tiempo. Si falla el intercambio o la medición posterior está fuera de tolerancia, no se autoriza la salida.
- Ganancias 1.5, límites 0.08 m/s y 0.5 rad/s heredados del ejemplo anterior. No están ajustados al robot; validar signos y marco de cámara/dock, distancia objetivo, maniobras y seguridad en el hardware. No ejecutar físicamente todavía.
- El núcleo comienza con un pit explícito en E1 (pieza None); el adaptador de navegación debe solicitarlo antes de la primera salida.
