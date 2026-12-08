"""Crea config/estaciones_pista.yaml con las bandejas de la pista de pruebas, a partir de
puntos de referencia ensenados (angulos J1..J6). Los convierte con nuestra FK al marco de
nuestro brazo. Son valores iniciales: hay que verificarlos con el brazo antes de usarlos.
No modifica estaciones.yaml.   Ejecutar dentro de estacion/:  python3 armar_pista.py"""
import copy
import math
import sys

import yaml

sys.path.insert(0, '.')
from estacion_eq02.fk import fk

# Referencias de la pista (grados): cuna, bandeja de cubos y bandeja de recepcion.
REF_CUNA = [127.2, 3.1, -87.4, -10.0, 4.3, -5.4]
REF_BANDEJA = [1.9, -56.1, -49.4, 17.6, 0.1, -45.7]
REF_RECEP = [19.3, -79.4, -1.6, -2.5, 1.3, -46.0]
PASO_MM = 64.0   # separacion entre ranuras, como en las 4 de E1


def xyz(q):
    return fk([math.radians(a) for a in q])


cx, cy, _ = xyz(REF_CUNA)
giro = math.atan2(cy, cx)     # orientacion de la referencia respecto al montaje de nuestro brazo


def a_nuestro(q):
    x, y, z = xyz(q)
    c, s = math.cos(-giro), math.sin(-giro)
    return [round(c * x - s * y, 1), round(s * x + c * y, 1), round(z, 1)]


bandeja, recep = a_nuestro(REF_BANDEJA), a_nuestro(REF_RECEP)
print('bandeja en nuestro marco:', bandeja, '(ranuras de E1: y ~ -220, x de 84 a -109)')
print('recepcion en nuestro marco:', recep)

cfg = yaml.safe_load(open('config/estaciones.yaml', encoding='utf-8'))
e1 = cfg['estaciones'][1]
ranuras = [[round(recep[0] + PASO_MM * k, 1), recep[1], recep[2]] for k in range(4)]
for n in (2, 3, 4):
    e = cfg['estaciones'][n]
    if n != 4:
        e['almacen_mm'] = copy.deepcopy(e1['almacen_mm'])
    e['recepcion_mm'] = copy.deepcopy(ranuras)
    e['yaw_brazo_deg'] = e1['yaw_brazo_deg']
    e['correccion_cuna_mm'] = copy.deepcopy(e1['correccion_cuna_mm'])
yaml.safe_dump(cfg, open('config/estaciones_pista.yaml', 'w', encoding='utf-8'), sort_keys=False, allow_unicode=True)
print('listo: config/estaciones_pista.yaml')
print('recepcion:', ranuras)
