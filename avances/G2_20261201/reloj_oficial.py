"""Sonda SNTP conservadora; no modifica el reloj del sistema."""
import socket, struct, time, threading

EPOCH = 2208988800

def sello(t):
    t += EPOCH
    return struct.pack('!II', int(t), int((t % 1)*2**32))

def leer_sello(data):
    a,b = struct.unpack('!II',data)
    return a-EPOCH+b/2**32

def consultar(host, timeout=.6):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        s.connect((host,123))
        p=bytearray(48); p[0]=0x23
        t1=time.time(); m1=time.monotonic(); p[40:48]=sello(t1)
        s.send(p); r=s.recv(512); t4=time.time(); m4=time.monotonic()
    if len(r)<48 or r[24:32]!=p[40:48] or r[0]>>6==3 or r[0]&7!=4 or not 1<=r[1]<=15:
        raise ValueError('Respuesta NTP invalida')
    if abs((t4-t1)-(m4-m1))>.01: raise ValueError('Reloj salto durante sonda')
    t2,t3=leer_sello(r[32:40]),leer_sello(r[40:48])
    if not t2 or t3<t2: raise ValueError('Sellos NTP invalidos')
    rtt=max(0.,(t4-t1)-(t3-t2))
    offset=((t2-t1)+(t3-t4))/2
    dispersion=struct.unpack('!I',r[8:12])[0]/65536
    root_delay=max(0.,struct.unpack('!i',r[4:8])[0]/65536)
    limite=abs(offset)+rtt/2+dispersion+root_delay/2
    return {'offset_ms':offset*1000,'rtt_ms':rtt*1000,'limite_ms':limite*1000}

class RelojOficial:
    def __init__(self,host):
        self.host=host; self.medida=None; self.t=0.; self.error='Sin medicion'; self.fin=threading.Event()
        self.hilo=threading.Thread(target=self._ciclo,daemon=True); self.hilo.start()
    def _ciclo(self):
        while not self.fin.is_set():
            try:
                self.medida=consultar(self.host); self.t=time.monotonic(); self.error=None
            except (OSError,ValueError,struct.error) as e:
                self.medida=None; self.error=str(e)
            self.fin.wait(2)
    def valido(self):
        m=self.medida
        return m is not None and time.monotonic()-self.t<=4 and m['limite_ms']<=50
    def cerrar(self):
        self.fin.set(); self.hilo.join(1)

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(); p.add_argument('host',default='192.168.50.10',nargs='?'); a=p.parse_args()
    m=consultar(a.host); print(json.dumps(m,indent=2)); raise SystemExit(0 if m['limite_ms']<=50 else 1)
