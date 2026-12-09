#!/usr/bin/env python3
"""Simulación integrada de una tanda completa (E1->E2->E3->E4, varias vueltas) SIN hardware
ni ROS: usa el brazo simulado (brazo.py) y la lógica real de cada estación (estrategia.py,
ik.py, servicio.py). No reemplaza la prueba con el carrito real: busca errores de LÓGICA
(excepciones, bloqueos, cuna que se llena, IK que no llega en el borde de la tolerancia) que
no dependen de medir la mesa, para no perder el jueves depurando código en vez de calibrando.

Fases: A) alcance de la IK, en dos ventanas de pose del carrito:
          - la del CARRITO (dy_objetivo ± tol_pos, ± tol_ang de carrito.yaml): lo que pasa de verdad;
          - la de la ESTACIÓN (± tol_pos_m, ± tol_ang_deg de estaciones_E<n>.yaml): peor caso que
            la estación todavía acepta (p. ej. si la cámara del carrito mide mal ~2 cm).
       D) compara mitigaciones de alcance que se pueden hacer en la configuración.
       B) cuánto error de medición tolera E3/E4 antes de que la IK empiece a fallar.
       C) tanda completa por la capa de servicio real (MQTT simulado, hilos, tiempos de pit).

Uso:
    python herramientas/simular_carrera_integrada.py            # ~3-5 min
    python herramientas/simular_carrera_integrada.py --tandas 6 --muestras-alcance 150 --semilla 2   # más lento
"""
import argparse
import math
import random
import sys
import time
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'estacion'))


class _RelojFalso:
    """BrazoSimulado y servicio.py miden el movimiento con time.time()/time.sleep() reales
    (correcto para una demo en vivo). Para simular miles de cambios hace falta que el tiempo
    avance solo cuando algo lo pide (sleep) y no con el reloj de pared: así la física del
    brazo simulado (velocidad angular, llegada, t_pinza_s, t_lista_s) sigue siendo correcta
    pero la corrida entera dura segundos de CPU en vez de horas."""

    def __init__(self, t0=1_700_000_000.0):
        self.t = t0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += max(0.0, s)


_real_time, _real_sleep = time.time, time.sleep   # para el reloj de SEGURIDAD del propio arnés
_reloj = _RelojFalso()
time.time = _reloj.time
time.sleep = _reloj.sleep

from estacion_eq02.brazo import BrazoSimulado  # noqa: E402
from estacion_eq02.estrategia import PIEZA_RECIBE, EstrategiaDeCambio, PoseDock  # noqa: E402
from estacion_eq02.servicio import Estacion  # noqa: E402


class BrazoInstantaneo:
    """El mismo doble de prueba de estacion/tests/conftest.py: llega al instante. Sirve para
    las fases A/B (miles de IK), donde solo importa si ik.resolver() encuentra solución, no
    cuánto tarda el servo en llegar — así cada intento cuesta microsegundos de CPU en vez de
    segundos simulados."""

    def __init__(self, *a, **kw):
        self.q = [0.0] * 6

    def leer_angulos(self):
        return list(self.q)

    def enviar_angulos(self, q, velocidad=None):
        self.q = list(q)

    def esperar_llegada(self, q, tol_deg=2.0, timeout=8.0, al_leer=None, parada=None):
        return (not (parada and parada.is_set())), list(q)

    def pinza(self, valor, velocidad=None):
        pass

    def detener(self):
        pass


CARRITO_YAML = RAIZ / 'carrito/capytown_granprix/config/carrito.yaml'


def ventana_carrito():
    """(dy_objetivo, tol_pos, tol_ang_deg) del piloto en carrito.yaml."""
    doc = yaml.safe_load(CARRITO_YAML.read_text(encoding='utf-8'))
    for nodo in doc.values():
        p = (nodo or {}).get('ros__parameters', {})
        if 'dy_objetivo' in p:
            return float(p['dy_objetivo']), float(p['tol_pos']), float(p['tol_ang_deg'])
    return 0.0, 0.012, 5.0


ARCHIVO_POR_ROL = {
    1: RAIZ / 'estacion/config/estaciones_E1.yaml',
    2: RAIZ / 'estacion/config/estaciones_E2.yaml',
    3: RAIZ / 'estacion/config/estaciones_E3.yaml',
    4: RAIZ / 'estacion/config/estaciones_E4.yaml',
}


