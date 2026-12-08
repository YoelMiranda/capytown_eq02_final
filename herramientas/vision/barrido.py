#!/usr/bin/env python3
"""Barrido de la mesa con la cámara de la muñeca: para cada ángulo de la base toma una foto
mirando hacia abajo y guarda la pose de la brida. Uso: python3 barrido.py SALIDA j1 j1 j1 ..."""
import json, sys, time, os
import cv2
from pymycobot.mycobot import MyCobot
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
j1s = [float(v) for v in sys.argv[2:]] or [-90, -45, 0, 45, 90, 135]
J2 = [float(v) for v in os.environ.get('J2', '0').split(',')]
mc = MyCobot('/dev/ttyUSB0', 1000000); time.sleep(1)
q0 = mc.get_angles(); print('angulos actuales', q0)
if not q0: sys.exit('el brazo no responde')
# postura alta mirando abajo: hombro y codo para ~25 cm de altura, muñeca compensando
base = [0, 0, -60, -30, 0, 0]
cap = cv2.VideoCapture(0); cap.set(3, 640); cap.set(4, 480)
reg = []
def esperar(q, t=12):
    t0 = time.time()
    while time.time() - t0 < t:
        a = mc.get_angles()
        if a and max(abs(x - y) for x, y in zip(a, q)) < 2.0: return a
        time.sleep(0.2)
    return mc.get_angles()
for j1, j2 in [(a, b) for b in J2 for a in j1s]:
    q = [j1, j2] + base[2:]
    mc.send_angles(q, 25); a = esperar(q); time.sleep(0.6)
    for _ in range(6): cap.read()
    ok, img = cap.read()
    c = mc.get_coords()
    f = f'{out}/j1_{int(j1):+04d}_j2_{int(j2):+03d}.jpg'; cv2.imwrite(f, img)
    if not c:
        print('el brazo dejó de responder en', q, flush=True); break
    reg.append({'archivo': f, 'q': a, 'coords': c}); print(f, a, c, flush=True)
json.dump(reg, open(f'{out}/poses.json', 'w'), indent=1)
mc.send_angles(q0, 25); esperar(q0)
print('listo')
