"""Nodo actuadores que expone el servicio de control de dispositivos."""

from domotica_interfaces.srv import ControlDispositivo
import rclpy
from rclpy.node import Node

DISPOSITIVOS_VALIDOS = ('luz', 'calefaccion', 'alarma')


class ActuadoresNodo(Node):
    """Mantiene el estado de los actuadores y atiende peticiones en /controlar_dispositivo."""

    def __init__(self) -> None:
        super().__init__('actuadores_nodo')

        # Estado booleano en memoria de cada dispositivo (inicializados a OFF / False)
        self._estados: dict[str, bool] = {
            dispositivo: False for dispositivo in DISPOSITIVOS_VALIDOS
        }

        # Servidor de servicio para encender o apagar dispositivos
        self._srv = self.create_service(
            ControlDispositivo,
            'controlar_dispositivo',
            self._cb_controlar_dispositivo,
        )

        self.get_logger().info(
            'actuadores_nodo iniciado; servicio /controlar_dispositivo disponible '
            f'(estados iniciales: {self._estados}).'
        )

    def _cb_controlar_dispositivo(
        self,
        request: ControlDispositivo.Request,
        response: ControlDispositivo.Response,
    ) -> ControlDispositivo.Response:
        """Valida el dispositivo solicitado, actualiza su estado y responde al cliente."""
        dispositivo = request.dispositivo

        if dispositivo not in DISPOSITIVOS_VALIDOS:
            mensaje_error = f"Error: dispositivo '{dispositivo}' no existe"
            self.get_logger().warn(f'[ACTUADORES] {mensaje_error}')
            response.exito = False
            response.estado = mensaje_error
            return response

        encender = bool(request.encender)
        self._estados[dispositivo] = encender
        estado_txt = 'ON' if encender else 'OFF'

        self.get_logger().info(f'[ACTUADORES] {dispositivo} -> {estado_txt}')
        response.exito = True
        response.estado = f'{dispositivo}: {estado_txt}'
        return response


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = ActuadoresNodo()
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
