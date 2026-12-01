from .ruta import DOCKS, siguiente_estacion
from .planificador_tramo import planificar_tramo
from .ejecutor_tramo import EjecutorTramo


class Navegacion:
    def __init__(self):
        self.estacion = 1
        self.destino = None
        self.estado = 'EN_PIT'
        self.ejecutor = EjecutorTramo()

    def salir_del_pit(self, pose, cd=1., ca=1.):
        if self.estado != 'EN_PIT':
            raise RuntimeError('El carrito no esta listo')
        self.destino = siguiente_estacion(self.estacion)
        self.giro, self.distancia = planificar_tramo(*pose, *DOCKS[self.destino])
        self.ejecutor.iniciar(self.giro,self.distancia,cd,ca)
        self.estado = 'NAVEGANDO'

    def actualizar(self, ahora):
        if self.estado != 'NAVEGANDO':
            return 0.,0.
        v,w = self.ejecutor.actualizar(ahora)
        if self.ejecutor.estado == 'FIN':
            self.estado = 'PIT_PENDIENTE'
        return v,w

    def confirmar_pit(self):
        if self.estado != 'PIT_PENDIENTE':
            raise RuntimeError('No hay pit pendiente')
        self.estacion = self.destino
        self.destino = None
        self.estado = 'EN_PIT'
