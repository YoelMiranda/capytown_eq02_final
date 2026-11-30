"""Servicio de la estación: MQTT, turno, validación de la solicitud y seguridad del brazo.

Estados (contrato del curso): LIBRE, ESPERANDO, CAMBIANDO, LISTA, OFFLINE (Last Will).

Validación de cada solicitud (se responde ok=false con `motivo` si falla):
  1. la estación está en ESPERANDO o LISTA,
  2. el equipo tiene el turno,
  3. la pose está dentro de tolerancia (4 cm y 6 grados),
  4. no hay bandera roja.
Bandera roja o pérdida del broker: se detiene el brazo.
"""

import json
import logging
import math
import os
import threading
import time
from pathlib import Path

from .estrategia import EstrategiaDeCambio, PoseDock

log = logging.getLogger('estacion')
RAIZ = 'granprix'


def _msg(**campos) -> dict:
    return {'v': 1, 'ts': time.time(), **campos}


class Estacion:
    """Lógica de la estación sin red: recibe (tópico, payload) y publica con `publicar`."""

    def __init__(self, n: int, estrategia: EstrategiaDeCambio, publicar, cfg_comun: dict,
                 modo_turno: str = 'auto', archivo_estado: Path | None = None):
        self.n = n
        self.estrategia = estrategia
        self.publicar = publicar            # publicar(topico, dict, retain=False)
        self.c = cfg_comun
        self.modo_turno = modo_turno        # auto | abierto
        self.archivo = archivo_estado
        self.estado = 'LIBRE'
        self.turno_estacion = None          # granprix/estacion/<n>/turno (None = no llegó)
        self.turno_recibido = False
        self.fase, self.tanda, self.equipos = 'pendiente', None, []
        self.roja = False
        self.ocupada = threading.Lock()
        self._cargar_contadores()

    # ------------------------------------------------------------ estado
    def t(self, canal):
        return f'{RAIZ}/estacion/{self.n}/{canal}'

    def _set(self, estado):
        self.estado = estado
        self.publicar(self.t('estado'), _msg(estado=estado), retain=True)

    def equipo_con_turno(self):
        if self.turno_recibido:
            return self.turno_estacion
        if self.fase in ('calentamiento', 'carrera') and len(self.equipos) == 1:
            return self.equipos[0]       # un equipo por tanda: el de la tanda tiene el turno
        return None

    def _tiene_turno(self, equipo):
        if self.modo_turno == 'abierto':
            return True
        if self.turno_recibido:
            return equipo == self.turno_estacion
        return self.fase in ('calentamiento', 'carrera') and equipo in self.equipos

    def _actualizar_libre(self):
        if self.estado in ('CAMBIANDO',):
            return
        hay = self.modo_turno == 'abierto' or self.equipo_con_turno() is not None or (
            not self.turno_recibido and self.fase in ('calentamiento', 'carrera'))
        nuevo = 'ESPERANDO' if hay else 'LIBRE'
        if nuevo != self.estado:
            self._set(nuevo)
            if nuevo == 'ESPERANDO':
                threading.Thread(target=self._preparar, daemon=True).start()

    def _preparar(self):
        if not self.ocupada.acquire(blocking=False):
            return
        try:
            if not self.roja:
                self.estrategia.parada.clear()
            self.estrategia.preparar()
        except Exception as e:
            log.warning('no pude dejar el brazo listo: %s', e)
        finally:
            self.ocupada.release()

    # ------------------------------------------------------------ contadores (sobreviven a un reinicio)
    def _cargar_contadores(self):
        if self.archivo and self.archivo.exists():
            try:
                d = json.loads(self.archivo.read_text())
                self.tanda = d.get('tanda')
                self.estrategia.reiniciar(d.get('i_almacen', 0), d.get('i_recepcion', 0))
            except ValueError:
                pass

    def _guardar_contadores(self):
        if self.archivo:
            self.archivo.write_text(json.dumps({'tanda': self.tanda, 'i_almacen': self.estrategia.i_almacen,
                                                'i_recepcion': self.estrategia.i_recepcion}))

    # ------------------------------------------------------------ entrada
    def al_conectar(self):
        self._set(self.estado if self.estado != 'OFFLINE' else 'LIBRE')
        self._actualizar_libre()

    def al_mensaje(self, topico: str, p: dict):
        if topico == f'{RAIZ}/carrera/estado':
            tanda = p.get('tanda')
            if tanda != self.tanda:
                log.info('tanda nueva %s: almacén y recepción vuelven a cero', tanda)
                self.tanda = tanda
                self.estrategia.reiniciar()
                self._guardar_contadores()
            self.fase, self.equipos = p.get('fase', self.fase), list(p.get('equipos') or [])
            if self.fase == 'roja':
                self._roja()
            elif self.roja and self.fase in ('carrera', 'calentamiento'):
                self.roja = False
            self._actualizar_libre()
        elif topico == f'{RAIZ}/carrera/bandera':
            if p.get('bandera') == 'roja':
                self._roja()
            else:
                self.roja = False
        elif topico == self.t('turno'):
            self.turno_recibido = True
            self.turno_estacion = p.get('equipo')
            self._actualizar_libre()
        elif topico == self.t('solicitud'):
            self._solicitud(p)

    def _roja(self):
        self.roja = True
        self.estrategia.parada.set()
        try:
            self.estrategia.brazo.detener()
        except Exception:
            pass

    def _rechazar(self, p, motivo):
        log.warning('solicitud rechazada: %s', motivo)
        self.publicar(self.t('resultado'), _msg(equipo=int(p.get('equipo', 0)), ok=False, pieza_dejo=None,
                                                t_cambio=0.0, motivo=motivo, id=p.get('id'), vuelta=p.get('vuelta')))

    def _solicitud(self, p):
        equipo = p.get('equipo')
        pose = p.get('pose') or {}
        if self.estado not in ('ESPERANDO', 'LISTA'):
            return self._rechazar(p, f'la estación está en {self.estado}')
        if not self._tiene_turno(equipo):
            return self._rechazar(p, f'el equipo {equipo} no tiene el turno')
        if self.roja:
            return self._rechazar(p, 'bandera roja')
        try:
            pd = PoseDock(float(pose['dx']), float(pose['dy']), float(pose['dth']))
        except (KeyError, TypeError, ValueError):
            return self._rechazar(p, 'pose inválida')
        tol_m, tol_deg = float(self.c.get('tol_pos_m', 0.04)), float(self.c.get('tol_ang_deg', 6.0))
        if math.hypot(pd.dx, pd.dy) > tol_m or abs(pd.dth) > tol_deg:
            return self._rechazar(p, f'pose fuera de tolerancia ({math.hypot(pd.dx, pd.dy) * 100:.1f} cm, {pd.dth:.1f}°)')
        threading.Thread(target=self._atender, args=(p, pd), daemon=True).start()

    def _atender(self, p, pd):
        with self.ocupada:   # si estaba en preparar(), espera que termine
            self._set('CAMBIANDO')
            self.estrategia.parada.clear()
            r = self.estrategia.cambiar(pd, p.get('pieza_trae'))
            self._guardar_contadores()
            self.publicar(self.t('resultado'), _msg(
                equipo=int(p['equipo']), ok=r.ok, pieza_dejo=r.pieza_dejo, t_cambio=r.t_cambio,
                pieza_recibio=r.pieza_recibio, motivo=r.error, id=p.get('id'), vuelta=p.get('vuelta')))
            log.info('resultado: ok=%s pieza=%s t=%.1f s %s', r.ok, r.pieza_dejo, r.t_cambio, r.error or '')
            self._set('LISTA')
        time.sleep(float(self.c.get('t_lista_s', 1.5)))
        if self.estado == 'LISTA':
            self.estado = 'X'          # fuerza la transición
            self._actualizar_libre()