def sin_medir():
    """Estaciones cuyo yaml todavía dice sin_medir: true (sus resultados no dicen nada de su mesa)."""
    return {rol for rol, f in ARCHIVO_POR_ROL.items()
            if yaml.safe_load(f.read_text(encoding='utf-8')).get('sin_medir')}


SIN_MEDIR = sin_medir()


def cargar(rol):
    doc = yaml.safe_load(ARCHIVO_POR_ROL[rol].read_text(encoding='utf-8'))
    return doc['comun'], doc['estaciones'][rol]


def pose_aleatoria(R, tol_pos_m, tol_ang_deg, borde=False, dy0=0.0):
    """Pose dentro de un círculo de radio tol_pos_m alrededor de (0, dy0).
    borde=True: cerca del límite, el caso más exigente para la IK."""
    radio = tol_pos_m * (0.85 + 0.15 * R.random()) if borde else tol_pos_m * R.random() ** 0.5
    ang = R.uniform(-math.pi, math.pi)
    dth = R.uniform(-1, 1) * tol_ang_deg * (0.85 + 0.15 * R.random() if borde else 1.0)
    return PoseDock(radio * math.cos(ang), dy0 + radio * math.sin(ang), dth)


def pose_carrito(R, borde=False):
    dy0, tol, tang = ventana_carrito()
    return pose_aleatoria(R, tol, tang, borde=borde, dy0=dy0)


def tasa_fallo(R, rol, cfg_comun, cfg_est, muestras, ventana, dy0=None):
    """Fallos de cambio con poses de la ventana 'carrito' o 'estacion'."""
    d0, tol_c, tang_c = ventana_carrito()
    if dy0 is not None:
        d0 = dy0
    estr = EstrategiaDeCambio(rol, BrazoInstantaneo(), cfg_comun, cfg_est)
    fallos, ejemplos = 0, []
    for i in range(muestras):
        borde = i % 3 == 0
        if ventana == 'carrito':
            pose = pose_aleatoria(R, tol_c, tang_c, borde=borde, dy0=d0)
        else:
            pose = pose_aleatoria(R, float(cfg_comun['tol_pos_m']), float(cfg_comun['tol_ang_deg']), borde=borde)
        estr.reiniciar()   # si no, el almacén/recepción (4 ranuras) se agota a la 5ª
        r = estr.cambiar(pose, PIEZA_RECIBE[rol])
        if not r.ok:
            fallos += 1
            if len(ejemplos) < 3:
                ejemplos.append((pose, r.error))
    return fallos, ejemplos


def nueva_estrategia(rol, instantaneo=False, ruido_deg=0.3):
    cfg_comun, cfg_est = cargar(rol)
    if instantaneo:
        brazo = BrazoInstantaneo()
    else:
        brazo = BrazoSimulado(velocidad=cfg_comun.get('velocidad', 40), ruido_deg=ruido_deg)
    return EstrategiaDeCambio(rol, brazo, cfg_comun, cfg_est), cfg_comun, cfg_est


# ============================================================== fase A: IK/alcance
def fase_a_alcance(R, muestras_por_estacion=300):
    """¿La IK llega a la cuna? Primero con las poses que de verdad deja el carrito (su ventana
    de acople), después con el peor caso que la estación todavía acepta."""
    d0, tol, tang = ventana_carrito()
    print('\n== Fase A: alcance de la IK ==')
    print(f'  ventana del carrito: dy = {d0 * 100:+.1f} ± {tol * 100:.1f} cm, ± {tang:.0f}° (carrito.yaml)')
    problemas = []
    for rol in (1, 2, 3, 4):
        cfg_comun, cfg_est = cargar(rol)
        fc, ej_c = tasa_fallo(R, rol, cfg_comun, cfg_est, muestras_por_estacion, 'carrito')
        fe, ej_e = tasa_fallo(R, rol, cfg_comun, cfg_est, muestras_por_estacion, 'estacion')
        tag = '  [SIN MEDIR: plantilla, no dice nada de su mesa]' if rol in SIN_MEDIR else ''
        print(f'  E{rol}: ventana carrito {fc:>3}/{muestras_por_estacion} fallos · '
              f'peor caso estación (±{float(cfg_comun["tol_pos_m"]) * 100:.0f} cm) '
              f'{fe:>3}/{muestras_por_estacion}{tag}')
        problemas += [(rol, 'carrito', p, m) for p, m in ej_c] + [(rol, 'estación', p, m) for p, m in ej_e[:1]]
    if problemas:
        print('\n  Ejemplos de fallo (estación, ventana, pose dock [m,m,deg], motivo):')
        for rol, v, pose, motivo in problemas[:10]:
            print(f'    E{rol} {v:<8} dx={pose.dx:+.3f} dy={pose.dy:+.3f} dth={pose.dth:+.1f}°  -> {motivo}')
    return [p for p in problemas if p[1] == 'carrito']


