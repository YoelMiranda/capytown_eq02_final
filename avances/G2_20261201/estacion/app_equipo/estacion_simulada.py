from .estrategia import EstrategiaDeCambio, PoseDock
from .brazo_simulado import BrazoSimulado


class EstacionSimulada:
    def __init__(self, rol):
        self.rol = rol
        self.brazo = BrazoSimulado()
        self.estrategia = EstrategiaDeCambio(rol,self.brazo)

    def atender(self, mensaje, turno, ts, roja=False):
        if roja or mensaje.get('equipo') != turno or mensaje.get('dock') != self.rol or mensaje.get('v') != 1:
            return None
        p = mensaje['pose']
        r = self.estrategia.cambiar(PoseDock(p['dx'],p['dy'],p['dth']),mensaje.get('pieza_trae'))
        return {'v':1,'ts':ts+r.t_cambio,'equipo':turno,'ok':r.ok,'pieza_dejo':r.pieza_dejo,'t_cambio':r.t_cambio}
