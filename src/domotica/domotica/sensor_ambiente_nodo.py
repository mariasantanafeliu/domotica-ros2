"""Nodo sensor de ambiente (temperatura y luminosidad) para el sistema de domotica."""

import math
import random
import time

from domotica_interfaces.msg import Ambiente
from rcl_interfaces.msg import ParameterDescriptor, ParameterType, SetParametersResult
import rclpy
from rclpy.node import Node


class SensorAmbienteNodo(Node):
    """Publica lecturas simuladas o forzadas de temperatura y luminosidad en /ambiente_topic."""

    def __init__(self) -> None:
        super().__init__('sensor_ambiente_nodo')

        # Declaracion de parametros ROS (incluyendo soporte para ajuste dinamico)
        self.declare_parameter(
            'frecuencia',
            1.0,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Frecuencia de publicacion en Hz (debe ser > 0).',
            ),
        )
        self.declare_parameter(
            'habitacion',
            'salon',
            ParameterDescriptor(
                type=ParameterType.PARAMETER_STRING,
                description='Nombre de la habitacion monitorizada.',
            ),
        )
        self.declare_parameter(
            'forzar_valores',
            False,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_BOOL,
                description='Si es True, publica temp_forzada y lux_forzada en lugar de simular.',
            ),
        )
        self.declare_parameter(
            'temp_forzada',
            21.0,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Temperatura fija en grados Celsius cuando forzar_valores es True.',
            ),
        )
        self.declare_parameter(
            'lux_forzada',
            300.0,
            ParameterDescriptor(
                type=ParameterType.PARAMETER_DOUBLE,
                description='Luminosidad fija en lux cuando forzar_valores es True.',
            ),
        )

        # Lectura inicial de parametros
        self._frecuencia = float(self.get_parameter('frecuencia').value)
        if self._frecuencia <= 0.0:
            self.get_logger().warn(
                f'Frecuencia inicial invalida ({self._frecuencia}), usando 1.0 Hz.'
            )
            self._frecuencia = 1.0

        self._habitacion = str(self.get_parameter('habitacion').value)
        self._forzar_valores = bool(self.get_parameter('forzar_valores').value)
        self._temp_forzada = float(self.get_parameter('temp_forzada').value)
        self._lux_forzada = float(self.get_parameter('lux_forzada').value)

        # Referencia temporal para generar curvas de simulacion suaves
        self._inicio = time.monotonic()

        # Publicador de datos ambientales
        self._publicador = self.create_publisher(Ambiente, '/ambiente_topic', 10)

        # Temporizador de publicacion periodica
        self._temporizador = self.create_timer(
            1.0 / self._frecuencia, self._publicar_lectura
        )

        # Callback para modificar parametros dinamicamente en tiempo de ejecucion
        self.add_on_set_parameters_callback(self._al_cambiar_parametros)

        self.get_logger().info(
            f'sensor_ambiente_nodo iniciado (habitacion={self._habitacion}, '
            f'frecuencia={self._frecuencia} Hz)'
        )

    def _al_cambiar_parametros(self, params) -> SetParametersResult:
        """Valida y aplica cambios dinamicos de parametros ROS."""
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
            elif param.name == 'habitacion':
                self._habitacion = str(param.value)
            elif param.name == 'forzar_valores':
                self._forzar_valores = bool(param.value)
            elif param.name == 'temp_forzada':
                self._temp_forzada = float(param.value)
            elif param.name == 'lux_forzada':
                self._lux_forzada = float(param.value)

        # Si cambio la frecuencia, recreamos el temporizador con el nuevo periodo
        if nueva_frecuencia is not None and nueva_frecuencia != self._frecuencia:
            self._frecuencia = nueva_frecuencia
            self._temporizador.cancel()
            self.destroy_timer(self._temporizador)
            self._temporizador = self.create_timer(
                1.0 / self._frecuencia, self._publicar_lectura
            )
            self.get_logger().info(
                f'Frecuencia de sensor_ambiente_nodo actualizada a {self._frecuencia} Hz'
            )

        return SetParametersResult(successful=True)

    def _publicar_lectura(self) -> None:
        """Genera (o fuerza) la lectura de ambiente y la publica en /ambiente_topic."""
        msg = Ambiente()
        msg.habitacion = self._habitacion

        if self._forzar_valores:
            msg.temperatura = float(self._temp_forzada)
            msg.luminosidad = float(self._lux_forzada)
        else:
            # Simulacion realista con variacion sinusoidal lenta y pequeno ruido
            t = time.monotonic() - self._inicio
            temperatura = 21.5 + 4.0 * math.sin(t * 0.08) + random.uniform(-0.2, 0.2)
            luminosidad = 250.0 + 180.0 * math.cos(t * 0.06) + random.uniform(-8.0, 8.0)
            msg.temperatura = float(round(temperatura, 2))
            msg.luminosidad = float(round(max(0.0, luminosidad), 1))

        self._publicador.publish(msg)
        self.get_logger().debug(
            f'Ambiente publicado [{msg.habitacion}]: '
            f'T={msg.temperatura:.2f} C, L={msg.luminosidad:.1f} lux'
        )


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = SensorAmbienteNodo()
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
