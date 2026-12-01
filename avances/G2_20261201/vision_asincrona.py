"""Captura continua, deteccion aparte; no espera a la cámara desde control."""
import time, threading, math
import cv2
from acople_visual_real import medir_dock

class VisionAsincrona:
    def __init__(self,tamano_tag=.06,camara_x=0.,camara_y=0.):
        self.tamano_tag=tamano_tag; self.camara_x=camara_x; self.camara_y=camara_y
        self.cam=cv2.VideoCapture(0)
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH,640); self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
        self.cam.set(cv2.CAP_PROP_FPS,30); self.cam.set(cv2.CAP_PROP_BUFFERSIZE,1)
        if not self.cam.isOpened(): self.cam.release(); raise RuntimeError('Camara no disponible')
        self.lock=threading.Lock(); self.fin=threading.Event(); self.frame=None; self.t_frame=None
        self.estacion=None; self.generacion=0; self.lectura=(None,None); self.error=None
        self.hilo=threading.Thread(target=self.capturar,daemon=True)
        self.detector=threading.Thread(target=self.procesar,daemon=True)
        self.hilo.start(); self.detector.start()
    def capturar(self):
        try:
            while not self.fin.is_set():
                ok,f=self.cam.read(); t=time.monotonic()
                if not ok: raise RuntimeError('Captura fallida')
                if f.shape[:2]!=(480,640):raise RuntimeError('Resolucion invalida')
                with self.lock:self.frame,self.t_frame=f,t
        except Exception as e:
            with self.lock:self.error=str(e); self.frame=None; self.lectura=(None,None)
        finally:self.cam.release()
    def procesar(self):
        anterior=None
        while not self.fin.wait(.01):
            with self.lock:
                f,t,e,g=self.frame,self.t_frame,self.estacion,self.generacion
            if f is None or e not in (1,2,3,4) or (t,g)==anterior:continue
            anterior=t,g
            try:
                pose=medir_dock(f,e,self.tamano_tag,self.camara_x,self.camara_y)
                if pose is not None and not all(math.isfinite(x) for x in pose):pose=None
                with self.lock:
                    if g==self.generacion:self.lectura=(pose,t if pose is not None else None)
            except Exception as exc:
                with self.lock:self.error=str(exc); self.lectura=(None,None)
    def leer(self,estacion):
        with self.lock:
            if estacion!=self.estacion:
                self.estacion=estacion; self.generacion+=1; self.lectura=(None,None)
            p,t=self.lectura
            if t is None or not 0<=time.monotonic()-t<=.15:return None,None
            return p,t
    def snapshot(self):
        with self.lock:return self.frame,self.t_frame
    @property
    def ultima_estacion(self):return self.estacion
    @property
    def ultima_pose(self):return self.lectura[0]
    @property
    def ultimo_t_pose(self):return self.lectura[1]
    @property
    def ultimo_frame(self):
        f,t=self.snapshot()
        return f if t is not None and time.monotonic()-t<=.5 else None
    def cerrar(self):
        self.fin.set(); self.hilo.join(3); self.detector.join(3)
        if self.hilo.is_alive():print('Advertencia: camara bloqueada')
