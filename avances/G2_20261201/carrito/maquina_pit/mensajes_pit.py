"""Adaptación del contrato real pc-race/contrato/modelos.py, versión 1."""
import math

PIEZAS = {1: (None, "A"), 2: ("A", "B"), 3: ("B", "C"), 4: ("C", None)}


def solicitud_pit(equipo, estacion, pose, pieza, ts):
    dx, dy, dth = pose
    return (f"granprix/estacion/{estacion}/solicitud", {
        "v": 1, "ts": ts, "equipo": equipo, "dock": estacion,
        "pose": {"dx": dx, "dy": dy, "dth": math.degrees(dth)},
        "pieza_trae": pieza,
    })


def evento_pit(equipo, estacion, tipo, ts):
    return (f"granprix/eq{equipo:02d}/evento", {
        "v": 1, "ts": ts, "equipo": equipo, "tipo": tipo,
        "estacion": estacion, "declarada": True,
    })
