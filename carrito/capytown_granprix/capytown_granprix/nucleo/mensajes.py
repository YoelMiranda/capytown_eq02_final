"""Mensajes MQTT del carrito, según `vendor/granprix/pc-race/contrato/modelos.py`.

El contrato acepta campos extra (`extra="ignore"`), así que se mandan los campos obligatorios
del curso más los que pide el reto (vuelta, estado, pieza, escalas...). Los tests validan
cada mensaje contra los modelos pydantic del curso.
"""

import math
import time

RAIZ = "granprix"


def topico_carrito(equipo: int, canal: str) -> str:
    return f"{RAIZ}/eq{equipo:02d}/{canal}"


def topico_estacion(estacion: int, canal: str) -> str:
    return f"{RAIZ}/estacion/{estacion}/{canal}"


def _base(**campos) -> dict:
    return {"v": 1, "ts": time.time(), **campos}


def telemetria(equipo, x, y, th, v, w, bateria, vuelta, estado, pieza, cd, ca) -> dict:
    return _base(equipo=equipo, pose={"x": round(x, 4), "y": round(y, 4), "th": round(th, 4)},
                 bateria=bateria, velocidad=round(v, 3), w=round(w, 3), vuelta=vuelta,
                 estado=estado, pieza=pieza, escalas={"cd": round(cd, 4), "ca": round(ca, 4)})


def evento(equipo, tipo, subtipo=None, declarada=True, estacion=None, origen=None, detalle=None) -> dict:
    return _base(equipo=equipo, tipo=tipo, subtipo=subtipo, declarada=declarada,
                 estacion=estacion, origen=origen, detalle=detalle)


def vuelta(equipo, numero, t_inicio, t_fin, sectores, valida, intervenciones) -> dict:
    return _base(equipo=equipo, numero=numero, t_inicio=t_inicio, t_fin=t_fin,
                 estaciones=[1, 2, 3, 4], sectores=[round(s, 2) for s in sectores],
                 valida=valida, intervenciones=intervenciones)


def solicitud(equipo, dock, dx, dy, dth_rad, pieza_trae, numero_vuelta, ident) -> dict:
    return _base(equipo=equipo, dock=dock,
                 pose={"dx": round(dx, 4), "dy": round(dy, 4), "dth": round(math.degrees(dth_rad), 2)},
                 pieza_trae=pieza_trae, vuelta=numero_vuelta, id=ident)
