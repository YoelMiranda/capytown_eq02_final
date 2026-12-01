class BrazoSimulado:
    """Solo prueba secuencia y pose recibida; NO simula cinemática ni alcance."""
    def __init__(self):
        self.acciones = []

    def retirar(self, pieza, pose):
        self.acciones.append(('retirar',pieza,pose))
        return .7

    def colocar(self, pieza, pose):
        self.acciones.append(('colocar',pieza,pose))
        return .7
