import math, sys, yaml
sys.path.insert(0, '.')
from estacion_eq02.brazo import BrazoReal
from estacion_eq02.estrategia import EstrategiaDeCambio
cfg = yaml.safe_load(open('config/estaciones.yaml'))
c, e = cfg['comun'], cfg['estaciones'][1]
s = EstrategiaDeCambio(1, BrazoReal('/dev/ttyUSB0', 1000000, c['velocidad']), c, e)
w = math.radians(c['yaw_almacen_deg'])
for i, (x, y, z) in list(enumerate(e['almacen_mm'], 1))[3:]:
    input(f'Pon el cubo en la posicion {i}, aleja las manos y Enter...')
    s.reposo(); s.tomar(x, y, z, w); s.dejar(x, y, z, w); s.reposo()
print('Listo')
