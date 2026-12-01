"""Simulación local: planta ideal con deslizamiento constante, sin hardware ni MQTT real."""
import argparse
import csv
import json
import math
from pathlib import Path
from .carrera import Carrera
from .control_odometria.reset_pose import DOCKS_MAP, componer, inversa
from estacion.app_equipo.estacion_simulada import EstacionSimulada

SEGURO = dict(autorizado=True,enlace=True,bandera_roja=False)


def integrar(p,v,w,dt):
    x,y,th = p
    if abs(w) > 1e-12:
        x += v/w*(math.sin(th+w*dt)-math.sin(th))
        y += v/w*(math.cos(th)-math.cos(th+w*dt))
    else:
        x += v*math.cos(th)*dt
        y += v*math.sin(th)*dt
    return x,y,math.atan2(math.sin(th+w*dt),math.cos(th+w*dt))


def simular(equipo=2, cd_real=.995, ca_real=.995, falla_en=None, callback=None, lazo_cerrado=False, cd_ini=1., ca_ini=1.):
    c = Carrera(equipo, lazo_cerrado=lazo_cerrado)
    c.cd, c.ca = cd_ini, ca_ini
    estaciones = {i:EstacionSimulada(i) for i in range(1,5)}
    real = DOCKS_MAP[1]
    odom = (0.,0.,0.)
    base = 1000000. # tiempo artificial; NO NTP real
    c.iniciar(0.,base,**SEGURO)
    mensajes, sensores = [],[]
    pendiente = None
    dt = .05
    for i in range(14401):
        t = i*dt
        seguridad = SEGURO | {'enlace': falla_en is None or t < falla_en}
        if pendiente and t >= pendiente[0]:
            _,est,res = pendiente
            mensajes.append((t,f'granprix/estacion/{est}/resultado',res))
            c.recibir_resultado(est,res,t,**seguridad)
            pendiente = None
        pose = componer(inversa(DOCKS_MAP[c.dock_esperado]),real) if c.estado == 'PIT' else None
        o = c.actualizar(t,base+t,odom,pose,t if pose is not None else None,t_odom=t,**seguridad)
        for topico,msg in o.mensajes:
            mensajes.append((t,topico,msg))
            if topico.endswith('/solicitud'):
                est = msg['dock']
                res = estaciones[est].atender(msg,equipo,base+t)
                pendiente = (t+res['t_cambio'],est,res)
        if i%2 == 0 or c.estado in ('FIN','FALLA'):
            sensores.append((t,*odom,*real,o.v,o.w,c.estado))
        if callback and i%10 == 0:
            callback(c,t,real)
        if c.estado in ('FIN','FALLA'):
            break
        real = integrar(real,o.v*cd_real,o.w*ca_real,dt)
        odom = integrar(odom,o.v,o.w,dt)
    return c,t,mensajes,sensores


def guardar(c,t,mensajes,sensores,carpeta):
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True,exist_ok=True)
    def csv_file(nombre,header,rows):
        with (carpeta/nombre).open('w',newline='',encoding='utf-8') as f:
            writer=csv.writer(f); writer.writerow(header); writer.writerows(rows)
    csv_file('sensores_simulados.csv',['t','odom_x','odom_y','odom_yaw','real_x','real_y','real_yaw','v','w','estado'],sensores)
    csv_file('mensajes_simulados.csv',['t','topico','contenido'],[(t,top,json.dumps(m)) for t,top,m in mensajes])
    csv_file('pits_simulados.csv',['vuelta','estacion','llegada','tiempo','error_antes_m','error_despues_m','angulo_antes_deg','angulo_despues_deg','reintentos','cd','ca','pieza'],
             [(p['vuelta'],p['estacion'],p['llegada'],p['tiempo'],math.hypot(*p['antes'][:2]),math.hypot(*p['despues'][:2]),math.degrees(p['antes'][2]),math.degrees(p['despues'][2]),p['reintentos'],p['cd'],p['ca'],p['pieza']) for p in c.pits])
    csv_file('vueltas_simuladas.csv',['vuelta','tiempo','s1','s2','s3','s4'],[(v['numero'],v['t_fin']-v['t_inicio'],*v['sectores']) for v in c.vueltas])
    from .tablero_simulado import generar_tablero
    generar_tablero(c,t,sensores,carpeta)
    (carpeta/'resumen.json').write_text(json.dumps(dict(modo='SIMULACION',estado=c.estado,motivo=c.motivo,tiempo=t,vueltas=len(c.vueltas),pits=len(c.pits),cd=c.cd,ca=c.ca),indent=2),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--equipo',type=int,default=2)
    p.add_argument('--salida',default='resultados_simulados')
    p.add_argument('--cd-real',type=float,default=.995)
    p.add_argument('--ca-real',type=float,default=.995)
    a=p.parse_args()
    c,t,m,s=simular(a.equipo,a.cd_real,a.ca_real)
    guardar(c,t,m,s,a.salida)
    print(f'SIMULACION: {c.estado}, {len(c.vueltas)}/4 vueltas, {len(c.pits)} pits, {t:.2f} s, cd={c.cd:.4f}, ca={c.ca:.4f}')
    if c.motivo: print(c.motivo)
    return 0 if c.estado=='FIN' else 1

if __name__=='__main__':
    raise SystemExit(main())
