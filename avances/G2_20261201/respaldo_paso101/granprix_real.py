import argparse
import time
import math
import getpass
import rclpy
import cv2
from rosidl_runtime_py.utilities import get_message
from rclpy.qos import QoSProfile, ReliabilityPolicy

from controlador_real import ControladorReal, Orden
from ciclo_oficial import CicloOficial
from puente_motores import PuenteMotores


def reloj_oficial_validado():
    # Pendiente de verificar NTP con Race Control.
    return False


def habilitacion_fisica_validada():
    # Pendiente de validar las protecciones fisicas.
    return False


class MotoresEnsayo:

    def habilitar(self, **seguridad):
        return True

    def enviar(self, v, w, **seguridad):
        return (
            math.isfinite(v)
            and math.isfinite(w)
            and abs(v) <= 0.20
            and abs(w) <= 0.80
        )

    def detener(self):
        pass


class MQTTEnsayo:

    def procesar(self):
        pass

    def seguridad(self):
        return {
            "autorizado": True,
            "enlace": True,
            "bandera_roja": False
        }

    def entregar_resultados(self, carrera):
        return 0

    def publicar_orden(self, orden):
        pass
from puente_mqtt import PuenteMQTT
from carrito.control_odometria.reset_pose import componer
from registro_real import RegistroCarrera
from tablero_real import (
    iniciar_tablero, actualizar_datos, emergencia, actualizar_imagen
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--equipo", type=int, default=2)
    parser.add_argument("--tamano", type=float, default=0.06)
    parser.add_argument("--id", type=int, default=1)
    parser.add_argument("--broker", default=None)
    parser.add_argument("--usuario", default=None)
    parser.add_argument(
        "--ensayo-ciclo", action="store_true"
    )
    parser.add_argument(
        "--oficial", action="store_true"
    )
    args = parser.parse_args()

    if args.oficial:
        if args.ensayo_ciclo:
            parser.error("Modos incompatibles")

        if not args.broker:
            parser.error("Falta el broker oficial")

        if not reloj_oficial_validado():
            parser.error("Reloj oficial no validado")

        if not habilitacion_fisica_validada():
            parser.error("Movimiento fisico no validado")

    if args.ensayo_ciclo and args.broker:
        parser.error("El ensayo debe ejecutarse sin broker real")

    rclpy.init()
    controlador = None
    servidor = None
    puente = None
    motores = None
    ciclo_real = None
    registro = None

    try:
        controlador = ControladorReal(
            args.equipo, args.tamano
        )

        servidor = iniciar_tablero(8080)
        registro = RegistroCarrera()
        print("Registro:", registro.ruta)

        if args.broker:
            usuario = args.usuario or f"carrito{args.equipo:02d}"
            clave = getpass.getpass("Clave MQTT: ")

            puente = PuenteMQTT(
                args.equipo, usuario, clave
            )
            puente.preparar_last_will()
            puente.conectar(args.broker)

            if args.oficial:
                motores = PuenteMotores(controlador)

                ciclo_real = CicloOficial(
                    controlador,
                    puente,
                    motores,
                    emergencia,
                    reloj_oficial_validado
                )

        print("GRANPRIX - ROSCAR5")
        print("Tablero disponible en puerto 8080")
        print("Modo supervision: motores desactivados")

        bateria = {"valor": None}
        sub_bateria = None

        def recibir_bateria(msg):
            bateria["valor"] = getattr(msg, "data", None)

        orden = Orden()
        iniciado = False
        ultimos_mensajes = []

        ciclo_ensayo = CicloOficial(
            controlador,
            MQTTEnsayo(),
            MotoresEnsayo(),
            emergencia,
            lambda: True
        )

        proxima = time.monotonic()

        while rclpy.ok():
            rclpy.spin_once(
                controlador, timeout_sec=0.05
            )

            if puente is not None and ciclo_real is None:
                puente.procesar()

            if emergencia.is_set() and not controlador.estop:
                controlador.activar_estop()

            controlador.tf.publicar()

            if ciclo_real is not None:
                orden = ciclo_real.actualizar()

            if args.ensayo_ciclo:
                orden = ciclo_ensayo.actualizar()

                if orden.mensajes:
                    ultimos_mensajes = [
                        topico for topico, mensaje
                        in orden.mensajes
                    ]

            registro.guardar_eventos(
                controlador.carrera, orden
            )

            if time.monotonic() < proxima:
                continue

            vision = controlador.vision

            if not args.oficial and not args.ensayo_ciclo:
                pose, t_pose = vision.leer(args.id)
                tag_consultado = args.id
            else:
                pose, t_pose = None, None
                tag_consultado = None

                if controlador.carrera.estado == "PIT":
                    destino = controlador.carrera.dock_esperado

                    if getattr(vision, "ultima_estacion", None) == destino:
                        t = getattr(vision, "ultimo_t_pose", None)

                        if t is not None and 0 <= time.monotonic()-t <= .5:
                            pose = vision.ultima_pose
                            t_pose = t
                            tag_consultado = destino

            seguridad = {
                "autorizado": False,
                "enlace": False,
                "bandera_roja": True
            }

            if puente is not None:
                seguridad = puente.seguridad()

            if sub_bateria is None:
                tipos = dict(controlador.get_topic_names_and_types())
                if len(tipos.get("/battery", [])) == 1:
                    clase = get_message(tipos["/battery"][0])
                    sub_bateria = controlador.create_subscription(
                        clase, "/battery", recibir_bateria,
                        QoSProfile(
                            depth=1,
                            reliability=ReliabilityPolicy.BEST_EFFORT
                        )
                    )

            imagen = None
            frame = controlador.vision.ultimo_frame

            if puente is None and frame is not None:
                ok, jpeg = cv2.imencode(".jpg", frame)
                if ok:
                    imagen = jpeg.tobytes()

            actualizar_imagen(imagen)

            carrera = controlador.carrera
            inicio = getattr(carrera, "inicio", None)
            cronometro = 0.0

            if inicio is not None:
                fin = time.monotonic()

                if carrera.estado in ("FIN", "FALLA"):
                    fin = carrera.ultimo_t

                cronometro = round(max(0, fin-inicio), 2)

            tiempos_vueltas = [
                round(v["t_fin"]-v["t_inicio"], 2)
                for v in carrera.vueltas
            ]

            actualizar_datos(
                cronometro=cronometro,
                vueltas_completadas=len(carrera.vueltas),
                vueltas_totales=4,
                tiempos_vueltas_s=tiempos_vueltas,
                tiempos_sectores_s=[
                    round(t, 2) for t in carrera.sectores
                ],
                pieza=carrera.pieza,
                estado_pit=carrera.pit.estado,
                destino=carrera.dock_esperado
                    if carrera.estado != "ESPERA"
                    else None,
                reintentos=sum(
                    p["reintentos"] for p in carrera.pits
                ),
                ultimo_pit_s=round(
                    carrera.pits[-1]["tiempo"], 2
                ) if carrera.pits else None,
                motivo_fallo=carrera.motivo,
                tag_consultado=tag_consultado,
                modo=("OFICIAL" if args.oficial else
                      "ENSAYO" if args.ensayo_ciclo else
                      "SUPERVISION"),
                motores_activos=(
                    motores is not None and motores.habilitado
                ),
                velocidad_lineal_calculada=orden.v,
                velocidad_angular_calculada=orden.w,
                mensajes_calculados=ultimos_mensajes,
                bateria=bateria["valor"],
                video_disponible=imagen is not None,
                estado=controlador.carrera.estado,
                vuelta=controlador.carrera.vuelta,
                estacion=getattr(
                    carrera.pit, "estacion", None
                ),
                odom=controlador.odom,
                pose_tag=pose,
                cd=controlador.carrera.cd,
                ca=controlador.carrera.ca,
                mqtt=seguridad["enlace"],
                autorizado=seguridad["autorizado"],
                bandera_roja=seguridad["bandera_roja"],
                estop=controlador.estop
            )

            if puente is not None:
                pose_global = None

                if (
                    controlador.tf.map_odom is not None
                    and controlador.odom_disponible()
                ):
                    x, y, theta = componer(
                        controlador.tf.map_odom,
                        controlador.odom
                    )
                    pose_global = {
                        "x": x, "y": y, "theta": theta
                    }

                bat = bateria["valor"]

                if not isinstance(bat, (int, float)):
                    bat = None
                elif not math.isfinite(bat):
                    bat = None

                puente.publicar_telemetria(
                    pose_global,
                    bat,
                    controlador.velocidad_medida
                    if controlador.odom_disponible()
                    else None
                )

            registro.guardar(
                estado=controlador.carrera.estado,
                vuelta=controlador.carrera.vuelta,
                estado_pit=controlador.carrera.pit.estado,
                estacion=getattr(
                    controlador.carrera.pit, "estacion", None
                ),
                odom=controlador.odom,
                pose_tag=pose,
                tag_consultado=tag_consultado,
                cd=controlador.carrera.cd,
                ca=controlador.carrera.ca,
                v_calculada=orden.v,
                w_calculada=orden.w,
                estop=controlador.estop,
                mqtt=seguridad["enlace"]
            )

            proxima = time.monotonic() + 0.5

    except KeyboardInterrupt:
        print("Programa detenido")

    finally:
        if motores is not None:
            motores.cerrar()

        if registro is not None:
            registro.cerrar()
            print("Registros:", registro.ruta)
            print("Registros perdidos:", registro.perdidos)
            print("Error de registro:", registro.error)

        if puente is not None:
            puente.cerrar()

        if servidor is not None:
            servidor.shutdown()
            servidor.server_close()

        if controlador is not None:
            controlador.cerrar()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
