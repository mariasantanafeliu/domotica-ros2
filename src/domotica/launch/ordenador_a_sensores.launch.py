"""Launch file para el Ordenador A: lanza unicamente los 3 nodos sensores."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Lanza sensor_ambiente_nodo, sensor_presencia_nodo y sensor_accesos_nodo."""
    ruta_config = os.path.join(
        get_package_share_directory('domotica'),
        'config',
        'reglas.yaml',
    )

    sensor_ambiente_nodo = Node(
        package='domotica',
        executable='sensor_ambiente_nodo',
        name='sensor_ambiente_nodo',
        parameters=[ruta_config],
        output='screen',
    )

    sensor_presencia_nodo = Node(
        package='domotica',
        executable='sensor_presencia_nodo',
        name='sensor_presencia_nodo',
        parameters=[ruta_config],
        output='screen',
    )

    sensor_accesos_nodo = Node(
        package='domotica',
        executable='sensor_accesos_nodo',
        name='sensor_accesos_nodo',
        parameters=[ruta_config],
        output='screen',
    )

    return LaunchDescription([
        sensor_ambiente_nodo,
        sensor_presencia_nodo,
        sensor_accesos_nodo,
    ])
