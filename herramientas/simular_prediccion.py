#!/usr/bin/env python3
"""Versión en Python del simulador del reto (pestaña «Simulador») para la predicción firmada.

    python herramientas/simular_prediccion.py --sd 1.0 --sa -1.2 --vueltas 4

Compara las tres estrategias (sin pit, reset, reset + recalibración) con 40 corridas y da los
reintentos totales esperados y el tiempo por vuelta. Los parámetros son los mismos sliders.
"""

import argparse
import math
import random

DOCKS = [(.40, .40), (2.40, .40), (2.40, 2.40), (.40, 2.40)]
NOMH = [-math.pi / 2, 0, math.pi / 2, math.pi]
SIDE, V, W, HTOL, RETRY_T = 2.0, 0.10, 0.5, 6, 4


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def simular(p, modo, vueltas, semilla):
    R = random.Random(semilla)
    n = R.gauss
    sd, sa = 1 + p['sd'] / 100, 1 + p['sa'] / 100
    tag, tag_a = p['tag'] / 100, math.radians(0.4)
    meas = lambda T: (T[0] + n(0, 1) * tag, T[1] + n(0, 1) * tag, T[2] + n(0, 1) * tag_a)
    T = (DOCKS[0][0], DOCKS[0][1], NOMH[0])
    cd = ca = 1.0
    t = 0.0
    B = T if modo == 'open' else meas(T)
    retry = False
    regs = []
    for k in range(4 * vueltas):
        s, s2 = k % 4, (k + 1) % 4
        t += p['tswap'] + (RETRY_T if retry else 0)
        if modo == 'open':
            B = (DOCKS[s][0], DOCKS[s][1], NOMH[s])
            phi, L = math.pi / 2, SIDE
        else:
            dx, dy = DOCKS[s2][0] - B[0], DOCKS[s2][1] - B[1]
            phi, L = wrap(math.atan2(dy, dx) - B[2]), math.hypot(dx, dy)
        phiW, LW = phi / ca, L / cd
        phi_act = phiW * sa + n(0, 1) * math.radians(p['sth'])
        L_act = LW * sd * (1 + n(0, 1) * p['sdd'] / 100)
        th = T[2] + phi_act + n(0, 1) * math.radians(0.3)
        end = (T[0] + L_act * math.cos(th), T[1] + L_act * math.sin(th), th)
        t += abs(phiW) / W + LW / V
        err = math.hypot(end[0] - DOCKS[s2][0], end[1] - DOCKS[s2][1]) * 100
        herr = abs(math.degrees(wrap(end[2] - NOMH[s2])))
        ok = err <= p['tol'] and herr <= HTOL
        T, retry = end, False
        if modo != 'open':
            Ma = meas(end)
            if modo == 'recal':
                d_meas = math.hypot(Ma[0] - B[0], Ma[1] - B[1])
                cd += p['alpha'] * (d_meas / LW - cd)
                ca += p['alpha'] * (wrap(Ma[2] - B[2]) / phiW - ca)
            if ok:
                B = Ma
            else:
                retry = True
                T = (DOCKS[s2][0] + n(0, 1) * .006, DOCKS[s2][1] + n(0, 1) * .006, NOMH[s2] + n(0, 1) * math.radians(.5))
                B = meas(T)
        regs.append({'vuelta': k // 4, 'err': err, 'ok': ok, 't': t, 'cd': cd, 'ca': ca})
    return regs


def resumen(p, modo, vueltas, semilla, corridas=40):
    errs, fallos, tiempos, ultimos = [], 0, [], []
    for r in range(corridas):
        regs = simular(p, modo, vueltas, semilla * 1000 + r + 1)
        errs += [x['err'] for x in regs]
        fallos += sum(not x['ok'] for x in regs)
        tiempos.append(regs[-1]['t'] / vueltas)
        ultimos += [x['err'] for x in regs if x['vuelta'] == vueltas - 1]
    errs.sort()
    return {'error_medio_cm': sum(errs) / len(errs), 'p90_cm': errs[int(.9 * (len(errs) - 1))],
            'ultima_vuelta_cm': sum(ultimos) / len(ultimos), 'reintentos_por_tanda': fallos / corridas,
            'fuera_tol_pct': 100 * fallos / len(errs), 't_vuelta_s': sum(tiempos) / len(tiempos)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    for k, v in dict(sd=1.0, sa=-1.2, sdd=0.5, sth=0.4, tag=0.5, alpha=0.35, tol=4.0, tswap=6.0).items():
        ap.add_argument('--' + k, type=float, default=v)
    ap.add_argument('--vueltas', type=int, default=4)
    ap.add_argument('--semilla', type=int, default=7)
    a = ap.parse_args(argv)
    p = {k: getattr(a, k) for k in ('sd', 'sa', 'sdd', 'sth', 'tag', 'alpha', 'tol', 'tswap')}
    print(f'{"estrategia":<30}{"err medio":>10}{"P90":>8}{"últ. vuelta":>12}{"reintentos":>12}{"t/vuelta":>10}')
    for modo, nombre in (('open', 'Sin pit'), ('reset', 'Pit con reset'), ('recal', 'Pit con reset y recalibración')):
        r = resumen(p, modo, a.vueltas, a.semilla)
        print(f'{nombre:<30}{r["error_medio_cm"]:>9.1f} {r["p90_cm"]:>7.1f} {r["ultima_vuelta_cm"]:>11.1f} '
              f'{r["reintentos_por_tanda"]:>11.1f} {r["t_vuelta_s"]:>9.0f}')
    print('\nPredicción firmada (nuestra estrategia = reset + recalibración): copien «reintentos» y «t/vuelta».')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
