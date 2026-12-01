import json
import math
import time
import threading

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

datos = {
    "estado": "ESPERA",
    "vuelta": 1,
    "estacion": 1,
    "odom": None,
    "pose_tag": None,
    "cd": None,
    "ca": None,
    "mqtt": False,
    "estop": False,
    "bateria": None,
    "cronometro": 0
}

bloqueo = threading.Lock()
imagen_jpeg = None

def actualizar_imagen(imagen):
    global imagen_jpeg
    with bloqueo:
        imagen_jpeg = imagen
emergencia = threading.Event()

HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>GranPrix - RosCar5</title>
<style>
body{background:#10141c;color:#eee;font-family:Arial;padding:24px}
h1{color:#fff;border-left:6px solid #ef4444;padding-left:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.panel{background:#202733;padding:20px;border-radius:10px}
.valor{font-size:26px;font-weight:bold;margin-top:12px}
button{padding:18px;border:0;border-radius:8px;background:#dc2626;color:white;font-size:20px;cursor:pointer}
pre{white-space:pre-wrap}
</style>
</head>
<body>
<h1>GRANPRIX | ROSCAR5</h1>
<p>Universidad ESAN - Robotica</p>
<p>Modo supervision: motores desactivados</p>

<button onclick="fetch('/estop',{method:'POST'})">
E-STOP
</button>

<p id="conexion">Conectando...</p>

<div class="grid" id="paneles"></div>
<div class="panel">
<h2>CAMARA EN DIRECTO</h2>
<img id="video" style="width:100%;max-width:640px">
</div>

<script>
async function actualizar(){
    try{
        const r=await fetch('/datos',{cache:'no-store'});
        const d=await r.json();
        const paneles=document.getElementById('paneles');
        paneles.replaceChildren();
        const video=document.getElementById('video');
        if(d.video_disponible){
            video.src='/video.jpg?t='+Date.now();
        }else{
            video.removeAttribute('src');
        }

        for(const [k,v] of Object.entries(d)){
            const p=document.createElement('div');
            p.className='panel';

            const titulo=document.createElement('div');
            titulo.textContent=k.toUpperCase();

            const valor=document.createElement('div');
            valor.className='valor';
            valor.textContent=v===null?'Sin datos':
                typeof v==='object'?JSON.stringify(v):v;

            p.append(titulo,valor);
            paneles.append(p);
        }

        document.getElementById('conexion').textContent=
            'Tablero conectado';

    }catch(e){
        document.getElementById('conexion').textContent=
            'Conexion perdida';
    }
}

actualizar();
setInterval(actualizar,500);
</script>
</body>
</html>
"""


def actualizar_datos(**nuevos):
    with bloqueo:
        datos.update(nuevos)


class Servidor(BaseHTTPRequestHandler):

    def responder(self, contenido, tipo, codigo=200):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(contenido)

    def do_GET(self):
        if self.path == "/":
            self.responder(
                HTML.encode(),
                "text/html; charset=utf-8"
            )

        elif self.path.split("?")[0] == "/video.jpg":
            with bloqueo:
                imagen = imagen_jpeg

            if imagen is None:
                self.send_error(404)
            else:
                self.responder(imagen, "image/jpeg")

        elif self.path == "/datos":
            with bloqueo:
                copia = dict(datos)

            self.responder(
                json.dumps(copia, allow_nan=False).encode(),
                "application/json"
            )

        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/estop":
            emergencia.set()
            actualizar_datos(estop=True)

            self.responder(
                b'{"estop":true}',
                "application/json"
            )
        else:
            self.send_error(404)

    def log_message(self, formato, *args):
        pass


def iniciar_tablero(puerto=8080):
    servidor = ThreadingHTTPServer(
        ("0.0.0.0", puerto), Servidor
    )

    hilo = threading.Thread(
        target=servidor.serve_forever,
        daemon=True
    )

    hilo.start()
    return servidor
