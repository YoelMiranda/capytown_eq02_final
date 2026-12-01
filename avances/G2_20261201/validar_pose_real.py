"""Medida estacionaria en distancias reales. Nunca publica /cmd_vel."""
import argparse,time,math
from statistics import median

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--id',type=int,default=2);p.add_argument('--tamano',type=float,default=.028);p.add_argument('--distancias-cm',nargs='+',type=float,default=[12,20,28]);a=p.parse_args()
    import cv2
    from vision_real import medir_imagen
    cam=cv2.VideoCapture(0);cam.set(cv2.CAP_PROP_FRAME_WIDTH,640);cam.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
    if not cam.isOpened():raise RuntimeError('Camara no disponible')
    pruebas=[]
    try:
        for d in a.distancias_cm:
            input(f'Coloca el cuadrado negro de {a.tamano*100:.2f} cm recto, centrado, a {d} cm exactos. Enter: ')
            inicio=time.monotonic(); muestras=[]; total=0
            while time.monotonic()-inicio<4:
                ok,f=cam.read()
                if not ok:continue
                total+=1
                for tag in medir_imagen(f,a.tamano):
                    if tag['id']==a.id and tag['hamming']==0 and tag['pose'] is not None:muestras.append(tag['pose']);break
            if not muestras:print('SIN TAG'); pruebas.append(False);continue
            z=median(x['z'] for x in muestras)*100; ang=median(x['dth'] for x in muestras); x=median(x['x'] for x in muestras)*100; error=abs(z-d)
            aprobado=error<=2 and abs(ang)<=3 and abs(x)<=2 and len(muestras)>=.8*max(total,1)
            pruebas.append(aprobado)
            print(f'{len(muestras)}/{total} | Z={z:.2f} cm | error={error:.2f} cm | lateral={x:.2f} cm | yaw={ang:.2f} deg | '+('OK' if aprobado else 'REVISAR'))
    finally:cam.release()
    print('Diagnostico de pose estacionaria:', 'OK' if all(pruebas) else 'PENDIENTE')
    print('No certifica angulos inclinados, offset del montaje ni acople fisico.')
if __name__=='__main__':main()
