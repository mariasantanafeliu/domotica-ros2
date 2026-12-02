"""Nodo controlador que evalua el estado de la casa y comanda los actuadores."""

import time

from domotica_interfaces.msg import EstadoCasa
from domotica_interfaces.srv import ControlDispositivo
from rcl_interfaces.msg import ParameterDescriptor, ParameterType, SetParametersResult
import rclpy
from rclpy.exceptions import ParameterUninitializedException
from rclpy.node import Node
from rclpy.parameter import Parameter


class ControladorNodo(Node):
    """Suscribe a /estado_casa_topic, aplica reglas YAML, watchdog y modo vacaciones."""

    def __init__(self) -> None:
        super().__init__('controlador_nodo')

        # Declaracion sin valores por defecto hardcodeados: deben cargarse desde YAML
        self.declare_parameter(
            'temp_min',
            Parameter.Type.DOUBLE,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Temperatura minima (C) para encender la calefaccion.',
            ),
        )
        self.declare_parameter(
            'temp_max',
            Parameter.Type.DOUBLE,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Temperatura maxima (C) para apagar la calefaccion.',
            ),
        )
        self.declare_parameter(
            'lux_min',
            Parameter.Type.DOUBLE,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Luminosidad minima (lux) por debajo de la cual se enciende la luz.',
            ),
        )

        # Parametros opcionales/extra configurables desde YAML y dinamicamente
        self.declare_parameter(
            'watchdog_timeout',
            5.0,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Tiempo maximo (s) sin datos en /estado_casa_topic antes de alertar.',
            ),
        )
        self.declare_parameter(
            'modo_vacaciones',
            False,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_BOOL,
                description='Si es True, apaga luz/calefaccion y arma la alarma.',
            ),
        )

        # Lectura obligatoria de umbrales desde parametros externos (p. ej. config/reglas.yaml)
        try:
            self._temp_min = float(self.get_parameter('temp_min').value)
            self._temp_max = float(self.get_parameter('temp_max').value)
            self._lux_min = float(self.get_parameter('lux_min').value)
        except ParameterUninitializedException as exc:
            self.get_logger().fatal(
                'Faltan parametros obligatorios (temp_min, temp_max, lux_min). '
                'Cargalos desde config/reglas.yaml mediante el archivo launch o --params-file.'
            )
            raise RuntimeError(
                'Los umbrales temp_min, temp_max y lux_min deben proporcionarse por YAML.'
            ) from exc

        if self._temp_min >= self._temp_max:
            raise ValueError(
                f'Configuracion invalida: temp_min ({self._temp_min}) debe ser menor que '
                f'temp_max ({self._temp_max}).'
            )

        self._watchdog_timeout = float(self.get_parameter('watchdog_timeout').value)
        if self._watchdog_timeout <= 0.0:
            self.get_logger().warn(
                f'watchdog_timeout invalido ({self._watchdog_timeout}), usando 5.0 s.'
            )
            self._watchdog_timeout = 5.0

        self._modo_vacaciones = bool(self.get_parameter('modo_vacaciones').value)

        # Estados internos iniciales de los dispositivos y avisos (todos apagados)
        self._calefaccion_on = False
        self._luz_on = False
        self._alarma_on = False
        self._aviso_ahorro_activo = False
        self._ultimo_estado_casa: EstadoCasa | None = None

        # Estado interno del watchdog de sensores
        self._tiempo_inicio = time.monotonic()
        self._ultimo_mensaje_ts: float | None = None
        self._watchdog_en_alerta = False
        self._timer_reevaluacion = None

        # Permitir ajuste dinamico de umbrales, watchdog y modo vacaciones en tiempo de ejecucion
        self.add_on_set_parameters_callback(self._al_cambiar_parametros)

        # Cliente de servicio para comandar los actuadores de forma asincrona
        self.cli = self.create_client(ControlDispositivo, 'controlar_dispositivo')

        # Suscripcion al estado agregado de la vivienda
        self._sub_estado = self.create_subscription(
            EstadoCasa, '/estado_casa_topic', self._cb_estado_casa, 10
        )

        # Temporizador periodico del watchdog (comprobacion cada 1.0 s)
        self._watchdog_timer = self.create_timer(1.0, self._cb_watchdog)

        self.get_logger().info(
            f'controlador_nodo iniciado con umbrales: temp_min={self._temp_min} C, '
            f'temp_max={self._temp_max} C, lux_min={self._lux_min} lux, '
            f'watchdog_timeout={self._watchdog_timeout} s, '
            f'modo_vacaciones={self._modo_vacaciones}'
        )

    def _al_cambiar_parametros(self, params) -> SetParametersResult:
        """Valida y actualiza dinamicamente los umbrales, watchdog y modo_vacaciones."""
        temp_min = self._temp_min
        temp_max = self._temp_max
        lux_min = self._lux_min
        watchdog_timeout = self._watchdog_timeout
        nuevo_modo_vacaciones = self._modo_vacaciones
        cambio_vacaciones = False

        for param in params:
            if param.name == 'temp_min':
                temp_min = float(param.value)
            elif param.name == 'temp_max':
                temp_max = float(param.value)
            elif param.name == 'lux_min':
                lux_min = float(param.value)
            elif param.name == 'watchdog_timeout':
                watchdog_timeout = float(param.value)
            elif param.name == 'modo_vacaciones':
                val = bool(param.value)
                if val != nuevo_modo_vacaciones:
                    nuevo_modo_vacaciones = val
                    cambio_vacaciones = True

        if temp_min >= temp_max:
            return SetParametersResult(
                successful=False,
                reason='temp_min debe ser estrictamente menor que temp_max.',
            )
        if lux_min < 0.0:
            return SetParametersResult(
                successful=False,
                reason='lux_min no puede ser negativo.',
            )
        if watchdog_timeout <= 0.0:
            return SetParametersResult(
                successful=False,
                reason='watchdog_timeout debe ser estrictamente mayor que 0.0 s.',
            )

        self._temp_min = temp_min
        self._temp_max = temp_max
        self._lux_min = lux_min
        self._watchdog_timeout = watchdog_timeout

        if cambio_vacaciones:
            self._modo_vacaciones = nuevo_modo_vacaciones
            self.get_logger().info(
                f"modo_vacaciones actualizado a {self._modo_vacaciones}."
            )
            self._programar_reevaluacion()

        return SetParametersResult(successful=True)

    def _programar_reevaluacion(self) -> None:
        """Programa una reevaluacion inmediata fuera de la callback de parametros."""
        if self._timer_reevaluacion is not None:
            self._timer_reevaluacion.cancel()
            self.destroy_timer(self._timer_reevaluacion)
        self._timer_reevaluacion = self.create_timer(0.02, self._cb_reevaluacion)

    def _cb_reevaluacion(self) -> None:
        """Ejecuta una unica reevaluacion de reglas tras cambiar modo_vacaciones."""
        if self._timer_reevaluacion is not None:
            self._timer_reevaluacion.cancel()
            self.destroy_timer(self._timer_reevaluacion)
            self._timer_reevaluacion = None
        self._evaluar_estado(self._ultimo_estado_casa)

    def _cb_watchdog(self) -> None:
        """Comprueba periodicamente si llegan lecturas recientes en /estado_casa_topic."""
        referencia = (
            self._ultimo_mensaje_ts
            if self._ultimo_mensaje_ts is not None
            else self._tiempo_inicio
        )
        transcurrido = time.monotonic() - referencia

        if transcurrido > self._watchdog_timeout:
            self._watchdog_en_alerta = True
            self.get_logger().warn(
                f'[WATCHDOG] Alerta: los sensores no responden desde hace '
                f'{transcurrido:.1f} s'
            )

    def _solicitar_actuacion(self, dispositivo: str, encender: bool) -> bool:
        """Envia una peticion asincrona a controlar_dispositivo si el servicio esta disponible."""
        if not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn(
                f"Servicio 'controlar_dispositivo' no disponible; "
                f"se reintentara {dispositivo} -> {'ON' if encender else 'OFF'} en la siguiente lectura."
            )
            return False

        req = ControlDispositivo.Request()
        req.dispositivo = dispositivo
        req.encender = encender

        future = self.cli.call_async(req)
        future.add_done_callback(
            lambda fut, disp=dispositivo: self._cb_respuesta_actuador(fut, disp)
        )
        return True

    def _cb_respuesta_actuador(self, future, dispositivo: str) -> None:
        """Muestra el resultado de la llamada asincrona al servicio de actuadores."""
        try:
            res = future.result()
        except Exception as exc:
            self.get_logger().error(
                f"Error en llamada al servicio para '{dispositivo}': {exc}"
            )
            return

        if res.exito:
            self.get_logger().info(
                f"Respuesta servicio [{dispositivo}]: exito={res.exito}, estado='{res.estado}'"
            )
        else:
            self.get_logger().warn(
                f"Respuesta servicio [{dispositivo}]: exito={res.exito}, estado='{res.estado}'"
            )

    def _cb_estado_casa(self, msg: EstadoCasa) -> None:
        """Actualiza la marca temporal del watchdog y evalua las reglas domoticas."""
        self._ultimo_mensaje_ts = time.monotonic()
        if self._watchdog_en_alerta:
            self._watchdog_en_alerta = False
            self.get_logger().info(
                '[WATCHDOG] Comunicacion con los sensores recuperada.'
            )

        self._ultimo_estado_casa = msg
        self._evaluar_estado(msg)

    def _evaluar_estado(self, msg: EstadoCasa | None) -> None:
        """Calcula el estado deseado de cada dispositivo y actua unicamente si cambia."""
        if self._modo_vacaciones:
            nueva_calefaccion = False
            nueva_luz = False
            nueva_alarma = True
            detalle_calef = 'modo_vacaciones=True'
            detalle_luz = 'modo_vacaciones=True'
            detalle_alarma = 'modo_vacaciones=True'
            abiertos = list(msg.accesos.abiertos) if msg is not None else []
        else:
            if msg is None:
                return

            presencia = bool(msg.presencia)
            temperatura = float(msg.ambiente.temperatura)
            luminosidad = float(msg.ambiente.luminosidad)
            habitacion = msg.ambiente.habitacion
            abiertos = list(msg.accesos.abiertos)

            # 1. Regla de calefaccion (con banda de histeresis entre temp_min y temp_max)
            nueva_calefaccion = self._calefaccion_on
            if not presencia or temperatura > self._temp_max:
                nueva_calefaccion = False
            elif presencia and temperatura < self._temp_min:
                nueva_calefaccion = True

            # 2. Regla de iluminacion
            nueva_luz = presencia and (luminosidad < self._lux_min)

            # 3. Regla de alarma de intrusion
            nueva_alarma = (not presencia) and (len(abiertos) > 0)

            detalle_calef = (
                f'habitacion={habitacion}, T={temperatura:.2f} C, presencia={presencia}'
            )
            detalle_luz = (
                f'habitacion={habitacion}, L={luminosidad:.1f} lux, presencia={presencia}'
            )
            detalle_alarma = f'presencia={presencia}, accesos_abiertos={abiertos}'

        if nueva_calefaccion != self._calefaccion_on:
            if self._solicitar_actuacion('calefaccion', nueva_calefaccion):
                self._calefaccion_on = nueva_calefaccion
                estado_txt = 'ON' if self._calefaccion_on else 'OFF'
                self.get_logger().info(f'Calefaccion -> {estado_txt} ({detalle_calef})')

        if nueva_luz != self._luz_on:
            if self._solicitar_actuacion('luz', nueva_luz):
                self._luz_on = nueva_luz
                estado_txt = 'ON' if self._luz_on else 'OFF'
                self.get_logger().info(f'Luz -> {estado_txt} ({detalle_luz})')

        if nueva_alarma != self._alarma_on:
            if self._solicitar_actuacion('alarma', nueva_alarma):
                self._alarma_on = nueva_alarma
                estado_txt = 'ON' if self._alarma_on else 'OFF'
                self.get_logger().info(f'Alarma -> {estado_txt} ({detalle_alarma})')

        # 4. Aviso de ahorro energetico: calefaccion ON con alguna ventana abierta
        ventanas_abiertas = [a for a in abiertos if 'ventana' in a.lower()]
        nuevo_aviso_ahorro = self._calefaccion_on and (len(ventanas_abiertas) > 0)
        if nuevo_aviso_ahorro != self._aviso_ahorro_activo:
            self._aviso_ahorro_activo = nuevo_aviso_ahorro
            if self._aviso_ahorro_activo:
                self.get_logger().warn(
                    f'AVISO DE AHORRO: Calefaccion ON con ventana(s) abierta(s): '
                    f'{ventanas_abiertas}'
                )
            else:
                self.get_logger().info(
                    'Aviso de ahorro desactivado: ya no hay desperdicio termico por ventanas.'
                )


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = ControladorNodo()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
