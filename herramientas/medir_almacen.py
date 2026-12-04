#!/usr/bin/env python3
"""Mide las 4 posiciones del almacén de E1, las revisa y las guarda en estaciones.yaml.
Ejecutar en el JetCobot:  python3 ~/eq02/medir_almacen.py
SUELTA LOS MOTORES: una persona debe sostener el brazo."""
import math
import re
import shutil
import sys
import time
from pathlib import Path

BASE = Path.home() / 'eq02/capytown_eq02_final-main/estacion'
sys.path.insert(0, str(BASE))
import yaml
from estacion_eq02 import ik
from pymycobot.mycobot import MyCobot

cfg = BASE / 'config/estaciones.yaml'
texto = cfg.read_text(encoding='utf-8')
za = float(yaml.safe_load(texto)['comun']['z_aproximacion_mm'])
patron = re.compile(r'(    almacen_mm:[^\n]*\n)((?:      - \[[^\]]*\]\n){4})')
if not patron.search(texto):
    sys.exit('No encontré el almacén de E1 en estaciones.yaml, no hago nada.')

mc = MyCobot('/dev/ttyUSB0', 1000000)
time.sleep(1)
if not mc.get_coords():
    sys.exit('El brazo no responde (¿otro programa usa el puerto?).')


def problema(c, anteriores, yaw):
    x, y, z, rx, ry, rz = c
    inclinada = max(180 - abs(rx), abs(ry))
    if inclinada > 6:
        return f'pinza inclinada {inclinada:.0f}° (máximo 6): enderézala'
    for i, p in enumerate(anteriores, 1):
        if math.hypot(x - p[0], y - p[1]) < 30:
            return f'está casi en el mismo sitio que la posición {i}'
    giro = math.radians(rz if yaw is None else yaw)
    for altura in (z, z + za):
        if not ik.resolver((x, y, altura), giro, [[0.0] * 6])['ok']:
            return 'el programa no puede llegar ahí con la pinza vertical: acércala un poco al brazo'
    if yaw is not None and abs((rz - yaw + 45) % 90 - 45) > 10:
        return f'pinza girada distinto que en la posición 1 ({rz:.0f}° contra {yaw:.0f}°)'
    return None


input('SOSTEN EL BRAZO con la mano y presiona Enter para soltarlo...')
mc.release_all_servos()
puntos, yaw = [], None
try:
    for n in range(1, 5):
        while True:
            input(f'\n[posición {n}] Pinza vertical rodeando el cubo, quieto, y Enter...')
            time.sleep(0.4)
            c = mc.get_coords()
            if not (isinstance(c, list) and len(c) == 6):
                print('  no pude leer, repite')
                continue
            mal = problema(c, puntos, yaw)
            if mal:
                print('  REPITE:', mal)
                continue
            puntos.append(c)
            yaw = c[5] if yaw is None else yaw
            print('  OK', c)
            break
finally:
    input('\nSIGUE SOSTENIENDO y presiona Enter para devolver la fuerza...')
    mc.power_on()

lineas = ''.join(f'      - [{p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f}]\n' for p in puntos)
nuevo = patron.sub(lambda m: m.group(1) + lineas, texto, count=1)
nuevo, n = re.subn(r'(?m)^(  yaw_almacen_deg: )-?[\d.]+', lambda m: f'{m.group(1)}{yaw:.1f}', nuevo)
if n != 1:
    sys.exit('No encontré yaw_almacen_deg; copia estos puntos a mano:\n' + lineas)
shutil.copy(cfg, f'{cfg}.antes_almacen')
cfg.write_text(nuevo, encoding='utf-8')
print(f'\nGuardado:\n{lineas}yaw_almacen_deg: {yaw:.1f}')
print(f'Para deshacer: cp {cfg}.antes_almacen {cfg}')
