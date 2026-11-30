#!/usr/bin/env python3
"""Puente y web: único nodo con red. Traduce ROS 2 <-> MQTT y sirve el Tablero de Pits.

MQTT -> ROS (/granprix/entrada, JSON {canal, estacion, payload}):
    granprix/carrera/estado, granprix/carrera/bandera, granprix/eqNN/turno,
    granprix/estacion/+/estado, granprix/estacion/+/resultado
ROS -> MQTT (/granprix/salida, JSON {canal, estacion, payload}):
    telemetria (QoS 0), evento, vuelta, solicitud (QoS 1)
Además: /granprix/enlace (Bool, 4 Hz), /granprix/mensajes (todo lo que entra y sale, para el CSV).
Tablero: http://IP:8080  ·  GET /api/estado  ·  POST /api/orden/<orden>
"""

import json
import os
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt
import rclpy
import uvicorn
from ament_index_python.packages import get_package_share_directory
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from rclpy.node import Node
from std_msgs.msg import Bool, String

from ..nucleo.mensajes import topico_carrito, topico_estacion

ORDENES = {'iniciar', 'estop', 'reset', 'reiniciar_vuelta', 'fisica', 'nueva_tanda'}
QOS = {'telemetria': 0, 'evento': 1, 'vuelta': 1, 'solicitud': 1}


class Puente(Node):
    def __init__(self):
        super().__init__('puente')
        P = self.declare_parameter
        P('equipo', 2)
        P('broker', '192.168.50.10')
        P('puerto', 1883)
        P('usuario', '')                 # vacío = carritoNN
        P('puerto_http', 8080)
        P('puerto_video', 8081)
        g = lambda n: self.get_parameter(n).value
        self.equipo = int(g('equipo'))
        self.puerto_video = int(g('puerto_video'))
        self.red = {'conectado': False, 'fase': None, 'tanda': None, 'bandera_rc': None,
                    'turno': None, 'latencia_ms': None, 'estaciones': {}}
        self.estado_carrito = {}

        self.pub_entrada = self.create_publisher(String, '/granprix/entrada', 50)
        self.pub_enlace = self.create_publisher(Bool, '/granprix/enlace', 10)
        self.pub_orden = self.create_publisher(String, '/granprix/orden', 10)
        self.pub_mensajes = self.create_publisher(String, '/granprix/mensajes', 100)
        self.create_subscription(String, '/granprix/salida', self._cb_salida, 50)
        self.create_subscription(String, '/granprix/estado_carrito', self._cb_estado, 10)
        self.create_timer(0.25, lambda: self.pub_enlace.publish(Bool(data=self.cliente.is_connected())))

        usuario = g('usuario') or f'carrito{self.equipo:02d}'
        self.cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f'carrito{self.equipo:02d}')
        self.cliente.username_pw_set(usuario, os.environ.get('GRANPRIX_MQTT_CLAVE'))
        self.cliente.on_connect = self._on_connect
        self.cliente.on_disconnect = self._on_disconnect
        self.cliente.on_message = self._on_message
        self.cliente.reconnect_delay_set(min_delay=1, max_delay=5)
        self.cliente.connect_async(g('broker'), int(g('puerto')), keepalive=2)
        self.cliente.loop_start()
        self._servir_web(int(g('puerto_http')))

    # ----------------------------------------------------------- MQTT
    def _on_connect(self, c, ud, flags, rc, props=None):
        self.red['conectado'] = True
        self.get_logger().info(f'conectado al broker (rc={rc})')
        for t in ('granprix/carrera/estado', 'granprix/carrera/bandera', topico_carrito(self.equipo, 'turno'),
                  'granprix/estacion/+/estado', 'granprix/estacion/+/resultado'):
            c.subscribe(t, qos=1)

    def _on_disconnect(self, c, ud, flags, rc, props=None):
        self.red['conectado'] = False
        self.get_logger().warn('broker perdido')

    def _on_message(self, c, ud, msg):
        texto = msg.payload.decode('utf-8', 'replace')
        self._log('in', msg.topic, texto)
        try:
            p = json.loads(texto)
        except ValueError:
            return
        partes = msg.topic.split('/')
        canal, estacion = None, None
        if msg.topic == 'granprix/carrera/estado':
            canal = 'carrera_estado'
            self.red.update(fase=p.get('fase'), tanda=p.get('tanda'))
            if 'ts' in p:
                self.red['latencia_ms'] = round((time.time() - float(p['ts'])) * 1000)
        elif msg.topic == 'granprix/carrera/bandera':
            canal = 'bandera'
            self.red['bandera_rc'] = p.get('bandera')
        elif msg.topic.endswith('/turno'):
            canal = 'turno'
            self.red['turno'] = p.get('autorizado')
        elif len(partes) == 4 and partes[1] == 'estacion':
            estacion = int(partes[2])
            canal = 'estacion_estado' if partes[3] == 'estado' else 'resultado'
            if canal == 'estacion_estado':
                self.red['estaciones'][estacion] = p.get('estado')
            if 'ts' in p:
                self.red['latencia_ms'] = round((time.time() - float(p['ts'])) * 1000)
        if canal:
            self.pub_entrada.publish(String(data=json.dumps({'canal': canal, 'estacion': estacion, 'payload': p})))

    def _cb_salida(self, m):
        d = json.loads(m.data)
        canal = d['canal']
        if canal == 'solicitud':
            topico = topico_estacion(int(d['estacion']), 'solicitud')
        else:
            topico = topico_carrito(self.equipo, canal)
        texto = json.dumps(d['payload'])
        if self.cliente.is_connected():
            self.cliente.publish(topico, texto, qos=QOS.get(canal, 1))
        self._log('out', topico, texto)

    def _log(self, direccion, topico, texto):
        self.pub_mensajes.publish(String(data=json.dumps(
            {'t': time.time(), 'direccion': direccion, 'topico': topico, 'contenido': texto})))

    def _cb_estado(self, m):
        try:
            self.estado_carrito = json.loads(m.data)
        except ValueError:
            pass

    # ----------------------------------------------------------- web
    def _servir_web(self, puerto):
        app = FastAPI(title=f'Tablero de Pits eq{self.equipo:02d}')
        html = Path(get_package_share_directory('capytown_granprix')) / 'web' / 'tablero.html'

        @app.get('/')
        def tablero():
            return FileResponse(html)

        @app.get('/api/estado')
        def estado():
            return JSONResponse({**self.estado_carrito, 'red': self.red, 'puerto_video': self.puerto_video})

        @app.post('/api/orden/{orden}')
        def orden(orden: str):
            if orden not in ORDENES:
                raise HTTPException(404, f'orden desconocida: {orden}')
            self.pub_orden.publish(String(data=orden))
            return {'ok': True, 'orden': orden}

        config = uvicorn.Config(app, host='0.0.0.0', port=puerto, log_level='warning')
        threading.Thread(target=uvicorn.Server(config).run, daemon=True).start()


def main():
    rclpy.init()
    nodo = Puente()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.cliente.loop_stop()
        nodo.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