# ============================================================== fase D: mitigaciones del PENDIENTES.md
def fase_d_mitigaciones(R, muestras=600):
    """Mitigaciones de alcance que se pueden decidir sin tocar el hardware, medidas en la
    ventana del carrito y en el peor caso de la estación. (Bajar z_cuna_mm en el yaml NO es
    una mitigación: z_cuna_mm es la altura medida de la cuna; cambiarla sin bajar la cuna
    física hace que la pinza choque con el carrito.)"""
    print('\n== Fase D: mitigaciones de alcance (fallos ventana carrito / peor caso estación) ==')
    d0, _, _ = ventana_carrito()
    variantes = [
        ('actual', {}, None),
        ('dy_objetivo 1 cm más al brazo', {}, d0 - 0.01),
        ('tol_pos_m estación 4 -> 2 cm', {'tol_pos_m': 0.02}, None),
        ('cuna 11 -> 9 cm (ménsula)', {'cuna_en_carrito': [0.0, -0.09]}, None),
    ]
    for rol in (1, 2, 3, 4):
        if rol in SIN_MEDIR:
            print(f'\n  E{rol}: sin medir, se omite')
            continue
        print(f'\n  E{rol}:')
        for nombre, cambios, dy0 in variantes:
            cfg_comun, cfg_est = cargar(rol)
            cfg_comun = dict(cfg_comun, **cambios)
            fc, _ = tasa_fallo(R, rol, cfg_comun, cfg_est, muestras, 'carrito', dy0=dy0)
            fe, _ = tasa_fallo(R, rol, cfg_comun, cfg_est, muestras, 'estacion')
            print(f'    {nombre:<32} -> {fc:>3}/{muestras} · {fe:>3}/{muestras}')


# ============================================================== fase B: sensibilidad de calibración
def fase_b_sensibilidad(R, rol, offsets_mm=(5, 10, 15, 20), muestras=150):
    """Cuánto puede equivocarse la medición de correccion_cuna_mm antes de que la IK empiece
    a fallar con las poses del carrito. Da el presupuesto de error al medir la cuna (E3/E4 se
    miden con calibrar_cuna.py y deberían quedar en un rango parecido)."""
    cfg_comun, cfg_est = cargar(rol)
    base = [float(v) for v in cfg_est.get('correccion_cuna_mm', (0.0, 0.0))]
    print(f'\n  E{rol}: sensibilidad de correccion_cuna_mm (base {base} mm, '
          f'z_cuna_mm={cfg_comun.get("z_cuna_mm")})')
    for off in offsets_mm:
        fallos = 0
        for _ in range(muestras):
            cfg_est2 = dict(cfg_est)
            ang = R.uniform(-math.pi, math.pi)
            cfg_est2['correccion_cuna_mm'] = [base[0] + off * math.cos(ang), base[1] + off * math.sin(ang)]
            estr = EstrategiaDeCambio(rol, BrazoInstantaneo(), cfg_comun, cfg_est2)
            pose = pose_carrito(R)
            r = estr.cambiar(pose, PIEZA_RECIBE[rol])
            if not r.ok:
                fallos += 1
        print(f'    error de medición ±{off:>2} mm -> {fallos:>3}/{muestras} fallos de acople')


