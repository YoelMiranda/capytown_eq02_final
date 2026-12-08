#!/usr/bin/env python3
"""Captura para calibrar la cámara de la muñeca (intrínsecos + pose cámara->brida).

Busca un AprilTag 36h11 fijo sobre la mesa, lo centra en la imagen y toma fotos desde varias
poses de la brida alrededor. Guarda esquinas del tag, pose real de la brida (get_coords) y
ángulos. Uso (con la estación DETENIDA, el puerto debe estar libre):

  python3 captura_handeye.py SALIDA "x,y,z,rx,ry,rz" [id_tag]
"""
import json
import math
import os
import sys
import time

import cv2
import numpy as np
from pymycobot.mycobot import MyCobot

out = sys.argv[1]
inicio = [float(v) for v in sys.argv[2].split(',')]
ID = int(sys.argv[3]) if len(sys.argv) > 3 else None
os.makedirs(out, exist_ok=True)

mc = MyCobot('/dev/ttyUSB0', 1000000)
time.sleep(1)
cap = cv2.VideoCapture(0)
cap.set(3, 640)
cap.set(4, 480)
det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11),
                              cv2.aruco.DetectorParameters())


def leer(f, n=10):
    for _ in range(n):
        v = f()
        if v and len(v) == 6:
            return v
        time.sleep(0.1)
    return None


q_ini = leer(mc.get_angles)
if not q_ini:
    sys.exit('el brazo no responde')
print('ángulos iniciales', q_ini, flush=True)


def ir(c, t=10.0):
    mc.send_coords([round(v, 1) for v in c], 20, 1)
    t0 = time.time()
    while time.time() - t0 < t:
        time.sleep(0.3)
        a = leer(mc.get_coords, 3)
        if a and max(abs(a[i] - c[i]) for i in range(3)) < 3.0:
            break
    time.sleep(1.0)
    return leer(mc.get_coords)


def foto():
    for _ in range(6):
        cap.read()
    ok, img = cap.read()
    return img if ok else None


def tag(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cs, ids, _ = det.detectMarkers(g)
    if ids is None:
        return None, None
    for c, i in zip(cs, ids.ravel()):
        if ID is None or int(i) == ID:
            return int(i), c.reshape(4, 2)
    return None, None


# 1) estimación de la jacobiana (px por mm) con dos movimientos de prueba
base = ir(inicio)
img = foto()
i0, c0 = tag(img)
if c0 is None:
    sys.exit('no veo el tag en la pose inicial')
ID = i0
print('tag', ID, 'en', c0.mean(0).round(1), flush=True)
J = []
for d in ((15, 0), (0, 15)):
    r = ir([inicio[0] + d[0], inicio[1] + d[1]] + inicio[2:])
    _, c = tag(foto())
    if c is None:
        sys.exit('perdí el tag en la prueba de jacobiana')
    J.append((c.mean(0) - c0.mean(0)) / ((r[0] - base[0]) if d[0] else (r[1] - base[1])))
J = np.array(J)          # fila 0: px por mm en x; fila 1: px por mm en y
print('J', J.round(2), flush=True)

# 2) centrar el tag
pose = list(inicio)
for _ in range(4):
    r = ir(pose)
    _, c = tag(foto())
    if c is None:
        break
    err = np.array([320.0, 240.0]) - c.mean(0)
    if np.hypot(*err) < 12:
        break
    dm = np.linalg.solve(J.T, err)
    pose[0] += float(np.clip(dm[0], -40, 40))
    pose[1] += float(np.clip(dm[1], -40, 40))
print('centrado en', [round(v, 1) for v in pose], flush=True)

# 3) poses alrededor
perturb = []
for dz in (0, -30, 25):
    for dx, dy in ((0, 0), (25, 0), (-25, 0), (0, 25), (0, -25)):
        perturb.append((dx, dy, dz, 0, 0, 0))
for drz in (-35, 35):
    perturb.append((0, 0, 0, 0, 0, drz))
for drx, dry in ((8, 0), (-8, 0), (0, 8), (0, -8)):
    perturb.append((0, 0, 0, drx, dry, 0))

reg = []
for k, p in enumerate(perturb):
    c = [pose[i] + p[i] for i in range(6)]
    # rx cerca de ±180: sumar con envolvente
    c[3] = (c[3] + 180) % 360 - 180
    real = ir(c)
    img = foto()
    if real is None or img is None:
        print(k, 'sin lectura', flush=True)
        continue
    # el tag se mueve un poco: se corrige con J si quedó lejos del centro
    _, cs = tag(img)
    f = f'{out}/v{k:02d}.jpg'
    cv2.imwrite(f, img)
    q = leer(mc.get_angles)
    reg.append({'archivo': os.path.basename(f), 'pedido': c, 'real': real, 'q': q,
                'tag': ID, 'esquinas': None if cs is None else cs.tolist()})
    print(k, 'real', real, 'tag', None if cs is None else cs.mean(0).round(1), flush=True)

json.dump({'J': J.tolist(), 'centro': pose, 'vistas': reg}, open(f'{out}/captura.json', 'w'), indent=1)
mc.send_angles(q_ini, 20)
time.sleep(6)
print('listo', len([r for r in reg if r['esquinas']]), 'vistas con tag', flush=True)
