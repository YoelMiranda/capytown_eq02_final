"""Núcleo integrado sin ROS/red. Recibe medidas y emite órdenes; no toca hardware."""
from dataclasses import dataclass
from .control_odometria.odom_compensada import OdomCompensada
import math
from .control_odometria.navegacion import Navegacion
from .control_odometria.navegacion_cerrada import NavegacionCerrada
from .control_odometria.reset_pose import DOCKS_MAP, componer, pose_en_mapa, calcular_map_odom
from .control_odometria.recalibracion_tramo import recalibrar_tramo
from .maquina_pit.coordinador_pit import CoordinadorPit


@dataclass
class Orden:
    v: float = 0.
    w: float = 0.
    mensajes: tuple = ()


class Carrera:
    def __init__(self, equipo=2, lazo_cerrado=False):
        if equipo not in range(1,11):
            raise ValueError('Equipo invalido')
        self.equipo = equipo
        self.lazo_cerrado = lazo_cerrado
        self.odom_comp = OdomCompensada()
        self.nav = NavegacionCerrada() if lazo_cerrado else Navegacion()
        self.pit = CoordinadorPit(pid_activo=lazo_cerrado)
        self.estado = 'ESPERA'
        self.cd = self.ca = 1.
        self.map_odom = (0.,0.,0.)
        self.pieza = None
        self.vuelta = 1
        self.vueltas = []
        self.pits = []
        self.sectores = []
        self.tramo = None
        self.motivo = None
        self.reset_pendiente = None

    @classmethod
    def desde_calibracion(cls, equipo=2, lazo_cerrado=False):
        import json
        from pathlib import Path

        ruta = Path(__file__).resolve().parents[1] / "calibracion_roscar5.json"

        with ruta.open(encoding="utf-8") as f:
            datos = json.load(f)

        cd, ca = datos["cd"], datos["ca"]

        if not all(type(x) in (int, float) and .7 <= x <= 1.3 for x in (cd, ca)):
            raise ValueError("Calibracion fuera de rango")

        carrera = cls(equipo, lazo_cerrado=lazo_cerrado)
        if lazo_cerrado:
            carrera.cd = datos.get('odom_cd', 1.0)
            carrera.ca = datos.get('odom_ca', 1.0)
            if not all(type(x) in (int, float) and .7 <= x <= 1.3
                       for x in (carrera.cd, carrera.ca)):
                raise ValueError('Calibracion odometrica invalida')
        else:
            carrera.cd = cd
            carrera.ca = ca
        return carrera

    def iniciar(self, ahora, ts, *, autorizado, enlace, bandera_roja):
        if self.estado != 'ESPERA' or not autorizado or not enlace or bandera_roja:
            return False
        self.inicio = self.ultimo_t = ahora
        self.inicio_vuelta = ts
        self.pit.iniciar(self.equipo,1,None,ahora)
        self.estado = 'PIT'
        return True

    def cancelar(self, motivo='Cancelado'):
        self.estado,self.motivo = 'FALLA',motivo
        self.nav.ejecutor.cancelar()
        self.pit.cancelar()
        return Orden()

    @property
    def dock_esperado(self):
        return self.pit.estacion if self.estado == 'PIT' else self.nav.destino

    def recibir_resultado(self, estacion, mensaje, ahora, **seguridad):
        if self.estado != 'PIT':
            return False
        return self.pit.recibir_resultado(estacion,mensaje,ahora,**seguridad)

    def actualizar(self, ahora, ts, odom, pose=None, t_pose=None, *, autorizado, enlace, bandera_roja, reset_real=None, t_odom=None):
        if self.estado in ('ESPERA','FIN','FALLA'):
            return Orden()
        if (not all(math.isfinite(a) for a in (ahora,ts,*odom)) or ahora < self.ultimo_t
                or ahora-self.inicio >= 720 or not autorizado or not enlace or bandera_roja):
            return self.cancelar('Seguridad o tiempo de carrera')
        self.ultimo_t = ahora
        seguridad = dict(autorizado=autorizado,enlace=enlace,bandera_roja=bandera_roja)
        if self.estado == 'NAVEGANDO':
            if self.lazo_cerrado:
                if (t_odom is None or not math.isfinite(t_odom)
                        or not 0 <= ahora-t_odom <= .25):
                    return self.cancelar('Odometria no vigente')
                v,w = self.nav.actualizar(
                    ahora, self.odom_comp.actualizar(odom), t_odom
                )
                if self.nav.estado == 'FALLA':
                    return self.cancelar('Falla navegacion cerrada')
            else:
                v,w = self.nav.actualizar(ahora)
            if self.nav.estado != 'PIT_PENDIENTE':
                return Orden(v,w)
            self.sectores.append(ahora-self.inicio_tramo)
            destino = self.nav.destino
            # E1 al regreso cierra la vuelta anterior; su carga inicia la siguiente.
            if destino == 1:
                vuelta = dict(v=1,ts=ts,equipo=self.equipo,numero=self.vuelta,
                              t_inicio=self.inicio_vuelta,t_fin=ts,estaciones=[1,2,3,4])
                vuelta["tiempos_sectores"] = list(self.sectores)
                self.vueltas.append(vuelta | {'sectores':list(self.sectores)})
                salida = ((f'granprix/eq{self.equipo:02d}/vuelta',vuelta),)
                if self.vuelta == 4:
                    self.estado = 'FIN'
                    return Orden(mensajes=salida)
                self.vuelta += 1
                self.inicio_vuelta = ts
                self.sectores = []
            else:
                salida = ()
            self.pit.iniciar(self.equipo,destino,self.pieza,ahora)
            self.estado = 'PIT'
            return Orden(mensajes=salida)
        if reset_real is not None and self.pit.estado == 'MEDICION_FINAL':
            if (t_pose is None or t_odom is None
                    or not all(math.isfinite(t) for t in (t_pose,t_odom))
                    or not 0 <= ahora-t_odom <= .15
                    or abs(t_pose-t_odom) > .15):
                pose = t_pose = None

        salida = self.pit.actualizar(ahora,ts,pose,t_pose,**seguridad)
        if self.pit.estado == 'FALLA':
            return self.cancelar(self.pit.motivo)
        if salida.pose_reset is None:
            return Orden(salida.v,salida.w,salida.mensajes)
        # En simulacion el reset se aplica a la transformacion interna. El adaptador
        # ROS debe confirmar publicacion TF y usar muestras sincronizadas antes de salir.
        try:
            final_map = pose_en_mapa(self.pit.estacion,salida.pose_reset)
            if (not self.lazo_cerrado and self.tramo is not None
                    and self.reset_pendiente is None):
                medida = pose_en_mapa(self.pit.estacion,self.pit.pose_antes)
                cd,ca = recalibrar_tramo(self.tramo[0],medida,*self.tramo[1:],self.cd,self.ca)
                # Rechazar escalas fuera del intervalo provisional de seguridad.
                if not (.7 <= cd <= 1.3 and .7 <= ca <= 1.3):
                    return self.cancelar('Escala fuera de rango')
                self.cd,self.ca = cd,ca
            if self.reset_pendiente is None:
                self.map_odom = calcular_map_odom(final_map,odom)
                self.reset_pendiente = self.map_odom
        except (ValueError,TypeError) as exc:
            return self.cancelar(str(exc))
        if reset_real is not None:
            resultado = reset_real(self.map_odom)
            if resultado is None:
                return Orden()
            if resultado is not True:
                return self.cancelar('Reset TF fallido')

        confirmado = self.pit.confirmar_reset(ahora,ts,True,**seguridad)
        if confirmado.estado != 'SALIENDO':
            return self.cancelar('Reset fallido')
        self.reset_pendiente = None
        self.pieza = self.pit.pieza
        self.pits.append(dict(vuelta=self.vuelta,estacion=self.pit.estacion, llegada=self.pit.inicio, llegada_ts=ts-(ahora-self.pit.inicio),
            tiempo=ahora-self.pit.inicio, antes=self.pit.pose_antes, despues=self.pit.pose_despues,
            reintentos=self.pit.supervisor.reintentos,cd=self.cd,ca=self.ca,pieza=self.pieza))
        if self.nav.estado == 'PIT_PENDIENTE':
            self.nav.confirmar_pit()
        if self.lazo_cerrado:
            self.odom_comp.iniciar(final_map, odom, self.cd, self.ca)
        self.nav.salir_del_pit(componer(self.map_odom,odom),self.cd,self.ca)
        self.tramo = (final_map,self.nav.giro,self.nav.distancia)
        self.inicio_tramo = ahora
        self.estado = 'NAVEGANDO'
        return Orden(mensajes=salida.mensajes+confirmado.mensajes)