def correr(n: int, estrategia: EstrategiaDeCambio, cfg_comun: dict, broker: str, puerto: int,
           usuario: str, modo_turno: str):
    import paho.mqtt.client as mqtt

    archivo = Path(os.path.expanduser(f'~/.granprix_estacion_{n}.json'))
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f'estacion{n}')

    def publicar(topico, d, retain=False):
        cliente.publish(topico, json.dumps(d), qos=1, retain=retain)

    est = Estacion(n, estrategia, publicar, cfg_comun, modo_turno, archivo)
    cliente.username_pw_set(usuario, os.environ.get('GRANPRIX_MQTT_CLAVE'))
    cliente.will_set(est.t('estado'), json.dumps(_msg(estado='OFFLINE')), qos=1, retain=True)
    sin_broker = {'desde': None}

    def on_connect(c, ud, flags, rc, props=None):
        log.info('conectado al broker %s (rc=%s) como estación %d', broker, rc, n)
        for t in (f'{RAIZ}/carrera/estado', f'{RAIZ}/carrera/bandera', est.t('turno'), est.t('solicitud')):
            c.subscribe(t, qos=1)
        sin_broker['desde'] = None
        est.al_conectar()

    def on_disconnect(c, ud, flags, rc, props=None):
        log.warning('broker perdido')
        sin_broker['desde'] = time.time()

    def on_message(c, ud, msg):
        try:
            est.al_mensaje(msg.topic, json.loads(msg.payload))
        except Exception as e:   # un mensaje malo nunca tumba la estación
            log.warning('mensaje descartado en %s: %s', msg.topic, e)

    cliente.on_connect, cliente.on_disconnect, cliente.on_message = on_connect, on_disconnect, on_message
    cliente.reconnect_delay_set(1, 5)
    cliente.connect_async(broker, puerto, keepalive=2)
    cliente.loop_start()
    try:
        while True:
            if sin_broker['desde'] and time.time() - sin_broker['desde'] > 3.0:
                estrategia.parada.set()     # sin broker más de 3 s: congela el brazo
            time.sleep(0.2)
    finally:
        cliente.loop_stop()
