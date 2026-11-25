"""Nodo agregador que sincroniza las lecturas de los tres sensores en EstadoCasa."""

import threading

from domotica_interfaces.msg import Accesos, Ambiente, EstadoCasa
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool


class AgregadorNodo(Node):
    """Agrupa ambiente, presencia y accesos y publica EstadoCasa solo cuando hay lote completo."""

    def __init__(self) -> None:
        super().__init__('agregador_nodo')

        # Cerrojo para proteger los buffers ante posibles ejecutores multihilo
        self._lock = threading.Lock()

        # Buffers de la ultima lectura recibida de cada sensor (None = sin dato nuevo)
        self._ultimo_ambiente: Ambiente | None = None
        self._ultima_presencia: bool | None = None
        self._ultimos_accesos: Accesos | None = None

        # Suscripciones a los tres topicos de sensores
        self._sub_ambiente = self.create_subscription(
            Ambiente, '/ambiente_topic', self._cb_ambiente, 10
        )
        self._sub_presencia = self.create_subscription(
            Bool, '/presencia_topic', self._cb_presencia, 10
        )
        self._sub_accesos = self.create_subscription(
            Accesos, '/accesos_topic', self._cb_accesos, 10
        )

        # Publicador del estado unificado de la casa
        self._publicador_estado = self.create_publisher(
            EstadoCasa, '/estado_casa_topic', 10
        )

        self.get_logger().info('agregador_nodo iniciado y esperando lecturas de sensores.')

    def _cb_ambiente(self, msg: Ambiente) -> None:
        """Almacena la ultima lectura ambiental (sobrescribiendo la anterior si existia)."""
        with self._lock:
            self._ultimo_ambiente = msg
            self._intentar_publicar()

    def _cb_presencia(self, msg: Bool) -> None:
        """Almacena la ultima lectura de presencia (sobrescribiendo la anterior si existia)."""
        with self._lock:
            self._ultima_presencia = bool(msg.data)
            self._intentar_publicar()

    def _cb_accesos(self, msg: Accesos) -> None:
        """Almacena la ultima lectura de accesos (sobrescribiendo la anterior si existia)."""
        with self._lock:
            self._ultimos_accesos = msg
            self._intentar_publicar()

    def _intentar_publicar(self) -> None:
        """Publica EstadoCasa unicamente si hay al menos un dato nuevo de los 3 sensores."""
        if (
            self._ultimo_ambiente is None
            or self._ultima_presencia is None
            or self._ultimos_accesos is None
        ):
            return

        estado = EstadoCasa()
        estado.ambiente = self._ultimo_ambiente
        estado.presencia = self._ultima_presencia
        estado.accesos = self._ultimos_accesos

        self._publicador_estado.publish(estado)
        self.get_logger().debug(
            f'EstadoCasa publicado: habitacion={estado.ambiente.habitacion}, '
            f'T={estado.ambiente.temperatura:.2f}, L={estado.ambiente.luminosidad:.1f}, '
            f'presencia={estado.presencia}, abiertos={list(estado.accesos.abiertos)}'
        )

        # Limpieza estricta de los tres buffers inmediatamente despues de publicar
        self._ultimo_ambiente = None
        self._ultima_presencia = None
        self._ultimos_accesos = None


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = AgregadorNodo()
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