# ============================================================== fase C: tanda completa con servicio real
def fase_c_tanda(R, vueltas=4, tandas=3):
    """Tanda completa E1->E2->E3->E4 por `vueltas`, pasando por la capa de servicio real
    (estados LIBRE/ESPERANDO/CAMBIANDO/LISTA, validación de turno y tolerancia, hilos)."""
    print(f'\n== Fase C: {tandas} tanda(s) de {vueltas} vuelta(s), las 4 estaciones por el servicio real ==')
    estaciones = {}
    for rol in (1, 2, 3, 4):
        estr, cfg_comun, cfg_est = nueva_estrategia(rol, instantaneo=False)
        publicados = []
        est = Estacion(rol, estr, lambda t, d, retain=False, _l=publicados: _l.append((t, d)),
                       cfg_comun, modo_turno='abierto')
        estaciones[rol] = (est, publicados, cfg_comun)

    errores, tiempos_pit, excedidos_10s = [], [], 0
    for tanda in range(1, tandas + 1):
        for rol in (1, 2, 3, 4):
            est, pub, _ = estaciones[rol]
            est.al_mensaje('granprix/carrera/estado', {'tanda': tanda, 'fase': 'carrera', 'equipos': [2]})
        for vuelta in range(vueltas):
            for rol in (1, 2, 3, 4):
                est, pub, cfg_comun = estaciones[rol]
                pose = pose_carrito(R, borde=(vuelta == 0))
                pub.clear()
                t0 = _real_time()
                est.al_mensaje(f'granprix/estacion/{rol}/solicitud', {
                    'equipo': 2, 'id': f't{tanda}-v{vuelta}', 'vuelta': vuelta,
                    'pose': {'dx': pose.dx, 'dy': pose.dy, 'dth': pose.dth},
                    'pieza_trae': PIEZA_RECIBE[rol],
                })
                limite = _real_time() + 5.0   # reloj REAL: si no llega en 5 s de CPU, es un bloqueo de verdad
                while _real_time() < limite:
                    resultados = [p for t, p in pub if t == est.t('resultado')]
                    if resultados:
                        break
                    _real_sleep(0.001)
                else:
                    errores.append((tanda, vuelta, rol, 'sin resultado publicado (hilo colgado: posible deadlock)'))
                    continue
                r = resultados[-1]
                tiempos_pit.append((rol, r.get('t_cambio')))
                if (r.get('t_cambio') or 0.0) > 10.0:
                    excedidos_10s += 1
                if not r.get('ok'):
                    errores.append((tanda, vuelta, rol, r.get('motivo')))
                limite2 = _real_time() + 2.0
                while est.estado == 'CAMBIANDO' and _real_time() < limite2:
                    _real_sleep(0.001)

    print(f'  cambios totales: {len(tiempos_pit)}  errores: {len(errores)}  '
          f'pits que pasaron de 10 s (fin a fin, incluye espera de hilo): {excedidos_10s}')
    if errores:
        print('  errores encontrados (tanda, vuelta, estación, motivo):')
        for e in errores[:20]:
            print(f'    {e}')
    por_rol = {}
    for rol, t in tiempos_pit:
        por_rol.setdefault(rol, []).append(t or 0.0)
    for rol, ts in sorted(por_rol.items()):
        print(f'    E{rol}: t_cambio medio {sum(ts) / len(ts):.2f} s, máximo {max(ts):.2f} s')
    return errores


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tandas', type=int, default=2)
    ap.add_argument('--vueltas', type=int, default=2)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--muestras-alcance', type=int, default=40)
    ap.add_argument('--muestras-sensibilidad', type=int, default=10)
    a = ap.parse_args(argv)
    R = random.Random(a.semilla)
    print(f'(Fase A y D: {a.muestras_alcance} poses por caso · Fase B: {a.muestras_sensibilidad}/offset · '
          f'Fase C: {a.tandas}x{a.vueltas} vueltas)')

    problemas = fase_a_alcance(R, a.muestras_alcance)

    fase_d_mitigaciones(R, muestras=a.muestras_alcance)

    print('\n== Fase B: cuánto error en correccion_cuna_mm aguanta cada estación medida ==')
    for rol in sorted({1, 2, 3, 4} - SIN_MEDIR):
        fase_b_sensibilidad(R, rol, muestras=a.muestras_sensibilidad)

    errores = fase_c_tanda(R, a.vueltas, a.tandas)

    print('\n== Resumen ==')
    print(f'  Fase A (alcance): {len(problemas)} ejemplos de fallo dentro de la ventana del carrito')
    if SIN_MEDIR:
        print(f'  Sin medir (resultados de plantilla): {sorted(SIN_MEDIR)}')
    print(f'  Fase C (tanda real): {len(errores)} cambios fallidos de '
          f'{a.tandas * a.vueltas * 4} intentados')
    return 1 if errores else 0


if __name__ == '__main__':
    raise SystemExit(main())
