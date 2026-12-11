# Sistema de Domótica Distribuida en ROS 2 (Jazzy)

Sistema distribuido de automatización del hogar implementado en **ROS 2 Jazzy** (Ubuntu 24.04, Python) y dividido en dos paquetes dentro de `src/`:

- **`domotica_interfaces`** (`ament_cmake`): mensajes y servicios personalizados.
- **`domotica`** (`ament_python`): nodos sensores, agregador, controlador inteligente, actuadores, configuración YAML y archivos launch.

---

## Arquitectura del sistema

```mermaid
flowchart LR
    subgraph PC_A["Ordenador A (Sensores)"]
        PS["panel_sensores_nodo (GUI Pygame)"]
        SA["sensor_ambiente_nodo"]
        SP["sensor_presencia_nodo"]
        SX["sensor_accesos_nodo"]
    end

    subgraph PC_B["Ordenador B (Hub inteligente)"]
        AG["agregador_nodo"]
        CT["controlador_nodo"]
        AC["actuadores_nodo"]
        PH["panel_hub_nodo (GUI Pygame)"]
    end

    PS -->|"/ambiente_topic · /presencia_topic · /accesos_topic"| AG
    SA -->|"/ambiente_topic (Ambiente)"| AG
    SP -->|"/presencia_topic (Bool)"| AG
    SX -->|"/accesos_topic (Accesos)"| AG
    AG -->|"/estado_casa_topic (EstadoCasa)"| CT
    AG -->|"/estado_casa_topic"| PH
    CT -->|"/controlar_dispositivo (ControlDispositivo)"| AC
    PH -->|"/consultar_estado (ConsultarEstado)"| AC
    PH -.->|"/controlador_nodo/set_parameters (modo_vacaciones)"| CT
    CLI["Usuario / CLI"] -.->|"/consultar_estado (ConsultarEstado)"| AC
```

---

## Interfaces personalizadas (`domotica_interfaces`)

### Mensajes (`msg/`)

| Mensaje | Campos | Descripción |
| :--- | :--- | :--- |
| `Ambiente.msg` | `string habitacion`<br>`float32 temperatura`<br>`float32 luminosidad` | Lectura ambiental de temperatura (°C) y luminosidad (lux) de una habitación. |
| `Accesos.msg` | `string[] abiertos` | Lista de puertas y ventanas abiertas en ese instante. |
| `EstadoCasa.msg` | `domotica_interfaces/Ambiente ambiente`<br>`bool presencia`<br>`domotica_interfaces/Accesos accesos` | Estado agregado de la vivienda construido por `agregador_nodo` cuando dispone de un dato nuevo de cada sensor. |

### Servicios (`srv/`)

| Servicio | Petición | Respuesta | Descripción |
| :--- | :--- | :--- | :--- |
| `ControlDispositivo.srv` | `string dispositivo` (`"luz"`, `"calefaccion"` o `"alarma"`)<br>`bool encender` | `bool exito`<br>`string estado` | Enciende o apaga un actuador. Devuelve error si el dispositivo no existe. |
| `ConsultarEstado.srv` | `string dispositivo` (`"luz"`, `"calefaccion"`, `"alarma"` o `"todos"`) | `bool exito`<br>`bool encendido`<br>`string estado` | Consulta el estado actual de un dispositivo concreto o un resumen de los tres (`"todos"`). |

---

## Compilación y ejecución en local

```bash
cd ~/domotica_ws
colcon build --symlink-install
source install/setup.bash
```

Para lanzar todo el sistema en un único equipo (incluyendo las dos interfaces gráficas Pygame `panel_sensores_nodo` y `panel_hub_nodo`):

```bash
# Modo recomendado con simulador interactivo en GUI (sin sensores aleatorios pisando valores):
ros2 launch domotica domotica.launch.py simular_sensores:=false

# O con todos los nodos activos (sensores clasicos + ambas ventanas GUI):
ros2 launch domotica domotica.launch.py
```

---

## Interfaces gráficas en Pygame

El sistema incluye dos ventanas independientes y complementarias en Pygame a 30 FPS:

1. **`panel_sensores_nodo` (Ordenador A — Mando de Sensores, `760x620`)**:
   - Cuadrícula 2×2 interactiva para ajustar **Temperatura** (`5.0`–`35.0 °C`), **Luminosidad** (`0`–`500 lux`), **Presencia** (`SÍ`/`NO`) y **Accesos** (`Puerta` y `Ventana`).
   - Botón ancho **→ ENVIAR LECTURA COMPLETA AL AGREGADOR** para forzar un ciclo completo inmediato en `/ambiente_topic`, `/presencia_topic` y `/accesos_topic`.
   - Botón toggle para activar/desactivar la publicación periódica automática (`1.0 Hz`, `0.5 Hz` y `0.2 Hz`).

