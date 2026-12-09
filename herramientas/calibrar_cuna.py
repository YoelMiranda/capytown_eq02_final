#!/usr/bin/env python3
"""Calibra la cuna de una estación: yaw_brazo_deg, correccion_cuna_mm, z_cuna_mm y yaw_pinza_deg.

Idea: con el brazo suelto se pone la pinza alrededor del cubo en la cuna del carrito, con el
carrito en DOS O MÁS poses distintas del dock (por ejemplo en la cruz y luego 5 cm más adelante
sobre el eje del dock). Para cada pose se anota lo que mide el carrito (/pit/medicion: dx, dy en
metros y dth en grados) y lo que lee el brazo (get_coords). Con eso:

  * yaw_brazo_deg sale de comparar el desplazamiento de la cuna visto por el carrito (marco del
    dock) con el visto por el brazo (su marco): es el giro entre los dos marcos.
  * correccion_cuna_mm es lo que falta para que geometria.cuna_en_brazo() caiga exactamente en
    lo medido (absorbe el error de brazo_en_dock).
  * z_cuna_mm es la altura media de la brida al agarrar en la cuna.
  * yaw_pinza_deg es el giro extra de la pinza respecto al rumbo del carrito (módulo 90°).

Ejecutar en la Jetson de la estación, con el programa de estación DETENIDO:
    python3 calibrar_cuna.py --rol 3
    python3 calibrar_cuna.py --rol 3 --config ~/eq02/hoy/estacion/config/estaciones_este_brazo.yaml

Sin pose del carrito a mano (no hay /pit/medicion): pongan el carrito en la cruz (0, 0, 0) y
después muévanlo a mano una distancia conocida a lo largo del eje del dock (p. ej. dx = 0.05).

SUELTA LOS MOTORES: una persona debe sostener el brazo.
"""
import argparse
import math
import shutil
import sys
import time
from pathlib import Path

import yaml

AQUI = Path(__file__).resolve().parent


def _geometria(est_dir=None):
    for cand in ([est_dir] if est_dir else []) + [AQUI.parent / 'estacion', AQUI / 'hoy' / 'estacion',
                                                 Path.home() / 'eq02' / 'hoy' / 'estacion']:
        if cand and (cand / 'estacion_eq02' / 'geometria.py').exists():
            sys.path.insert(0, str(cand))
            from estacion_eq02 import geometria
            return geometria
    sys.exit('No encontré estacion/estacion_eq02/geometria.py. Usen --config.')


def _norm90(grados):
    """Ángulo equivalente en [-45, 45): girar la pinza 90° da el mismo agarre de un cubo."""
    return (grados + 45.0) % 90.0 - 45.0


def ajustar(muestras, brazo_en_dock=(0.0, -0.29), cuna_en_carrito=(0.0, -0.11), geometria=None):
    """muestras: lista de ((dx, dy, dth_deg), (x, y, z, rx, ry, rz)) con dx, dy en m y x, y, z en mm.

    Devuelve dict con yaw_brazo_deg, correccion_cuna_mm, z_cuna_mm, yaw_pinza_deg y los
    diagnósticos residuo_mm (error de ajuste por punto) y escala (|desplazamiento brazo| /
    |desplazamiento carrito|; debería ser ~1).
    """
    g = geometria or _geometria()
    if len(muestras) < 2:
        raise ValueError('hacen falta al menos 2 poses distintas del carrito')
    cunas = [g.cuna_en_dock(dx, dy, dth, tuple(cuna_en_carrito)) for (dx, dy, dth), _ in muestras]
    # puntos de la cuna en el marco del dock relativos al eje del brazo, en mm
    D = [((cx - brazo_en_dock[0]) * 1000.0, (cy - brazo_en_dock[1]) * 1000.0) for cx, cy, _ in cunas]
    P = [(c[0], c[1]) for _, c in muestras]
    n = len(muestras)
    dmx, dmy = sum(d[0] for d in D) / n, sum(d[1] for d in D) / n
    pmx, pmy = sum(p[0] for p in P) / n, sum(p[1] for p in P) / n
    # Procrustes 2D sin escala: P ≈ R(-a)·D + t  (dock_a_brazo rota en -yaw_brazo)
    s_cos = s_sin = 0.0
    norma_d = norma_p = 0.0
    for (dx, dy), (px, py) in zip(D, P):
        ux, uy, vx, vy = dx - dmx, dy - dmy, px - pmx, py - pmy
        s_cos += ux * vx + uy * vy
        s_sin += ux * vy - uy * vx
        norma_d += ux * ux + uy * uy
        norma_p += vx * vx + vy * vy
    if norma_d < 20.0 ** 2:
        raise ValueError('las poses del carrito están a menos de 2 cm entre sí: muévanlo más (≥ 4 cm)')
    giro = math.atan2(s_sin, s_cos)          # = -yaw_brazo
    yaw_brazo = -giro
    corr_x = corr_y = 0.0
    for (dx, dy, dth), c in muestras:
        cx, cy, _ = g.cuna_en_dock(dx, dy, dth, tuple(cuna_en_carrito))
        bx, by = g.dock_a_brazo(cx, cy, tuple(brazo_en_dock), math.degrees(yaw_brazo))
        corr_x += c[0] - bx
        corr_y += c[1] - by
    corr = (corr_x / n, corr_y / n)
    cfg_est = {'brazo_en_dock': list(brazo_en_dock), 'yaw_brazo_deg': math.degrees(yaw_brazo),
               'correccion_cuna_mm': list(corr)}
    cfg_comun = {'cuna_en_carrito': list(cuna_en_carrito)}
    residuos, pinzas = [], []
    for (dx, dy, dth), c in muestras:
        x, y, yaw_cubo = g.cuna_en_brazo(dx, dy, dth, cfg_est, cfg_comun)
        residuos.append(math.hypot(c[0] - x, c[1] - y))
        pinzas.append(_norm90(c[5] - math.degrees(yaw_cubo)))
    # promedio circular con periodo 90°
    ang = math.atan2(sum(math.sin(math.radians(4 * p)) for p in pinzas),
                     sum(math.cos(math.radians(4 * p)) for p in pinzas)) / 4
    return {
        'yaw_brazo_deg': round(math.degrees(yaw_brazo), 1),
        'correccion_cuna_mm': [round(corr[0], 1), round(corr[1], 1)],
        'z_cuna_mm': round(sum(c[2] for _, c in muestras) / n, 1),
        'yaw_pinza_deg': round(math.degrees(ang), 1),
        'residuo_mm': [round(r, 1) for r in residuos],
        'escala': round(math.sqrt(norma_p / norma_d), 3),
    }


