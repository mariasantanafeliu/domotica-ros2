"""Launch file para el Ordenador B (Hub): carga reglas.yaml y lanza el nucleo inteligente."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Lanza agregador_nodo, controlador_nodo y actuadores_nodo con reglas.yaml."""
    ruta_config = os.path.join(
        get_package_share_directory('domotica'),
        'config',
        'reglas.yaml',
    )

    agregador_nodo = Node(
        package='domotica',
        executable='agregador_nodo',
        name='agregador_nodo',
        output='screen',
    )

    controlador_nodo = Node(
        package='domotica',
        executable='controlador_nodo',
        name='controlador_nodo',
        parameters=[ruta_config],
        output='screen',
    )

    actuadores_nodo = Node(
        package='domotica',
        executable='actuadores_nodo',
        name='actuadores_nodo',
        output='screen',
    )

    return LaunchDescription([
        agregador_nodo,
        controlador_nodo,
        actuadores_nodo,
    ])
