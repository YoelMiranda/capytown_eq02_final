#!/usr/bin/env python3
"""Valida la carpeta de evidencia de una tanda (reto, sección 9) antes de entregar.

    python herramientas/validar_evidencia.py evidencia/tanda_oficial

Revisa nombres de archivo, columnas de los CSV y que haya un video por vuelta. Es nuestra
versión mientras el curso no publique `evaluacion/validador_evidencia.py`; cuando salga,
corran también el oficial.
"""

import csv
import sys
from pathlib import Path

COLUMNAS = {
    'sensores.csv': ['t', 'x', 'y', 'theta', 'v', 'w', 'ax', 'ay', 'az', 'gx', 'gy', 'gz', 'bateria'],
    'vueltas.csv': ['vuelta', 'inicio', 'fin', 'tiempo', 's1', 's2', 's3', 's4', 'intervenciones', 'valida'],
    'pits.csv': ['vuelta', 'estacion', 'llegada', 't_pit', 'err_pos_antes_cm', 'err_ang_antes_deg',
                 'err_pos_despues_cm', 'err_ang_despues_deg', 'reintentos', 'cd', 'ca', 'pieza'],
    'intervenciones.csv': ['t', 'tipo', 'origen', 'descripcion'],
    'mensajes.csv': ['t', 'direccion', 'topico', 'contenido'],
}


def validar(carpeta: Path) -> list[str]:
    errores = []
    filas = {}
    for nombre, cols in COLUMNAS.items():
        ruta = carpeta / nombre
        if not ruta.exists():
            errores.append(f'falta {nombre}')
            continue
        with ruta.open(encoding='utf-8') as f:
            lector = csv.DictReader(f)
            faltan = [c for c in cols if c not in (lector.fieldnames or [])]
            if faltan:
                errores.append(f'{nombre}: faltan columnas {faltan}')
            filas[nombre] = list(lector)
    vueltas = len(filas.get('vueltas.csv', []))
    if 'vueltas.csv' in filas and vueltas == 0:
        errores.append('vueltas.csv no tiene filas')
    if 'sensores.csv' in filas and len(filas['sensores.csv']) < 10:
        errores.append('sensores.csv tiene muy pocas filas (¿corrió el grabador?)')
    for n in range(1, vueltas + 1):
        if not (carpeta / 'videos' / f'lap{n:02d}.mp4').exists():
            errores.append(f'falta videos/lap{n:02d}.mp4')
    bag = carpeta / 'bags' / 'tanda'
    if not (bag / 'metadata.yaml').exists():
        errores.append('falta el bag en bags/tanda/ (metadata.yaml)')
    pits = filas.get('pits.csv', [])
    if pits:
        mejora = sum(1 for p in pits if float(p['err_pos_despues_cm'] or 0) <= float(p['err_pos_antes_cm'] or 0))
        print(f'pits: {len(pits)} · error después <= antes en {100 * mejora / len(pits):.0f} % (la rúbrica pide >= 70 %)')
    return errores


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    carpeta = Path(argv[0] if argv else 'evidencia/tanda_oficial')
    errores = validar(carpeta)
    for e in errores:
        print('ERROR:', e)
    print('OK: evidencia completa' if not errores else f'{len(errores)} problema(s)')
    return 1 if errores else 0


if __name__ == '__main__':
    sys.exit(main())
