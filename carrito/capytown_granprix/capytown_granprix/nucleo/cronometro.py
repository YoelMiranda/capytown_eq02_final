"""Cronometraje de la tanda: vueltas, sectores y colores de la F1.

Sector k = desde que el carrito llega a Ek hasta que llega a E(k+1) (incluye el pit en Ek).
La vuelta se cierra al llegar otra vez a E1.
Colores por sector: morado = mejor de la tanda, verde = fue mejor personal cuando se hizo,
amarillo = más lento que el mejor personal de ese momento.
"""

from dataclasses import dataclass, field


@dataclass
class Vuelta:
    numero: int
    inicio: float
    sectores: list[float] = field(default_factory=list)
    fin: float | None = None
    pits_ok: int = 0
    intervenciones: int = 0

    @property
    def tiempo(self) -> float | None:
        return None if self.fin is None else self.fin - self.inicio

    @property
    def valida(self) -> bool:
        return self.fin is not None and self.pits_ok >= 4


@dataclass
class Cronometro:
    vueltas: list[Vuelta] = field(default_factory=list)
    t0: float | None = None
    _ultima_llegada: float | None = None

    def iniciar(self, t: float) -> None:
        self.t0 = t
        self._ultima_llegada = t
        self.vueltas = [Vuelta(1, t)]

    @property
    def actual(self) -> Vuelta:
        return self.vueltas[-1]

    def llegada(self, estacion: int, t: float) -> Vuelta | None:
        """Registra la llegada a una estación. Devuelve la vuelta cerrada si se cerró una."""
        self.actual.sectores.append(t - self._ultima_llegada)
        self._ultima_llegada = t
        if estacion == 1:
            cerrada = self.actual
            cerrada.fin = t
            self.vueltas.append(Vuelta(cerrada.numero + 1, t))
            return cerrada
        return None

    def reiniciar_vuelta(self, t: float) -> None:
        n = self.actual.numero
        interv = self.actual.intervenciones
        self.vueltas[-1] = Vuelta(n, t, intervenciones=interv)
        self._ultima_llegada = t

    def pit_ok(self) -> None:
        self.actual.pits_ok += 1

    def intervencion(self) -> None:
        self.actual.intervenciones += 1

    def cerradas(self) -> list[Vuelta]:
        return [v for v in self.vueltas if v.fin is not None]

    def colores(self) -> list[list[str]]:
        """Matriz [vuelta][sector] con 'morado', 'verde' o 'amarillo' (solo vueltas con sectores)."""
        filas = [v.sectores for v in self.vueltas if v.sectores]
        mejor = [min((f[k] for f in filas if len(f) > k), default=None) for k in range(4)]
        salida = []
        for i, fila in enumerate(filas):
            colores = []
            for k, t in enumerate(fila):
                previos = [f[k] for f in filas[:i] if len(f) > k]
                if mejor[k] is not None and t <= mejor[k]:
                    colores.append("morado")
                elif not previos or t < min(previos):
                    colores.append("verde")
                else:
                    colores.append("amarillo")
            salida.append(colores)
        return salida

    def resumen(self, t: float) -> dict:
        cerradas = self.cerradas()
        tiempos = [v.tiempo for v in cerradas]
        ultima = tiempos[-1] if tiempos else None
        mejor = min(tiempos) if tiempos else None
        return {
            "cronometro": 0.0 if self.t0 is None else t - self.t0,
            "vuelta": min(len(self.vueltas), 4) if self.vueltas else 0,
            "ultima": ultima,
            "mejor": mejor,
            "delta": None if ultima is None or mejor is None else ultima - mejor,
            "tabla": [{"numero": v.numero, "sectores": v.sectores, "tiempo": v.tiempo,
                       "valida": v.valida, "intervenciones": v.intervenciones}
                      for v in self.vueltas if v.sectores],
            "colores": self.colores(),
        }
