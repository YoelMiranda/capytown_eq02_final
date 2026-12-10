"""Programa de estación del equipo 02.

    python -m estacion_eq02 --rol 2                         # brazo real, broker 192.168.50.10
    python -m estacion_eq02 --rol 2 --brazo simulado --broker localhost --turno abierto
    python -m estacion_eq02 --rol 1 --probar                # recorre los puntos sin MQTT

El rol también se puede sacar de la IP (192.168.50.21 a .24) con --rol auto.
"""

import argparse
import logging
import socket
import sys
import threading
from pathlib import Path

import yaml

from .estrategia import EstrategiaDeCambio, PoseDock


def rol_por_ip() -> int | None:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('192.168.50.10', 1883))
        ip = s.getsockname()[0]
        s.close()
    except OSError:
        return None
    ultimo = int(ip.split('.')[-1])
    return ultimo - 20 if 21 <= ultimo <= 24 else None


CONFIG_DIR = Path(__file__).resolve().parents[1] / 'config'


def config_por_defecto() -> Path:
    """En cada Jetson la configuración medida de ESE brazo se llama estaciones_este_brazo.yaml
    (no se versiona: ver .gitignore). Si no existe, se usa la plantilla genérica."""
    propia = CONFIG_DIR / 'estaciones_este_brazo.yaml'
    return propia if propia.exists() else CONFIG_DIR / 'estaciones.yaml'


def cargar_config(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding='utf-8'))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='estacion_eq02')
    ap.add_argument('--rol', default='auto', help='1, 2, 3, 4 o auto (por IP)')
    ap.add_argument('--config', default=None,
                    help='por defecto config/estaciones_este_brazo.yaml si existe, si no config/estaciones.yaml')
    ap.add_argument('--broker', default='192.168.50.10')
    ap.add_argument('--puerto', type=int, default=1883)
    ap.add_argument('--usuario', default='', help='por defecto estacionN')
    ap.add_argument('--brazo', choices=['real', 'simulado'], default='real')
    ap.add_argument('--puerto-serie', default='/dev/ttyTHS1')
    ap.add_argument('--turno', choices=['auto', 'abierto'], default='auto',
                    help='abierto = acepta a cualquier equipo (solo para pruebas)')
    ap.add_argument('--probar', action='store_true', help='hace un cambio con pose (0,0,0) y sale')
    ap.add_argument('--forzar', action='store_true',
                    help='mueve el brazo real aunque la configuración diga sin_medir: true')
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    rol = rol_por_ip() if a.rol == 'auto' else int(a.rol)
    if rol not in (1, 2, 3, 4):
        sys.exit('no pude saber el rol: usen --rol 1..4')
    ruta = Path(a.config) if a.config else config_por_defecto()
    cfg = cargar_config(ruta)
    logging.info('configuración: %s', ruta)
    if cfg.get('sin_medir') and a.brazo == 'real' and not a.forzar:
        sys.exit(f'{ruta.name} dice sin_medir: true (son valores de otra mesa). Midan este brazo con '
                 f'herramientas/medir_almacen.py y herramientas/calibrar_cuna.py, borren la línea '
                 f'sin_medir y vuelvan a arrancar (o usen --forzar bajo su responsabilidad).')
    comun, est_cfg = cfg['comun'], cfg['estaciones'][rol]

    if a.brazo == 'real':
        from .brazo import BrazoReal
        brazo = BrazoReal(a.puerto_serie, 1000000, int(comun.get('velocidad', 40)))
    else:
        from .brazo import BrazoSimulado
        brazo = BrazoSimulado(velocidad=int(comun.get('velocidad', 40)))
    estrategia = EstrategiaDeCambio(rol, brazo, comun, est_cfg, threading.Event())

    if a.probar:
        estrategia.preparar()
        r = estrategia.cambiar(PoseDock(0.0, 0.0, 0.0), None)
        print(r)
        return 0 if r.ok else 1

    from .servicio import correr
    logging.info('estación E%d (%s) · brazo %s · broker %s', rol,
                 {1: 'carga A', 2: 'A→B', 3: 'B→C', 4: 'descarga C'}[rol], a.brazo, a.broker)
    correr(rol, estrategia, comun, a.broker, a.puerto, a.usuario or f'estacion{rol}', a.turno)
    return 0


if __name__ == '__main__':
    sys.exit(main())
