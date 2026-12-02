"""Nodo actuadores que expone los servicios de control y consulta de dispositivos."""

from domotica_interfaces.srv import ConsultarEstado, ControlDispositivo
import rclpy
from rclpy.node import Node

DISPOSITIVOS_VALIDOS = ('luz', 'calefaccion', 'alarma')


class ActuadoresNodo(Node):
    """Mantiene el estado de los actuadores y atiende /controlar_dispositivo y /consultar_estado."""

    def __init__(self) -> None:
        super().__init__('actuadores_nodo')

        # Estado booleano en memoria de cada dispositivo (inicializados a OFF / False)
        self._estados: dict[str, bool] = {
            dispositivo: False for dispositivo in DISPOSITIVOS_VALIDOS
        }

        # Servidor de servicio para encender o apagar dispositivos
        self._srv_control = self.create_service(
            ControlDispositivo,
            'controlar_dispositivo',
            self._cb_controlar_dispositivo,
        )

        # Servidor de servicio para consultar el estado actual de uno o todos los dispositivos
        self._srv_consulta = self.create_service(
            ConsultarEstado,
            'consultar_estado',
            self._cb_consultar_estado,
        )

        self.get_logger().info(
            'actuadores_nodo iniciado; servicios /controlar_dispositivo y '
            f'/consultar_estado disponibles (estados iniciales: {self._estados}).'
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

    def _cb_consultar_estado(
        self,
        request: ConsultarEstado.Request,
        response: ConsultarEstado.Response,
    ) -> ConsultarEstado.Response:
        """Devuelve el estado actual de un dispositivo concreto o el resumen de todos."""
        dispositivo = request.dispositivo

        if dispositivo in DISPOSITIVOS_VALIDOS:
            encendido = self._estados[dispositivo]
            response.exito = True
            response.encendido = encendido
            response.estado = f"{dispositivo}: {'ON' if encendido else 'OFF'}"
            return response

        if dispositivo == 'todos':
            response.exito = True
            response.encendido = any(self._estados.values())
            response.estado = ' | '.join(
                f"{d}: {'ON' if self._estados[d] else 'OFF'}"
                for d in DISPOSITIVOS_VALIDOS
            )
            return response

        mensaje_error = f"Error: dispositivo '{dispositivo}' no existe"
        self.get_logger().warn(f'[ACTUADORES] Consulta invalida: {mensaje_error}')
        response.exito = False
        response.encendido = False
        response.estado = mensaje_error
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
