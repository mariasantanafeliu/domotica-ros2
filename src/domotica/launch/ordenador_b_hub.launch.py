"""Launch file para el Ordenador B (Hub): nucleo inteligente y GUI de monitorizacion."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Lanza agregador, controlador, actuadores y opcionalmente panel_hub_nodo."""
    ruta_config = os.path.join(
        get_package_share_directory('domotica'),
        'config',
        'reglas.yaml',
    )

    arg_usar_gui = DeclareLaunchArgument(
        'usar_gui',
        default_value='true',
        description='Lanza la interfaz Pygame panel_hub_nodo si es true.',
    )

    usar_gui = LaunchConfiguration('usar_gui')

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

    panel_hub_nodo = Node(
        package='domotica',
        executable='panel_hub_nodo',
        name='panel_hub_nodo',
        condition=IfCondition(usar_gui),
        output='screen',
    )

    return LaunchDescription([
        arg_usar_gui,
        agregador_nodo,
        controlador_nodo,
        actuadores_nodo,
        panel_hub_nodo,
    ])
