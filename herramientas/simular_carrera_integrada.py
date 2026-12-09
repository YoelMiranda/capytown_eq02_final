#!/usr/bin/env python3
"""Simulación integrada de una tanda completa (E1->E2->E3->E4, varias vueltas) SIN hardware
ni ROS: usa el brazo simulado (brazo.py) y la lógica real de cada estación (estrategia.py,
ik.py, servicio.py). No reemplaza la prueba con el carrito real: busca errores de LÓGICA
(excepciones, bloqueos, cuna que se llena, IK que no llega en el borde de la tolerancia) que
no dependen de medir la mesa, para no perder el jueves depurando código en vez de calibrando.

Fases: A) alcance de la IK dentro de la tolerancia de acople, en las 4 estaciones.
       D) compara las mitigaciones de PENDIENTES.md #3 (tol_pos, mover la cuna, bajar z_cuna).
       B) cuánto error de medición tolera E3/E4 antes de que la IK empiece a fallar.
       C) tanda completa por la capa de servicio real (MQTT simulado, hilos, tiempos de pit).

Uso:
    python herramientas/simular_carrera_integrada.py
    python herramientas/simular_carrera_integrada.py --tandas 20 --muestras-alcance 300 --semilla 2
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


ARCHIVO_POR_ROL = {
    1: RAIZ / 'estacion/config/estaciones_E1.yaml',
    2: RAIZ / 'estacion/config/estaciones_E2.yaml',
    3: RAIZ / 'estacion/config/estaciones_E3.yaml',
    4: RAIZ / 'estacion/config/estaciones_E4.yaml',
}
SIN_MEDIR = {3, 4}   # estaciones_E3/E4.yaml son el template genérico copiado, no la mesa real


def cargar(rol):
    doc = yaml.safe_load(ARCHIVO_POR_ROL[rol].read_text(encoding='utf-8'))
    return doc['comun'], doc['estaciones'][rol]


def pose_aleatoria(R, tol_pos_m, tol_ang_deg, borde=False):
    """Pose dentro de la tolerancia que acepta la estación (lo que el piloto SIEMPRE cumple
    antes de pedir el cambio). borde=True: cerca del límite, el caso más exigente para la IK."""
    radio = tol_pos_m * (0.85 + 0.15 * R.random()) if borde else tol_pos_m * R.random() ** 0.5
    ang = R.uniform(-math.pi, math.pi)
    dth = R.uniform(-1, 1) * tol_ang_deg * (0.85 + 0.15 * R.random() if borde else 1.0)
    return PoseDock(radio * math.cos(ang), radio * math.sin(ang), dth)


def nueva_estrategia(rol, instantaneo=False, ruido_deg=0.3):
    cfg_comun, cfg_est = cargar(rol)
    if instantaneo:
        brazo = BrazoInstantaneo()
    else:
        brazo = BrazoSimulado(velocidad=cfg_comun.get('velocidad', 40), ruido_deg=ruido_deg)
    return EstrategiaDeCambio(rol, brazo, cfg_comun, cfg_est), cfg_comun, cfg_est


# ============================================================== fase A: IK/alcance
def fase_a_alcance(R, muestras_por_estacion=300):
    """Para cada estación, con el carrito en cualquier pose DENTRO de la tolerancia (lo único
    que el piloto garantiza), ¿la IK siempre encuentra una solución para la cuna?"""
    print('\n== Fase A: alcance de la IK dentro de la tolerancia de acople ==')
    problemas = []
    for rol in (1, 2, 3, 4):
        estr, cfg_comun, cfg_est = nueva_estrategia(rol, instantaneo=True)
        tol_pos, tol_ang = float(cfg_comun['tol_pos_m']), float(cfg_comun['tol_ang_deg'])
        fallos_cuna, fallos_borde = 0, 0
        pieza_trae = PIEZA_RECIBE[rol]
        for i in range(muestras_por_estacion):
            borde = i % 3 == 0
            pose = pose_aleatoria(R, tol_pos, tol_ang, borde=borde)
            estr.reiniciar()   # no nos interesa agotar almacén/recepción en esta fase
            if rol == 1:
                estr.precargada = False
            r = estr.cambiar(pose, pieza_trae)
            if not r.ok:
                fallos_cuna += 1
                if borde:
                    fallos_borde += 1
                if len(problemas) < 8:
                    problemas.append((rol, pose, r.error))
        tag = ' (SIN MEDIR)' if rol in SIN_MEDIR else ''
        print(f'  E{rol}{tag}: {fallos_cuna}/{muestras_por_estacion} fallos '
              f'({fallos_borde} de ellos cerca del borde de tolerancia)')
    if problemas:
        print('\n  Ejemplos de fallo (estación, pose dock [m,m,deg], motivo):')
        for rol, pose, motivo in problemas:
            print(f'    E{rol}  dx={pose.dx:+.3f} dy={pose.dy:+.3f} dth={pose.dth:+.1f}°  -> {motivo}')
    return problemas


# ============================================================== fase D: mitigaciones del PENDIENTES.md
def fase_d_mitigaciones(R, muestras=600):
    """PENDIENTES.md #3 ya propone 3 arreglos para el alcance en los extremos: bajar z_cuna_mm,
    mover la cuna de 11 a 9 cm, o achicar tol_pos del carrito a 3 cm. ¿Cuál (o cuál combinación)
    de verdad baja la tasa de fallo de la Fase A, con los mismos puntos medidos?"""
    print('\n== Fase D: ¿cuál mitigación del PENDIENTES.md arregla el alcance? ==')
    variantes = [
        ('actual', {}),
        ('tol_pos 4cm -> 3cm', {'tol_pos_m': 0.03}),
        ('cuna 11cm -> 9cm', {'cuna_en_carrito': [0.0, -0.09]}),
        ('z_cuna -20 mm', {'z_cuna_delta': -20.0}),
        ('tol_pos 3cm + cuna 9cm', {'tol_pos_m': 0.03, 'cuna_en_carrito': [0.0, -0.09]}),
        ('las 3 juntas', {'tol_pos_m': 0.03, 'cuna_en_carrito': [0.0, -0.09], 'z_cuna_delta': -20.0}),
    ]
    for rol in (1, 2, 3, 4):
        print(f'\n  E{rol}:')
        for nombre, cambios in variantes:
            cfg_comun, cfg_est = cargar(rol)
            cfg_comun = dict(cfg_comun)
            if 'tol_pos_m' in cambios:
                cfg_comun['tol_pos_m'] = cambios['tol_pos_m']
            if 'cuna_en_carrito' in cambios:
                cfg_comun['cuna_en_carrito'] = cambios['cuna_en_carrito']
            if 'z_cuna_delta' in cambios:
                cfg_comun['z_cuna_mm'] = float(cfg_comun['z_cuna_mm']) + cambios['z_cuna_delta']
            tol_pos, tol_ang = float(cfg_comun['tol_pos_m']), float(cfg_comun['tol_ang_deg'])
            fallos = 0
            estr = EstrategiaDeCambio(rol, BrazoInstantaneo(), cfg_comun, cfg_est)
            for i in range(muestras):
                pose = pose_aleatoria(R, tol_pos, tol_ang, borde=(i % 3 == 0))
                estr.reiniciar()   # si no, el almacén/recepción (4 ranuras) se agota a la 5ª
                estr.precargada = False
                r = estr.cambiar(pose, PIEZA_RECIBE[rol])
                if not r.ok:
                    fallos += 1
            print(f'    {nombre:<24} -> {fallos:>4}/{muestras} fallos ({100 * fallos / muestras:4.1f}%)')


# ============================================================== fase B: sensibilidad de calibración
def fase_b_sensibilidad(R, rol, offsets_mm=(5, 10, 15, 20), muestras=150):
    """Cuánto puede equivocarse la medición de correccion_cuna_mm antes de que la IK empiece
    a fallar en el acople. Pensado para E3/E4: todavía no se midió, así que da un presupuesto
    de error aceptable para cuando se mida el jueves."""
    cfg_comun, cfg_est = cargar(rol)
    tol_pos, tol_ang = float(cfg_comun['tol_pos_m']), float(cfg_comun['tol_ang_deg'])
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
            pose = pose_aleatoria(R, tol_pos, tol_ang, borde=False)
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
                tol_pos, tol_ang = float(cfg_comun['tol_pos_m']), float(cfg_comun['tol_ang_deg'])
                pose = pose_aleatoria(R, tol_pos, tol_ang, borde=(vuelta == 0))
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
    ap.add_argument('--tandas', type=int, default=6)
    ap.add_argument('--vueltas', type=int, default=4)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--muestras-alcance', type=int, default=80)
    ap.add_argument('--muestras-sensibilidad', type=int, default=30)
    a = ap.parse_args(argv)
    R = random.Random(a.semilla)
    print(f'(cada IK real tarda ~0.3-0.6 s de CPU: N se recortó a propósito para que esto '
          f'termine en minutos, no en horas. Fase A: {a.muestras_alcance}/estación · '
          f'Fase D: {min(a.muestras_alcance, 20)}/variante · Fase B: {a.muestras_sensibilidad}/offset · '
          f'Fase C: {a.tandas}x{a.vueltas} vueltas)')

    problemas = fase_a_alcance(R, a.muestras_alcance)

    fase_d_mitigaciones(R, muestras=min(a.muestras_alcance, 20))

    print('\n== Fase B: presupuesto de error de medición para E3/E4 ==')
    for rol in sorted(SIN_MEDIR):
        fase_b_sensibilidad(R, rol, muestras=a.muestras_sensibilidad)

    errores = fase_c_tanda(R, a.vueltas, a.tandas)

    print('\n== Resumen ==')
    print(f'  Fase A (alcance): {len(problemas)}+ casos de fallo de IK dentro de tolerancia (ver arriba)')
    print(f'  Fase C (tanda real): {len(errores)} cambios fallidos de '
          f'{a.tandas * a.vueltas * 4} intentados')
    return 1 if errores else 0


if __name__ == '__main__':
    raise SystemExit(main())
