#!/usr/bin/env python3
"""Calibración de la cámara de la muñeca: sobre puntos conocidos, pinza vertical, a la altura
dada, foto en el punto y con desplazamientos de la brida. Uso:
  python3 calib.py SALIDA z_brida yaw x1,y1 x2,y2 ..."""
import json, os, sys, time
import cv2
from pymycobot.mycobot import MyCobot
out, zb, yaw = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
pts = [tuple(float(v) for v in p.split(',')) for p in sys.argv[4:]]
os.makedirs(out, exist_ok=True)
mc = MyCobot('/dev/ttyUSB0', 1000000); time.sleep(1)
q0 = mc.get_angles(); print('angulos', q0, flush=True)
if not q0: sys.exit('el brazo no responde')
cap = cv2.VideoCapture(0); cap.set(3, 640); cap.set(4, 480)
def leer(f, n=8):
    for _ in range(n):
        c = f()
        if c: return c
        time.sleep(0.1)
def ir(c, t=12):
    mc.send_coords(c, 20, 1)        # modo 1: lineal
    t0 = time.time()
    while time.time() - t0 < t:
        time.sleep(0.3)
        a = leer(mc.get_coords, 3)
        if a and max(abs(a[i] - c[i]) for i in range(3)) < 2.0: break
    time.sleep(0.8)
    return leer(mc.get_coords)
reg = []
for k, (x, y) in enumerate(pts):
    for dx, dy in ((0, 0), (20, 0), (0, 20), (-20, 0), (0, -20), (0, 0)):
        c = [x + dx, y + dy, zb, 180.0, 0.0, yaw]
        real = ir(c)
        for _ in range(6): cap.read()
        ok, img = cap.read()
        f = f'{out}/p{k}_{dx:+d}_{dy:+d}.jpg'; cv2.imwrite(f, img)
        reg.append({'archivo': f, 'pedido': c, 'real': real, 'q': leer(mc.get_angles)})
        print(f, 'real', real, flush=True)
json.dump(reg, open(f'{out}/poses.json', 'w'), indent=1)
mc.send_angles(q0, 20); time.sleep(6)
print('listo')