def _pedir_pose(n):
    while True:
        t = input(f'\n[pose {n}] dx dy dth del carrito (m m °, lo que dice /pit/medicion; '
                  f'Enter = 0 0 0, "fin" para terminar): ').strip()
        if t.lower() == 'fin':
            return None
        if not t:
            return (0.0, 0.0, 0.0)
        try:
            dx, dy, dth = (float(v.replace(',', '.')) for v in t.split())
            if abs(dx) > 0.3 or abs(dy) > 0.3:
                print('  ¿metros? dx y dy van en metros (5 cm = 0.05)')
                continue
            return (dx, dy, dth)
        except ValueError:
            print('  escriban tres números separados por espacio, p. ej.: 0.05 -0.01 1.5')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rol', type=int, required=True, choices=[1, 2, 3, 4])
    ap.add_argument('--config', default=None)
    ap.add_argument('--puerto-serie', default='/dev/ttyUSB0')
    a = ap.parse_args(argv)

    if a.config:
        cfg_path = Path(a.config).expanduser()
        g = _geometria(cfg_path.resolve().parents[1])
    else:
        g = _geometria()
        cfg_path = Path(g.__file__).resolve().parents[1] / 'config' / 'estaciones_este_brazo.yaml'
    if not cfg_path.exists():
        sys.exit(f'No existe {cfg_path}. Copien primero la plantilla: '
                 f'cp {cfg_path.parent}/estaciones_E{a.rol}.yaml {cfg_path}')
    doc = yaml.safe_load(cfg_path.read_text(encoding='utf-8'))
    comun, est = doc['comun'], doc['estaciones'][a.rol]

    from pymycobot.mycobot import MyCobot
    mc = MyCobot(a.puerto_serie, 1000000)
    time.sleep(1)
    if not mc.get_coords():
        sys.exit('El brazo no responde (¿otro programa usa el puerto? ¿la estación sigue corriendo?).')

    print(f'Estación E{a.rol} · {cfg_path}\nMínimo 2 poses, separadas ≥ 4 cm (mejor 3: cruz, +5 cm, −5 cm).')
    input('SOSTEN EL BRAZO con la mano y presiona Enter para soltarlo...')
    mc.release_all_servos()
    muestras = []
    try:
        while True:
            pose = _pedir_pose(len(muestras) + 1)
            if pose is None:
                if len(muestras) >= 2:
                    break
                print('  faltan poses (mínimo 2)')
                continue
            input('  Pinza vertical rodeando el cubo EN LA CUNA, a la altura de agarre, quieto, y Enter...')
            time.sleep(0.4)
            c = mc.get_coords()
            if not (isinstance(c, list) and len(c) == 6):
                print('  no pude leer, repite esta pose')
                continue
            inclinada = max(180 - abs(c[3]), abs(c[4]))
            if inclinada > 6:
                print(f'  REPITE: pinza inclinada {inclinada:.0f}°')
                continue
            muestras.append((pose, c))
            print('  OK', [round(v, 1) for v in c])
    finally:
        input('\nSIGUE SOSTENIENDO y presiona Enter para devolver la fuerza...')
        mc.power_on()

    r = ajustar(muestras, tuple(est.get('brazo_en_dock', (0.0, -0.29))),
                tuple(comun.get('cuna_en_carrito', (0.0, -0.11))), g)
    print('\nResultado:')
    for k, v in r.items():
        print(f'  {k}: {v}')
    if max(r['residuo_mm']) > 10 or not 0.8 <= r['escala'] <= 1.2:
        print('AVISO: el ajuste no cierra bien (residuo > 10 mm o escala lejos de 1). Revisen que las '
              'poses del carrito sean las que medía /pit/medicion en ese momento.')
    if input('\n¿Guardar en el yaml? (s/N) ').strip().lower() != 's':
        print('No guardé nada.')
        return
    est['yaw_brazo_deg'] = r['yaw_brazo_deg']
    est['correccion_cuna_mm'] = r['correccion_cuna_mm']
    comun['z_cuna_mm'] = r['z_cuna_mm']
    comun['yaw_pinza_deg'] = r['yaw_pinza_deg']
    copia = cfg_path.with_name(cfg_path.name + '.antes_cuna')
    shutil.copy(cfg_path, copia)
    cfg_path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding='utf-8')
    print(f'Guardado. Para deshacer: cp {copia} {cfg_path}')


if __name__ == '__main__':
    main()