2. **`panel_hub_nodo` (Ordenador B — Monitor de la Casa Inteligente, `820x660`)**:
   - Tarjetas superiores de **LUZ**, **CALEFACCIÓN** y **ALARMA** actualizadas cada `0.4 s` mediante llamadas asíncronas a `/consultar_estado`.
   - Ilustración vectorial en sección transversal que reacciona en tiempo real: cielo diurno/nocturno, humo animado en chimenea, baliza de alarma, cono de luz interior, hoja de ventana y puerta que se abren físicamente, radiador encendido y sofá con persona leyendo + gatito cuando hay presencia.
   - Banner de ahorro energético, píldora de **Watchdog**, interruptor interactivo de **Modo Vacaciones** (`/controlador_nodo/set_parameters`) y pie con el último `EstadoCasa` y disponibilidad de servicios.

---

## Grabación y reproducción de escenarios con `ros2 bag`

1. **Grabar los tópicos de los sensores** mientras el sistema completo está en marcha (en otra terminal con `source install/setup.bash`):

```bash
ros2 bag record -o escenario_domotica /ambiente_topic /presencia_topic /accesos_topic
```

*(Opcional: mientras grabas, puedes forzar un escenario concreto con parámetros dinámicos en los sensores y detener la grabación con `Ctrl+C`.)*

2. **Reproducir el escenario grabado** desactivando los sensores simulados (`simular_sensores:=false`) para que el núcleo (`agregador_nodo`, `controlador_nodo` y `actuadores_nodo`) reciba exactamente los datos del bag:

```bash
# Terminal 1: arrancar solo el núcleo inteligente
source ~/domotica_ws/install/setup.bash
ros2 launch domotica domotica.launch.py simular_sensores:=false

# Terminal 2: reproducir la grabación
source ~/domotica_ws/install/setup.bash
ros2 bag play escenario_domotica
```

---

## Ejecución distribuida en dos ordenadores (Parte 3)

Ambos equipos deben estar en la misma red local, tener compilado `~/domotica_ws` y compartir el mismo `ROS_DOMAIN_ID` con descubrimiento en subred (`ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET`).

### Ordenador A (Sensores)

```bash
export ROS_DOMAIN_ID=42
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
source ~/domotica_ws/install/setup.bash
# Por defecto abre panel_sensores_nodo (usar_gui:=true) con simular_sensores:=false:
ros2 launch domotica ordenador_a_sensores.launch.py

# Para usar los 3 sensores clasicos sin interfaz grafica:
ros2 launch domotica ordenador_a_sensores.launch.py usar_gui:=false simular_sensores:=true
```

### Ordenador B (Hub inteligente)

```bash
export ROS_DOMAIN_ID=42
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
source ~/domotica_ws/install/setup.bash
# Lanza agregador_nodo, controlador_nodo, actuadores_nodo y panel_hub_nodo (usar_gui:=true):
ros2 launch domotica ordenador_b_hub.launch.py
```

---

## Pruebas de los extras opcionales

### Extra 1 — Watchdog de sensores (`watchdog_timeout`)

Configurado en `config/reglas.yaml` (`watchdog_timeout: 5.0` s por defecto). Si `controlador_nodo` deja de recibir mensajes en `/estado_casa_topic` durante más de `watchdog_timeout` segundos, emite un `WARN`:

```text
[WARN] [controlador_nodo]: [WATCHDOG] Alerta: los sensores no responden desde hace 5.X s
```

Para probarlo rápidamente:

```bash
# 1. Lanzar solo el hub (sin sensores) o detener el Ordenador A tras unos segundos:
ros2 launch domotica domotica.launch.py simular_sensores:=false

# 2. (Opcional) Reducir el timeout en caliente a 3.0 s:
ros2 param set /controlador_nodo watchdog_timeout 3.0

# 3. Al arrancar los sensores (ordenador_a_sensores.launch.py) o reproducir un bag,
#    el controlador registrará: [WATCHDOG] Comunicacion con los sensores recuperada.
```

### Extra 2 — Servicio de consulta `/consultar_estado`

Con el sistema lanzado, consulta un dispositivo concreto, todos a la vez o un dispositivo inexistente:

```bash
# Consultar un dispositivo concreto
ros2 service call /consultar_estado domotica_interfaces/srv/ConsultarEstado "{dispositivo: 'luz'}"

# Consultar el resumen de los tres dispositivos
ros2 service call /consultar_estado domotica_interfaces/srv/ConsultarEstado "{dispositivo: 'todos'}"

# Comprobar manejo de error ante dispositivo inexistente
ros2 service call /consultar_estado domotica_interfaces/srv/ConsultarEstado "{dispositivo: 'persiana'}"
```

### Extra 3 — Modo vacaciones (`modo_vacaciones`)

Al activar `modo_vacaciones` en caliente, `controlador_nodo` fuerza `luz = False`, `calefaccion = False` y `alarma = True` a través de `/controlar_dispositivo`:

```bash
# Activar modo vacaciones
ros2 param set /controlador_nodo modo_vacaciones true

# Verificar el estado en los actuadores (debe mostrar luz: OFF | calefaccion: OFF | alarma: ON)
ros2 service call /consultar_estado domotica_interfaces/srv/ConsultarEstado "{dispositivo: 'todos'}"

# Desactivar modo vacaciones para recuperar las reglas normales
ros2 param set /controlador_nodo modo_vacaciones false
```
