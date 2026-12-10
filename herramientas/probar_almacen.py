#!/usr/bin/env python3
"""Prueba con el brazo real las ranuras medidas: en cada una toma el cubo y lo vuelve a dejar.
Ejecutar dentro de estacion/ (con el programa de estación DETENIDO):
    python3 ../herramientas/probar_almacen.py --rol 3 --bandeja almacen
    python3 ../herramientas/probar_almacen.py --rol 3 --bandeja recepcion --desde 2
"""
import argparse
import math
import sys
from pathlib import Path

import yaml

sys.path.insert(0, '.')
from estacion_eq02.brazo import BrazoReal  # noqa: E402
from estacion_eq02.estrategia import EstrategiaDeCambio  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--rol', type=int, required=True, choices=[1, 2, 3, 4])
ap.add_argument('--bandeja', default='almacen', choices=['almacen', 'recepcion'])
ap.add_argument('--config', default='config/estaciones_este_brazo.yaml')
ap.add_argument('--desde', type=int, default=1, help='primera ranura a probar (1-4)')
ap.add_argument('--puerto-serie', default='/dev/ttyUSB0')
a = ap.parse_args()

cfg = yaml.safe_load(Path(a.config).read_text(encoding='utf-8'))
c, e = cfg['comun'], cfg['estaciones'][a.rol]
s = EstrategiaDeCambio(a.rol, BrazoReal(a.puerto_serie, 1000000, c['velocidad']), c, e)
w = math.radians(c['yaw_almacen_deg'])
for i, (x, y, z) in list(enumerate(e[f'{a.bandeja}_mm'], 1))[a.desde - 1:]:
    input(f'Pon el cubo en {a.bandeja} {i}, aleja las manos y Enter...')
    s.reposo()
    s.tomar(x, y, z, w)
    s.dejar(x, y, z, w)
    s.reposo()
print('Listo')
