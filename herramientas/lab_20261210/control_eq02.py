"""Control eq02: interfaz local para preparar, iniciar y reiniciar el recorrido.
Abre http://127.0.0.1:8090 . Solo escucha en esta PC. Requiere askj.sh (Jetsons) y ask8.sh (carro) junto a este archivo: scripts que imprimen la clave. NO se suben (.gitignore)."""
import json, os, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AQUI = os.path.dirname(os.path.abspath(__file__))
BASH = r'C:\Program Files\Git\usr\bin\bash.exe'
CARRO = '172.32.1.24'
TABLERO = f'http://{CARRO}:8080'
ESTACIONES = [  # ip, rol, carpeta, broker
    ('172.32.1.15', 1, '/home/jetson/eq02/hoy/estacion', '172.32.1.130'),
    ('172.32.1.130', 2, '/home/jetson/eq02/capytown_eq02_final-main/estacion', '127.0.0.1'),
    ('172.32.1.131', 3, '/home/jetson/eq02/hoy/estacion', '172.32.1.130'),
    ('172.32.1.23', 4, '/home/jetson/eq02/hoy/estacion', '172.32.1.130'),
]
log, ocupado = [], threading.Lock()


def anota(t):
    log.append(time.strftime('%H:%M:%S ') + t)
    del log[:-60]


