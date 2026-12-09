#!/usr/bin/env python3
"""Mide las ranuras de una bandeja (almacén o recepción) de cualquier estación con el brazo
suelto, las revisa con nuestra IK y las guarda en el yaml de ese brazo.

Ejecutar en la Jetson de la estación (con el programa de estación DETENIDO):
    python3 medir_almacen.py --rol 3 --bandeja almacen
    python3 medir_almacen.py --rol 3 --bandeja recepcion
    python3 medir_almacen.py --rol 4 --bandeja recepcion --caja     # recepción = una caja
    python3 medir_almacen.py --rol 2 --bandeja almacen --config ~/eq02/hoy/estacion/config/estaciones_este_brazo.yaml

--config por defecto: <estacion>/config/estaciones_este_brazo.yaml, buscando <estacion> junto a
este script (repo o copia en ~/eq02). Antes de escribir deja una copia <archivo>.antes_<bandeja>.

SUELTA LOS MOTORES: una persona debe sostener el brazo.

Nota: `yaw_almacen_deg` es uno solo por brazo y se usa también para dejar en recepción. Se
escribe al medir el almacén (o la recepción de E4, que no tiene almacén); en los demás casos
solo se compara con el que ya está.
"""
import argparse
import math
import shutil
import sys
import time
from pathlib import Path

import yaml


def buscar_estacion() -> Path:
    aqui = Path(__file__).resolve().parent
    for cand in (aqui.parent / 'estacion', aqui / 'estacion', aqui / 'hoy' / 'estacion',
                 Path.home() / 'eq02' / 'hoy' / 'estacion', Path.home() / 'eq02' / 'estacion'):
        if (cand / 'estacion_eq02' / 'ik.py').exists():
            return cand
    sys.exit('No encontré la carpeta estacion/ (con estacion_eq02/ik.py). Usen --config.')


def problema(c, anteriores, yaw_ref, ik, za, caja=False):
    """None si el punto sirve; si no, qué corregir. c = get_coords() = [x, y, z, rx, ry, rz]."""
    x, y, z, rx, ry, rz = c
    inclinada = max(180 - abs(rx), abs(ry))
    if inclinada > 6:
        return f'pinza inclinada {inclinada:.0f}° (máximo 6): enderézala'
    if not caja:
        for i, p in enumerate(anteriores, 1):
            if math.hypot(x - p[0], y - p[1]) < 30:
                return f'está casi en el mismo sitio que la posición {i}'
    giro = math.radians(rz if yaw_ref is None else yaw_ref)
    for altura in (z, z + za):
        if not ik.resolver((x, y, altura), giro, [[0.0] * 6])['ok']:
            return 'el programa no puede llegar ahí con la pinza vertical: acércala un poco al brazo'
    if yaw_ref is not None and abs((rz - yaw_ref + 45) % 90 - 45) > 10:
        return f'pinza girada distinto que la referencia ({rz:.0f}° contra {yaw_ref:.0f}°)'
    return None


