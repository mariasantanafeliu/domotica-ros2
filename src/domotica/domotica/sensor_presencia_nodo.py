"""Nodo sensor de presencia para el sistema de domotica."""

import random

from rcl_interfaces.msg import ParameterDescriptor, ParameterType, SetParametersResult
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool


class SensorPresenciaNodo(Node):
    """Publica el estado de presencia simulado o forzado en /presencia_topic."""

    def __init__(self) -> None:
        super().__init__('sensor_presencia_nodo')

        # Declaracion de parametros ROS configurables y dinamicos
        self.declare_parameter(
            'frecuencia',
            0.5,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Frecuencia de publicacion en Hz (debe ser > 0).',
            ),
        )
        self.declare_parameter(
            'forzar_estado',
            False,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_BOOL,
                description='Si es True, publica estado_forzado en lugar de simular.',
            ),
        )
        self.declare_parameter(
            'estado_forzado',
            True,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_BOOL,
                description='Valor booleano de presencia cuando forzar_estado es True.',
            ),
        )

        self._frecuencia = float(self.get_parameter('frecuencia').value)
        if self._frecuencia <= 0.0:
            self.get_logger().warn(
                f'Frecuencia inicial invalida ({self._frecuencia}), usando 0.5 Hz.'
            )
            self._frecuencia = 0.5

        self._forzar_estado = bool(self.get_parameter('forzar_estado').value)
        self._estado_forzado = bool(self.get_parameter('estado_forzado').value)

        # Estado simulado inicial con cierta continuidad temporal
        self._estado_simulado = True

        self._publicador = self.create_publisher(Bool, '/presencia_topic', 10)
        self._temporizador = self.create_timer(
            1.0 / self._frecuencia, self._publicar_presencia
        )

        self.add_on_set_parameters_callback(self._al_cambiar_parametros)

        self.get_logger().info(
            f'sensor_presencia_nodo iniciado (frecuencia={self._frecuencia} Hz)'
        )

    def _al_cambiar_parametros(self, params) -> SetParametersResult:
        """Valida y aplica cambios dinamicos en los parametros del sensor."""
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
            elif param.name == 'forzar_estado':
                self._forzar_estado = bool(param.value)
            elif param.name == 'estado_forzado':
                self._estado_forzado = bool(param.value)

        if nueva_frecuencia is not None and nueva_frecuencia != self._frecuencia:
            self._frecuencia = nueva_frecuencia
            self._temporizador.cancel()
            self.destroy_timer(self._temporizador)
            self._temporizador = self.create_timer(
                1.0 / self._frecuencia, self._publicar_presencia
            )
            self.get_logger().info(
                f'Frecuencia de sensor_presencia_nodo actualizada a {self._frecuencia} Hz'
            )

        return SetParametersResult(successful=True)

    def _publicar_presencia(self) -> None:
        """Publica el estado de presencia actual en /presencia_topic."""
        msg = Bool()

        if self._forzar_estado:
            msg.data = self._estado_forzado
        else:
            # Simulacion realista: probabilidad moderada de cambiar de estado
            if random.random() < 0.15:
                self._estado_simulado = not self._estado_simulado
            msg.data = self._estado_simulado

        self._publicador.publish(msg)
        self.get_logger().debug(f'Presencia publicada: {msg.data}')


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = SensorPresenciaNodo()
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