def ssh(ask, destino, cmd, t=120):
    s = AQUI.replace('\\', '/')
    linea = (f"export PATH=/usr/bin:$PATH; SSH_ASKPASS='{s}/{ask}' SSH_ASKPASS_REQUIRE=force DISPLAY=:0 timeout {t} "
             f"ssh -o ConnectTimeout=20 -o StrictHostKeyChecking=accept-new {destino} \"$0\" </dev/null")
    for intento in range(2):
        r = subprocess.run([BASH, '-c', linea, cmd], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', creationflags=0x08000000)
        if r.returncode != 255:
            return r.stdout.strip() or r.stderr.strip()
    return 'sin conexión SSH'


def preparar(est):
    if not ocupado.acquire(blocking=False):
        return anota('ya hay una preparación en curso')
    try:
        anota(f'Preparando recorrido desde E{est}: reinicio las 4 estaciones y el carro…')
        hilos, malas = [], []
        for ip, rol, base, brk in ESTACIONES:
            def f(ip=ip, rol=rol, base=base, brk=brk):
                r = ssh('askj.sh', f'jetson@{ip}', f'bash /home/jetson/eq02/lanzar.sh {rol} {base} {brk} 2>&1 | tail -1')
                anota(f'E{rol}: ' + r)
                if 'lanzada' not in r:
                    malas.append(f'E{rol}')
            hilos.append(threading.Thread(target=f)); hilos[-1].start()
        for h in hilos:
            h.join()
        extra = (f'; source /opt/ros/humble/setup.bash; source /root/eq02_ws/install/setup.bash; '
                 f'export ROS_DOMAIN_ID=8 ROS_LOCALHOST_ONLY=0; ros2 param set /piloto estacion_inicial {est}') if est != 1 else ''
        r = ssh('ask8.sh', f'pi@{CARRO}', "docker exec ros2_dev bash -c '/root/run.sh >/dev/null 2>&1; sleep 6"
                + extra + "; echo procesos: $(pgrep -f \"[c]apytown_granprix/lib\" | wc -l)'", 150)
        anota('Carro: ' + r.replace('\n', ' '))
        if malas or not any(f'procesos: {n}' in r for n in range(6, 12)):
            return anota('NO QUEDÓ LISTO: revisa ' + (', '.join(malas) or 'el carro') + ' y vuelve a pulsar Preparar.')
        anota(f'LISTO. Coloca el carro frente a E{est} y pulsa «Iniciar».')
    finally:
        ocupado.release()


def carro(ruta, metodo='GET'):
    req = urllib.request.Request(TABLERO + ruta, method=metodo, data=b'' if metodo == 'POST' else None)
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


PAGINA = r'''<!doctype html><html lang="es"><meta charset="utf-8"><title>Control eq02</title>
<style>
body{margin:0;font-family:system-ui,Segoe UI,sans-serif;background:#0f1419;color:#e6e6e6}
header{display:flex;align-items:center;gap:16px;padding:10px 18px;background:#161d24;border-bottom:1px solid #2a333d}
h1{font-size:18px;margin:0}#estado{font-weight:700;padding:4px 10px;border-radius:6px;background:#2a333d}
#crono{font:700 28px ui-monospace,Consolas,monospace;margin-left:auto}
main{display:grid;grid-template-columns:360px 1fr 380px;gap:14px;padding:14px}
section{background:#161d24;border:1px solid #2a333d;border-radius:10px;padding:12px}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:#8b98a5;margin:0 0 10px}
button{width:100%;padding:11px;margin:5px 0;border:0;border-radius:8px;font-size:15px;font-weight:600;cursor:pointer;background:#2a333d;color:#e6e6e6}
button:hover{filter:brightness(1.2)}.go{background:#1f8b4c}.prep{background:#2563eb}.stop{background:#c0262d;font-size:20px;padding:16px}
select{padding:8px;border-radius:6px;background:#0f1419;color:#e6e6e6;border:1px solid #2a333d;font-size:15px}
#video{width:100%;border-radius:8px;background:#000;min-height:300px}
.est{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
.est div{background:#0f1419;border-radius:8px;padding:8px;text-align:center;font-size:13px}
pre{white-space:pre-wrap;font:12px/1.45 ui-monospace,Consolas,monospace;margin:0;max-height:300px;overflow:auto}
.nota{font-size:12px;color:#d9a441;margin:6px 0 0}
.dato{display:flex;justify-content:space-between;font-size:14px;padding:3px 0}
</style>
<header><h1>Control eq02 · roscar8</h1><span id="estado">…</span><span id="detalle" style="color:#8b98a5"></span><span id="crono">--:--</span></header>
<main>
<section><h2>Recorrido</h2>
<label>Empezar desde <select id="est"><option>1</option><option>2</option><option>3</option><option>4</option></select></label>
<button class="prep" onclick="preparar()">1 · Preparar (reinicia estaciones y carro)</button>
<p class="nota">Cierra los programas de otros grupos en los 4 brazos. No lo uses mientras otro grupo esté corriendo.</p>
<button class="go" onclick="orden('iniciar')">2 · Iniciar</button>
<button class="stop" onclick="orden('estop')">E-STOP</button>
<button onclick="conf('reiniciar_vuelta','Reiniciar vuelta (cuenta 1 intervención)')">Reiniciar vuelta</button>
<button onclick="conf('reset','Reset carrito (cuenta 1 intervención)')">Reset carrito</button>
<button onclick="conf('fisica','Declarar toque físico (cuenta 1 intervención)')">Declarar toque físico</button>
<button onclick="orden('nueva_tanda')">Nueva tanda</button>
<h2 style="margin-top:14px">Preparación</h2><pre id="log"></pre></section>
<section><h2>Cámara del carro</h2><img id="video" src="http://172.32.1.24:8081/video" alt="sin video">
<div class="est" id="ests"></div>
<div style="margin-top:12px"><div class="dato"><span>Vuelta</span><b id="vuelta">-</b></div>
<div class="dato"><span>Pieza a bordo</span><b id="pieza">-</b></div>
<div class="dato"><span>Intervenciones</span><b id="interv">-</b></div></div></section>
<section><h2>Bitácora del carro</h2><pre id="bit" style="max-height:640px"></pre></section>
</main>
<script>
const $=id=>document.getElementById(id);
async function orden(o){const r=await fetch('/api/orden/'+o,{method:'POST'});if(!r.ok)alert('El carro no respondió: '+await r.text())}
function conf(o,t){if(confirm(t+'. ¿Seguro?'))orden(o)}
async function preparar(){if(!confirm('Reinicia las 4 estaciones (cierra programas de otros grupos en los brazos) y el carro. ¿Seguro?'))return;
 await fetch('/api/preparar?est='+$('est').value,{method:'POST'})}
const hora=t=>new Date(t*1000).toLocaleTimeString('es-PE',{hour12:false});
async function tick(){
 try{const l=await (await fetch('/api/log')).json();$('log').textContent=l.join('\n');$('log').scrollTop=1e9}catch(e){}
 try{const e=await (await fetch('/api/estado')).json();
  $('estado').textContent=e.estado;$('estado').style.background={FALLA:'#c0262d',ESTOP:'#c0262d',ESPERA:'#2a333d'}[e.estado]||'#1f8b4c';
  $('detalle').textContent=e.detalle||'';const cr=e.crono||{};$('vuelta').textContent=(cr.vuelta??'-')+(cr.ultima?'  (última '+cr.ultima.toFixed(1)+' s)':'');$('pieza').textContent=e.pieza||'—';
  $('interv').textContent=e.intervenciones??'-';
  const c=cr.cronometro;if(c!=null){const s=Math.floor(c);$('crono').textContent=String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}
  $('bit').textContent=(e.bitacora||[]).slice(-40).map(b=>hora(b.t)+'  '+b.texto).join('\n');$('bit').scrollTop=1e9;
  $('ests').innerHTML=Object.entries(e.estaciones||{}).map(([k,v])=>`<div><b>E${k}</b><br>${v.t_pit!=null?v.t_pit.toFixed(1)+' s':'—'}</div>`).join('');
 }catch(err){$('estado').textContent='SIN CONEXIÓN';$('estado').style.background='#c0262d'}}
setInterval(tick,1000);tick();
</script></html>'''


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _env(self, cod, cuerpo, tipo='application/json'):
        self.send_response(cod); self.send_header('Content-Type', tipo + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == '/':
            return self._env(200, PAGINA.encode(), 'text/html')
        if self.path == '/api/log':
            return self._env(200, json.dumps(log).encode())
        if self.path == '/api/estado':
            try:
                return self._env(200, carro('/api/estado'))
            except Exception as e:
                return self._env(502, json.dumps({'error': str(e)}).encode())
        self._env(404, b'{}')

    def do_POST(self):
        if self.path.startswith('/api/preparar'):
            est = int(self.path.split('est=')[-1]) if 'est=' in self.path else 1
            threading.Thread(target=preparar, args=(max(1, min(4, est)),), daemon=True).start()
            return self._env(200, b'{"ok":true}')
        if self.path.startswith('/api/orden/'):
            o = self.path.rsplit('/', 1)[-1]
            try:
                r = carro('/api/orden/' + o, 'POST'); anota(f'orden «{o}» enviada al carro')
                return self._env(200, r)
            except Exception as e:
                anota(f'orden «{o}»: el carro no respondió ({e})')
                return self._env(502, str(e).encode(), 'text/plain')
        self._env(404, b'{}')


if __name__ == '__main__':
    anota('Interfaz lista. Carro: ' + CARRO)
    ThreadingHTTPServer(('127.0.0.1', 8090), H).serve_forever()