def guardar(cfg_path: Path, doc: dict, rol: int, bandeja: str, puntos, yaw, escribir_yaw: bool):
    clave = f'{bandeja}_mm'
    doc['estaciones'][rol][clave] = [[round(p[0], 1), round(p[1], 1), round(p[2], 1)] for p in puntos]
    if escribir_yaw:
        doc['comun']['yaw_almacen_deg'] = round(yaw, 1)
    copia = cfg_path.with_name(f'{cfg_path.name}.antes_{bandeja}')
    shutil.copy(cfg_path, copia)
    cfg_path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding='utf-8')
    return copia


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rol', type=int, required=True, choices=[1, 2, 3, 4])
    ap.add_argument('--bandeja', required=True, choices=['almacen', 'recepcion'])
    ap.add_argument('--config', default=None)
    ap.add_argument('--n', type=int, default=4, help='ranuras a medir (4)')
    ap.add_argument('--caja', action='store_true',
                    help='la bandeja es una caja: se mide 1 punto y se repite n veces')
    ap.add_argument('--puerto-serie', default='/dev/ttyUSB0')
    a = ap.parse_args(argv)

    est_dir = Path(a.config).expanduser().resolve().parents[1] if a.config else buscar_estacion()
    cfg_path = Path(a.config).expanduser() if a.config else est_dir / 'config' / 'estaciones_este_brazo.yaml'
    if not cfg_path.exists():
        sys.exit(f'No existe {cfg_path}. Copien primero la plantilla de su estación, p. ej.\n'
                 f'  cp {est_dir}/config/estaciones_E{a.rol}.yaml {cfg_path}')
    sys.path.insert(0, str(est_dir))
    from estacion_eq02 import ik

    doc = yaml.safe_load(cfg_path.read_text(encoding='utf-8'))
    if a.rol == 4 and a.bandeja == 'almacen':
        sys.exit('E4 no tiene almacén (solo descarga): midan --bandeja recepcion.')
    if a.rol == 1 and a.bandeja == 'recepcion':
        sys.exit('E1 no tiene recepción (solo carga): midan --bandeja almacen.')
    za = float(doc['comun'].get('z_aproximacion_mm', 30))
    escribir_yaw = a.bandeja == 'almacen' or a.rol == 4
    yaw_ref = None if escribir_yaw else float(doc['comun'].get('yaw_almacen_deg', 0.0))
    n_medir = 1 if a.caja else a.n

    from pymycobot.mycobot import MyCobot
    mc = MyCobot(a.puerto_serie, 1000000)
    time.sleep(1)
    if not mc.get_coords():
        sys.exit('El brazo no responde (¿otro programa usa el puerto? ¿la estación sigue corriendo?).')

    print(f'Estación E{a.rol} · {a.bandeja} · {cfg_path}')
    input('SOSTEN EL BRAZO con la mano y presiona Enter para soltarlo...')
    mc.release_all_servos()
    puntos = []
    try:
        for n in range(1, n_medir + 1):
            while True:
                input(f'\n[{a.bandeja} {n}/{n_medir}] Pinza vertical rodeando el cubo (a la altura de agarre), '
                      f'quieto, y Enter...')
                time.sleep(0.4)
                c = mc.get_coords()
                if not (isinstance(c, list) and len(c) == 6):
                    print('  no pude leer, repite')
                    continue
                mal = problema(c, puntos, yaw_ref, ik, za, caja=a.caja)
                if mal:
                    print('  REPITE:', mal)
                    continue
                puntos.append(c)
                if yaw_ref is None:
                    yaw_ref = c[5]
                print('  OK', [round(v, 1) for v in c])
                break
    finally:
        input('\nSIGUE SOSTENIENDO y presiona Enter para devolver la fuerza...')
        mc.power_on()

    if a.caja:
        puntos = puntos * a.n
    zs = [p[2] for p in puntos]
    if max(zs) - min(zs) > 8 and not a.caja:
        print(f'\nAVISO: las alturas varían {max(zs) - min(zs):.1f} mm entre ranuras. Si la bandeja es plana, '
              f'probablemente la pinza no estaba a la misma altura: conviene repetir las más altas/bajas.')
    if not escribir_yaw:
        print(f'(yaw_almacen_deg se mantiene en {doc["comun"].get("yaw_almacen_deg")}: se usa también aquí)')
    copia = guardar(cfg_path, doc, a.rol, a.bandeja, puntos, yaw_ref, escribir_yaw)
    print(f'\nGuardado en {cfg_path}:')
    for p in doc['estaciones'][a.rol][f'{a.bandeja}_mm']:
        print('  ', p)
    if escribir_yaw:
        print(f'yaw_almacen_deg: {doc["comun"]["yaw_almacen_deg"]}')
    print(f'Para deshacer: cp {copia} {cfg_path}')


if __name__ == '__main__':
    main()
