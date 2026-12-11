"""Launch file para el Ordenador A: GUI de sensores y/o sensores simulados."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Lanza panel_sensores_nodo (usar_gui) y opcionalmente los 3 sensores clasicos."""
    ruta_config = os.path.join(
        get_package_share_directory('domotica'),
        'config',
        'reglas.yaml',
    )

    arg_usar_gui = DeclareLaunchArgument(
        'usar_gui',
        default_value='true',
        description='Lanza la interfaz Pygame panel_sensores_nodo si es true.',
    )
    arg_simular_sensores = DeclareLaunchArgument(
        'simular_sensores',
        default_value='false',
        description='Lanza los 3 nodos sensores clasicos si es true.',
    )

    usar_gui = LaunchConfiguration('usar_gui')
    simular_sensores = LaunchConfiguration('simular_sensores')

    panel_sensores_nodo = Node(
        package='domotica',
        executable='panel_sensores_nodo',
        name='panel_sensores_nodo',
        condition=IfCondition(usar_gui),
        output='screen',
    )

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
        arg_usar_gui,
        arg_simular_sensores,
        panel_sensores_nodo,
        sensor_ambiente_nodo,
        sensor_presencia_nodo,
        sensor_accesos_nodo,
    ])
