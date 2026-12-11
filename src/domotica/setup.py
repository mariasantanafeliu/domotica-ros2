from glob import glob
import os
from setuptools import find_packages, setup

package_name = 'domotica'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='maria2',
    maintainer_email='maria2@todo.todo',
    description='Sistema distribuido de domotica en ROS 2 (sensores, agregador y controlador).',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'sensor_ambiente_nodo = domotica.sensor_ambiente_nodo:main',
            'sensor_presencia_nodo = domotica.sensor_presencia_nodo:main',
            'sensor_accesos_nodo = domotica.sensor_accesos_nodo:main',
            'agregador_nodo = domotica.agregador_nodo:main',
            'controlador_nodo = domotica.controlador_nodo:main',
            'actuadores_nodo = domotica.actuadores_nodo:main',
            'panel_sensores_nodo = domotica.panel_sensores_nodo:main',
            'panel_hub_nodo = domotica.panel_hub_nodo:main',
        ],
    },
)
