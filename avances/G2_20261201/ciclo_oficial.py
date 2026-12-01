from carrito.carrera import Orden


class CicloOficial:

    def __init__(self, controlador, mqtt, motores,
                 emergencia, reloj_validado, inicio_autorizado=lambda: True, precondiciones=lambda: True):

        self.controlador = controlador
        self.mqtt = mqtt
        self.motores = motores
        self.emergencia = emergencia
        self.reloj_validado = reloj_validado

        self.inicio_autorizado = inicio_autorizado
        self.precondiciones = precondiciones
        self.iniciado = False
        self.terminado = False

    def seguro(self, seguridad):
        return (
            seguridad["autorizado"]
            and seguridad["enlace"]
            and not seguridad["bandera_roja"]
            and not self.emergencia.is_set()
            and not self.controlador.estop
            and self.controlador.odom_disponible()
            and self.reloj_validado()
            and self.precondiciones()
        )

    def cancelar(self, motivo):
        self.motores.detener()
        self.terminado = True
        return self.controlador.carrera.cancelar(motivo)

    def actualizar(self):

        if self.terminado:
            return Orden()

        try:
            self.mqtt.procesar()
            seguridad = self.mqtt.seguridad()

            if not self.seguro(seguridad):
                if self.iniciado:
                    return self.cancelar("Seguridad perdida")
                return Orden()

            if not self.iniciado:
                if not self.inicio_autorizado():
                    return Orden()
                if not self.motores.habilitar(**seguridad):
                    return Orden()

                self.iniciado = self.controlador.iniciar_carrera(
                    **seguridad
                )

                if not self.iniciado:
                    return self.cancelar("Inicio fallido")

            self.mqtt.entregar_resultados(
                self.controlador.carrera
            )

            orden = self.controlador.ciclo(**seguridad)

            self.mqtt.procesar()
            seguridad = self.mqtt.seguridad()

            if not self.seguro(seguridad):
                return self.cancelar("Seguridad perdida")

            if self.controlador.carrera.estado == "FALLA":
                return self.cancelar(
                    self.controlador.carrera.motivo
                )

            if not self.motores.enviar(
                orden.v, orden.w, **seguridad
            ):
                return self.cancelar("Orden rechazada")

            if self.mqtt.publicar_orden(orden) is False:
                return self.cancelar("Publicacion MQTT fallida")

            if self.controlador.carrera.estado == "FIN":
                self.motores.detener()
                self.terminado = True

            return orden

        except Exception as exc:
            return self.cancelar(str(exc))
