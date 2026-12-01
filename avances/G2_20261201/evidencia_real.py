"""Evidencia local: no inventa muestras ni resultados. Escritura fuera del control."""
import csv, json, math, queue, threading, time, subprocess, signal
from pathlib import Path

CAMPOS={
 'sensores': 't x y theta v omega ax ay az gx gy gz bateria edad_odom_s edad_imu_s'.split(),
 'vueltas': 'vuelta inicio fin tiempo s1 s2 s3 s4 intervenciones valida validez_fuente'.split(),
 'pits': 'vuelta estacion llegada tiempo error_antes_m error_despues_m angulo_antes_deg angulo_despues_deg reintentos cd ca pieza'.split(),
 'intervenciones': 'tiempo tipo origen descripcion'.split(),
 'mensajes': 't direccion topico contenido estado_envio'.split(),
}

class Evidencia:
    def __init__(self,modo):
        self.ruta=Path('evidencias')/f'{modo.lower()}_{time.time_ns()}'
        self.ruta.mkdir(parents=True); (self.ruta/'videos').mkdir(); (self.ruta/'bags').mkdir()
        self.cola=queue.Queue(4096); self.fin=threading.Event(); self.error=None; self.perdidos=0
        self.hilo=threading.Thread(target=self._escribir,daemon=True); self.hilo.start()
        self.vueltas=set(); self.pits=0; self.intervenciones=[]; self.bag=None
        self.modo=modo
    def fila(self,nombre,**datos):
        try:self.cola.put_nowait((nombre,datos))
        except queue.Full:self.perdidos+=1
    def _escribir(self):
        fs={}
        try:
            ws={}
            for n,campos in CAMPOS.items():
                fs[n]=(self.ruta/(n+'.csv')).open('w',newline='',encoding='utf-8')
                ws[n]=csv.DictWriter(fs[n],fieldnames=campos,extrasaction='ignore'); ws[n].writeheader()
            while not self.fin.is_set() or not self.cola.empty():
                try:n,d=self.cola.get(timeout=.1)
                except queue.Empty:continue
                ws[n].writerow(d); fs[n].flush()
        except Exception as e:self.error=str(e)
        finally:
            for f in fs.values():f.close()
    def mensaje(self,direccion,topico,contenido,estado_envio=''):
        self.fila('mensajes',t=time.time(),direccion=direccion,topico=topico,contenido=contenido if isinstance(contenido,str) else json.dumps(contenido,ensure_ascii=False),estado_envio=estado_envio)
    def intervencion(self,tipo,origen,descripcion):
        t=time.time(); self.intervenciones.append(dict(tiempo=t,tipo=tipo,origen=origen,descripcion=descripcion)); self.fila('intervenciones',**self.intervenciones[-1])
    def progreso(self,c):
        for v in c.vueltas:
            n=v['numero']
            if n in self.vueltas:continue
            self.vueltas.add(n)
            d=dict(vuelta=n,inicio=v['t_inicio'],fin=v['t_fin'],tiempo=v['t_fin']-v['t_inicio'],intervenciones=sum(v['t_inicio']<=i['tiempo']<=v['t_fin'] for i in self.intervenciones),valida=True,validez_fuente='nucleo_local_no_juez')
            d.update({f's{i}':t for i,t in enumerate(v['sectores'],1)})
            self.fila('vueltas',**d)
        for p in c.pits[self.pits:]:
            d={k:p.get(k) for k in CAMPOS['pits']}
            d['llegada']=p.get('llegada_ts') # hora común, no monotónico
            for suf in ('antes','despues'):
                if p.get(suf) is not None:
                    d['error_'+suf+'_m']=math.hypot(*p[suf][:2]); d['angulo_'+suf+'_deg']=math.degrees(p[suf][2])
            self.fila('pits',**d)
        self.pits=len(c.pits)
    def iniciar_bag(self):
        if self.bag is not None:return
        self.bag=subprocess.Popen(['ros2','bag','record','-o',str(self.ruta/'bags'/'tanda'),'/odom','/odom_raw','/cmd_vel','/tf','/tf_static','/imu','/battery','/battery_state','/pit/medicion','/pit/calibracion','/scan'],stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
    def bag_vivo(self):return self.bag is not None and self.bag.poll() is None
    def cerrar(self):
        if self.bag is not None and self.bag.poll() is None:
            self.bag.send_signal(signal.SIGINT)
            try:self.bag.wait(10)
            except subprocess.TimeoutExpired:self.bag.terminate(); self.bag.wait(5)
        self.fin.set(); self.hilo.join(3)
        (self.ruta/'estado_evidencia.json').write_text(json.dumps(dict(modo=self.modo,perdidos=self.perdidos,error=self.error,vueltas=len(self.vueltas),pits=self.pits,escritura_pendiente=self.hilo.is_alive()),indent=2))

class VideoEvidencia:
    """Graba cuadros nuevos de cámara, no duplica cuadros para aparentar 15 fps."""
    def __init__(self,vision,ruta):
        self.vision=vision; self.ruta=Path(ruta); self.estado=(None,0.,False,False); self.fin=threading.Event(); self.error=None; self.stats={}; self.jpeg=None; self.lock=threading.Lock()
        self.hilo=threading.Thread(target=self._ciclo,daemon=True); self.hilo.start()
    def actualizar(self,vuelta,tiempo,grabar,mostrar):
        self.estado=(vuelta,tiempo,grabar,mostrar)
    def _ciclo(self):
        import cv2
        w=None; actual=None; ultimo=None; ultimo_jpeg=0.; siguiente=0.
        try:
            while not self.fin.wait(.005):
                estado=self.estado
                if len(estado)!=4:continue
                vuelta,tiempo,grabar,mostrar=estado; ahora=time.monotonic(); f,t=self.vision.snapshot()
                if not grabar or vuelta!=actual:
                    if w is not None:w.release(); w=None
                    actual=None
                if f is None or t is None or ahora-t>.25:
                    with self.lock:self.jpeg=None
                    continue
                if mostrar and ahora-ultimo_jpeg>=.45:
                    ok,j=cv2.imencode('.jpg',f,[cv2.IMWRITE_JPEG_QUALITY,75]); ultimo_jpeg=ahora
                    with self.lock:self.jpeg=j.tobytes() if ok else None
                elif not mostrar:
                    with self.lock:self.jpeg=None
                if not grabar or t==ultimo or ahora<siguiente:continue
                if w is None:
                    actual=vuelta
                    ruta=self.ruta/f'lap{vuelta:02d}.mp4'
                    if ruta.exists():raise RuntimeError('No sobrescribir video de vuelta')
                    w=cv2.VideoWriter(str(ruta),cv2.VideoWriter_fourcc(*'mp4v'),15.,(640,480))
                    if not w.isOpened():raise RuntimeError('Codec MP4 no disponible')
                    self.stats[str(vuelta)]={'cuadros':0,'inicio_mono':t,'fin_mono':t}
                cuadro=f.copy(); cv2.putText(cuadro,f'Vuelta {vuelta}/4 | {tiempo:.2f} s',(10,28),cv2.FONT_HERSHEY_SIMPLEX,.65,(255,255,255),2)
                w.write(cuadro); ultimo=t; siguiente=max(siguiente+1/15,ahora-0.015) if siguiente else ahora+1/15
                self.stats[str(vuelta)]['cuadros']+=1; self.stats[str(vuelta)]['fin_mono']=t
        except Exception as e:self.error=str(e)
        finally:
            if w is not None:w.release()
    def imagen(self):
        with self.lock:return self.jpeg
    def cerrar(self):
        self.fin.set(); self.hilo.join(4)
        (self.ruta/'video_estado.json').write_text(json.dumps(dict(error=self.error,stats=self.stats),indent=2))
