"""Nodo sensor de accesos (puertas y ventanas) para el sistema de domotica."""

import random

from domotica_interfaces.msg import Accesos
from rcl_interfaces.msg import ParameterDescriptor, ParameterType, SetParametersResult
import rclpy
from rclpy.node import Node

ACCESOS_DISPONIBLES = [
    'puerta_entrada',
    'ventana_salon',
    'ventana_dormitorio',
    'puerta_terraza',
]


class SensorAccesosNodo(Node):
    """Publica la lista de puertas y ventanas abiertas en /accesos_topic."""

    def __init__(self) -> None:
        super().__init__('sensor_accesos_nodo')

        self.declare_parameter(
            'frecuencia',
            0.2,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Frecuencia de publicacion en Hz (debe ser > 0).',
            ),
        )
        self.declare_parameter(
            'forzar_accesos',
            False,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_BOOL,
                description='Si es True, publica accesos_forzados en lugar de simular.',
            ),
        )
        # Se indica explicitamente PARAMETER_STRING_ARRAY para aceptar listas vacias []
        self.declare_parameter(
            'accesos_forzados',
            [''],
            ParameterDescriptor(
                type=ParameterType.PARAMETER_STRING_ARRAY,
                description='Lista de accesos abiertos cuando forzar_accesos es True.',
            ),
        )

        self._frecuencia = float(self.get_parameter('frecuencia').value)
        if self._frecuencia <= 0.0:
            self.get_logger().warn(
                f'Frecuencia inicial invalida ({self._frecuencia}), usando 0.2 Hz.'
            )
            self._frecuencia = 0.2

        self._forzar_accesos = bool(self.get_parameter('forzar_accesos').value)
        self._accesos_forzados = self._limpiar_lista(
            self.get_parameter('accesos_forzados').value
        )

        # Estado simulado actual de accesos abiertos
        self._accesos_simulados: list[str] = []

        self._publicador = self.create_publisher(Accesos, '/accesos_topic', 10)
        self._temporizador = self.create_timer(
            1.0 / self._frecuencia, self._publicar_accesos
        )

        self.add_on_set_parameters_callback(self._al_cambiar_parametros)

        self.get_logger().info(
            f'sensor_accesos_nodo iniciado (frecuencia={self._frecuencia} Hz)'
        )

    @staticmethod
    def _limpiar_lista(valores) -> list[str]:
        """Filtra cadenas vacias usadas como marcador por defecto en ROS 2."""
        if not valores:
            return []
        return [str(v) for v in valores if str(v) != '']

    def _al_cambiar_parametros(self, params) -> SetParametersResult:
        """Valida y aplica cambios dinamicos de parametros."""
        nueva_frecuencia = None

        for param in params:
            if param.name == 'frecuencia':
                valor = float(param.value)
                if valor <= 0.0:
                    return SetParametersResult(
                        successful=False,
                        reason='La frecuencia debe ser estrictamente mayor que 0.0 Hz.',
                    )
                nueva_frecuencia = valor
            elif param.name == 'forzar_accesos':
                self._forzar_accesos = bool(param.value)
            elif param.name == 'accesos_forzados':
                self._accesos_forzados = self._limpiar_lista(param.value)

        if nueva_frecuencia is not None and nueva_frecuencia != self._frecuencia:
            self._frecuencia = nueva_frecuencia
            self._temporizador.cancel()
            self.destroy_timer(self._temporizador)
            self._temporizador = self.create_timer(
                1.0 / self._frecuencia, self._publicar_accesos
            )
            self.get_logger().info(
                f'Frecuencia de sensor_accesos_nodo actualizada a {self._frecuencia} Hz'
            )

        return SetParametersResult(successful=True)

    def _publicar_accesos(self) -> None:
        """Publica la lista actual de accesos abiertos en /accesos_topic."""
        msg = Accesos()

        if self._forzar_accesos:
            msg.abiertos = list(self._accesos_forzados)
        else:
            # Simulacion realista: cambia puntualmente algun acceso con baja probabilidad
            if random.random() < 0.35:
                acceso = random.choice(ACCESOS_DISPONIBLES)
                if acceso in self._accesos_simulados:
                    self._accesos_simulados.remove(acceso)
                else:
                    self._accesos_simulados.append(acceso)
            msg.abiertos = list(self._accesos_simulados)

        self._publicador.publish(msg)
        self.get_logger().debug(f'Accesos publicados: {msg.abiertos}')


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = SensorAccesosNodo()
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
