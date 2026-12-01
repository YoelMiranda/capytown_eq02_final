"""Tablero HTTP; acciones oficiales requieren clave de sesión y turno para iniciar."""
import json, threading, queue, secrets, hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

datos={'estado':'ESPERA','vuelta':1,'estop':False,'motores_activos':False,'modo':'SUPERVISION'}
bloqueo=threading.Lock(); emergencia=threading.Event(); acciones=queue.Queue(32)
imagen_jpeg=None; clave=None
HTML=Path(__file__).with_name('tablero_real.html').read_bytes()

def actualizar_datos(**nuevos):
    with bloqueo:datos.update(nuevos)

def actualizar_imagen(imagen):
    global imagen_jpeg
    with bloqueo:imagen_jpeg=imagen

class Servidor(BaseHTTPRequestHandler):
    def responder(self,contenido,tipo,codigo=200):
        self.send_response(codigo); self.send_header('Content-Type',tipo); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Length',str(len(contenido))); self.end_headers(); self.wfile.write(contenido)
    def json(self,d,codigo=200):self.responder(json.dumps(d,allow_nan=False).encode(),'application/json',codigo)
    def permitido(self):
        return clave is None or hmac.compare_digest(self.headers.get('X-Granprix-Clave',''),clave)
    def do_GET(self):
        if self.path=='/':self.responder(HTML,'text/html; charset=utf-8');return
        if self.path=='/datos':
            with bloqueo:copia=dict(datos)
            self.json(copia);return
        if self.path.split('?')[0]=='/video.jpg':
            with bloqueo:im=imagen_jpeg; permitido=datos.get('video_permitido',False)
            if not self.permitido() or not permitido:self.send_error(403)
            elif im is None:self.send_error(404)
            else:self.responder(im,'image/jpeg')
            return
        self.send_error(404)
    def do_POST(self):
        if not self.permitido():self.json({'error':'Clave requerida'},403);return
        accion=self.path.strip('/')
        if accion not in ('iniciar','estop','reset','reiniciar','declarar'):self.send_error(404);return
        with bloqueo:estado=dict(datos)
        if accion=='iniciar' and not estado.get('puede_iniciar',False):self.json({'error':'No hay condiciones de inicio'},409);return
        if accion in ('estop','reset','reiniciar'):
            emergencia.set() # independiente de la cola de eventos
            actualizar_datos(estop=True)
        try:acciones.put_nowait(accion)
        except queue.Full:self.json({'error':'Cola llena; parada solicitada si corresponde'},503);return
        self.json({'aceptado':True,'estop':emergencia.is_set(),'accion':accion,'detalle':'Detenido; recuperacion supervisada pendiente' if accion in ('reset','reiniciar') else None})
    def log_message(self,*args):pass

def iniciar_tablero(puerto=8080,oficial=False):
    global clave
    clave=secrets.token_urlsafe(18) if oficial else None
    if clave:print('Clave local de controles/video (solo tu equipo):',clave,flush=True)
    servidor=ThreadingHTTPServer(('0.0.0.0',puerto),Servidor)
    threading.Thread(target=servidor.serve_forever,daemon=True).start();return servidor
