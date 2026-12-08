"""Estrategia de cambio de pieza. Un solo programa con el rol por parámetro:

  E1 carga A · E2 cambia A por B · E3 cambia B por C · E4 descarga C

La interfaz es la de `docs/arquitectura/02-jetcobot-estacion.md` del curso:
    cambiar(pose: PoseDock, pieza_trae) -> ResultadoCambio
así que si el curso publica su `supervisor_estacion`, esta clase se enchufa sin cambios.
"""

import math
import threading
import time
from dataclasses import dataclass

from . import ik
from .geometria import cuna_en_brazo

PIEZA_RECIBE = {1: None, 2: 'A', 3: 'B', 4: 'C'}   # lo que el carrito trae
PIEZA_ENTREGA = {1: 'A', 2: 'B', 3: 'C', 4: None}  # lo que la estación le deja


@dataclass(frozen=True)
class PoseDock:
    dx: float    # m
    dy: float    # m
    dth: float   # grados


@dataclass
class ResultadoCambio:
    ok: bool
    pieza_dejo: str | None
    t_cambio: float
    error: str | None = None
    pieza_recibio: str | None = None


class ErrorBrazo(Exception):
    pass


class EstrategiaDeCambio:
    def __init__(self, rol: int, brazo, cfg_comun: dict, cfg_est: dict, parada: threading.Event | None = None):
        if rol not in (1, 2, 3, 4):
            raise ValueError('el rol debe ser 1, 2, 3 o 4')
        self.rol, self.brazo = rol, brazo
        self.c, self.e = cfg_comun, cfg_est
        self.parada = parada or threading.Event()
        self.i_almacen = 0
        self.i_recepcion = 0
        self.vel = int(self.c.get('velocidad', 40))

    # ------------------------------------------------------------ primitivas
    def _ir(self, x, y, z, yaw):
        q_act = self.brazo.leer_angulos()
        if q_act is None:
            raise ErrorBrazo('el brazo no responde')
        sol = ik.resolver((x, y, z), yaw, [q_act])
        if not sol['ok']:
            raise ErrorBrazo(sol['motivo'])
        self.brazo.enviar_angulos(sol['q'], self.vel)
        ok, q_fin = self.brazo.esperar_llegada(sol['q'], tol_deg=float(self.c.get('tol_llegada_deg', 2.5)),
                                               timeout=float(self.c.get('t_max_movimiento', 6.0)), parada=self.parada)
        if not ok and q_fin is not None and not self.parada.is_set():
            # J6 (giro de la muñeca) a veces se queda unos grados corto y no afecta la posición:
            # se acepta si J1..J5 llegaron y J6 está dentro de tol_j6_deg (la cuna cónica centra el cubo)
            tol = math.radians(float(self.c.get('tol_llegada_deg', 2.5)))
            tol6 = math.radians(float(self.c.get('tol_j6_deg', 12.0)))
            err = [abs(a - b) for a, b in zip(q_fin, sol['q'])]
            if max(err[:5]) <= tol and err[5] <= tol6:
                import logging
                logging.getLogger('estrategia').info('J6 a %.1f° del objetivo: se acepta', math.degrees(err[5]))
                ok = True
        if not ok:
            obj = [round(math.degrees(v), 1) for v in sol['q']]
            act = [round(math.degrees(v), 1) for v in q_fin] if q_fin is not None else None
            import logging
            logging.getLogger('estrategia').warning('no llegó: objetivo %s real %s', obj, act)
            raise ErrorBrazo(f'no llegó a ({x:.0f}, {y:.0f}, {z:.0f}) mm · obj {obj} real {act}')

    def _pinza(self, valor):
        self.brazo.pinza(int(valor), self.vel)
        time.sleep(float(self.c.get('t_pinza_s', 0.8)))

    def _za_cuna(self):
        return float(self.c.get('z_aproximacion_cuna_mm', self.c.get('z_aproximacion_mm', 60)))

    def tomar(self, x, y, z, yaw, za_mm=None):
        za = z + float(self.c.get('z_aproximacion_mm', 60) if za_mm is None else za_mm)
        self._pinza(self.c.get('pinza_abierta', 100))
        self._ir(x, y, za, yaw)
        self._ir(x, y, z, yaw)
        self._pinza(self.c.get('pinza_cerrada', 25))
        self._ir(x, y, za, yaw)

    def dejar(self, x, y, z, yaw, za_mm=None):
        za = z + float(self.c.get('z_aproximacion_mm', 60) if za_mm is None else za_mm)
        self._ir(x, y, za, yaw)
        self._ir(x, y, z + float(self.c.get('holgura_soltar_mm', 5)), yaw)
        self._pinza(self.c.get('pinza_abierta', 100))
        self._ir(x, y, za, yaw)

    def reposo(self):
        x, y, z = self.e.get('reposo_mm', self.c.get('reposo_mm', (120.0, 120.0, 200.0)))
        self._ir(float(x), float(y), float(z), math.radians(float(self.c.get('yaw_pinza_deg', 0.0))))

    def preparar(self):
        """Mientras espera: queda a un lado, en el paso alto, fuera del camino del carrito."""
        if self.rol == 1 and bool(self.c.get('precargar_e1', True)):
            self._tomar_almacen()
            self.precargada = True
        self.reposo()

    precargada = False

    def _tomar_almacen(self):
        slots = self.e.get('almacen_mm', [])
        if self.i_almacen >= len(slots):
            raise ErrorBrazo('almacén vacío')
        x, y, z = slots[self.i_almacen]
        self.tomar(float(x), float(y), float(z), math.radians(float(self.c.get('yaw_almacen_deg', 0.0))))
        self.i_almacen += 1

    def _dejar_recepcion(self):
        slots = self.e.get('recepcion_mm', [])
        if self.i_recepcion >= len(slots):
            raise ErrorBrazo('bandeja de recepción llena')
        x, y, z = slots[self.i_recepcion]
        self.dejar(float(x), float(y), float(z), math.radians(float(self.c.get('yaw_almacen_deg', 0.0))))
        self.i_recepcion += 1

    def reiniciar(self, i_almacen=0, i_recepcion=0):
        self.i_almacen, self.i_recepcion = i_almacen, i_recepcion
        self.precargada = False

    # ------------------------------------------------------------ cambio
    def cambiar(self, pose: PoseDock, pieza_trae: str | None) -> ResultadoCambio:
        t0 = time.time()
        recibida = None
        try:
            x, y, yaw_cubo = cuna_en_brazo(pose.dx, pose.dy, pose.dth, self.e, self.c)
            yaw = yaw_cubo + math.radians(float(self.c.get('yaw_pinza_deg', 0.0)))
            z = float(self.c.get('z_cuna_mm', 60))
            trae = pieza_trae if pieza_trae is not None else PIEZA_RECIBE[self.rol]
            if self.rol in (2, 3, 4) and trae is not None:
                self.reposo()                 # paso alto
                self.tomar(x, y, z, yaw, self._za_cuna())
                self.reposo()
                self._dejar_recepcion()
                recibida = trae
            if self.rol in (1, 2, 3):
                if not self.precargada:
                    self._tomar_almacen()
                    self.reposo()             # paso alto (si ya venía cargado, está ahí)
                self.precargada = False
                self.dejar(x, y, z, yaw, self._za_cuna())
            self.reposo()
            return ResultadoCambio(True, PIEZA_ENTREGA[self.rol], round(time.time() - t0, 2), None, recibida)
        except Exception as e:   # el servicio publica el error; nunca se cae
            self.precargada = False
            return ResultadoCambio(False, None, round(time.time() - t0, 2), str(e), recibida)
