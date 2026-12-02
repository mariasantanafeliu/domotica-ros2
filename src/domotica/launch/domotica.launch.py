"""Archivo de lanzamiento principal del sistema de domotica distribuida."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Genera la descripcion de lanzamiento con nodos centrales y sensores opcionales."""
    ruta_config = os.path.join(
        get_package_share_directory('domotica'),
        'config',
        'reglas.yaml',
    )

    arg_simular_sensores = DeclareLaunchArgument(
        'simular_sensores',
        default_value='true',
        description='Lanza los 3 nodos sensores simulados si es true.',
    )

    simular_sensores = LaunchConfiguration('simular_sensores')

    # Nodos centrales (se lanzan siempre)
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

    # Nodos sensores simulados (condicionados por simular_sensores)
    sensor_ambiente_nodo = Node(
        package='domotica',
        executable='sensor_ambiente_nodo',
        name='sensor_ambiente_nodo',
        parameters=[ruta_config],
        condition=IfCondition(simular_sensores),
        output='screen',
    )

    sensor_presencia_nodo = Node(
        package='domotica',
        executable='sensor_presencia_nodo',
        name='sensor_presencia_nodo',
        parameters=[ruta_config],
        condition=IfCondition(simular_sensores),
        output='screen',
    )

    sensor_accesos_nodo = Node(
        package='domotica',
        executable='sensor_accesos_nodo',
        name='sensor_accesos_nodo',
        parameters=[ruta_config],
        condition=IfCondition(simular_sensores),
        output='screen',
    )

    return LaunchDescription([
        arg_simular_sensores,
        agregador_nodo,
        controlador_nodo,
        actuadores_nodo,
        sensor_ambiente_nodo,
        sensor_presencia_nodo,
        sensor_accesos_nodo,
    ])
