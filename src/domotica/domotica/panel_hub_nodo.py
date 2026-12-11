"""Interfaz grafica Pygame para el Ordenador B (Monitor de la Casa Inteligente / Hub)."""

import math
import time

from domotica.ui_estilo import (
    COLOR_AMARILLO,
    COLOR_AZUL_CIELO,
    COLOR_BLANCO,
    COLOR_BORDE,
    COLOR_CORAL,
    COLOR_FONDO,
    COLOR_GRIS_APAGADO,
    COLOR_MENTA,
    COLOR_OSCURO_BOTON,
    COLOR_SUBTITULO,
    COLOR_TARJETA,
    cargar_fuentes,
    dibujar_icono_luna,
    dibujar_icono_sol,
    dibujar_interruptor,
    dibujar_pildora,
    dibujar_tarjeta,
    mezclar_color,
)
from domotica_interfaces.msg import EstadoCasa
from domotica_interfaces.srv import ConsultarEstado, ControlDispositivo
import pygame
from rcl_interfaces.msg import Parameter as RosParameter, ParameterType, ParameterValue
from rcl_interfaces.srv import GetParameters, SetParameters
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class PanelHubNodo(Node):
    """Ventana Pygame (820x660) que monitoriza la vivienda y controla Modo Vacaciones."""

    ANCHO = 820
    ALTO = 660
    WATCHDOG_TIMEOUT = 5.0

    def __init__(self) -> None:
        super().__init__('panel_hub_nodo')

        # Estado recibido del hogar
        self._ultimo_estado: EstadoCasa | None = None
        self._ultimo_estado_ts: float | None = None
        self._inicio_ts = time.monotonic()

        # Estado de actuadores consultado via /consultar_estado
        self._actuadores = {'luz': False, 'calefaccion': False, 'alarma': False}
        self._consulta_en_curso = False

        # Estado de Modo Vacaciones sincronizado con /controlador_nodo
        self._modo_vacaciones = False
        self._set_vac_en_curso = False
        self._get_vac_en_curso = False

        # Animacion y ciclo de vida
        self._tick_anim = 0
        self._cerrado = False

        # Suscripcion al estado agregado
        self.create_subscription(EstadoCasa, '/estado_casa_topic', self._cb_estado_casa, 10)

        # Clientes de servicios ROS 2
        self._cli_consultar = self.create_client(ConsultarEstado, 'consultar_estado')
        self._cli_controlar = self.create_client(ControlDispositivo, 'controlar_dispositivo')
        self._cli_set_params = self.create_client(
            SetParameters, '/controlador_nodo/set_parameters'
        )
        self._cli_get_params = self.create_client(
            GetParameters, '/controlador_nodo/get_parameters'
        )

        # Inicializacion de Pygame
        pygame.init()
        pygame.display.set_caption(
            'ROS 2 - ORDENADOR B: MONITOR DE LA CASA INTELIGENTE (HUB)'
        )
        self._pantalla = pygame.display.set_mode((self.ANCHO, self.ALTO))
        self._fuentes = cargar_fuentes()
        self._definir_geometria()

        # Consulta periodica de actuadores cada 0.4 s y sincronizacion de parametro cada 1.0 s
        self.create_timer(0.4, self._tick_consultar_actuadores)
        self.create_timer(1.0, self._tick_sincronizar_vacaciones)

        # Refresco de la interfaz a 30 FPS sin while bloqueante
        self.create_timer(1.0 / 30.0, self._tick_ui)

        self.get_logger().info('panel_hub_nodo (Pygame) iniciado a 30 FPS.')

    def _definir_geometria(self) -> None:
        """Calcula las regiones de tarjetas, ilustracion, alertas, switch y pie."""
        self._cards_actuadores = {
            'luz': pygame.Rect(24, 74, 248, 76),
            'calefaccion': pygame.Rect(286, 74, 248, 76),
            'alarma': pygame.Rect(548, 74, 248, 76),
        }
        self._card_casa = pygame.Rect(24, 162, 772, 314)
        self._escena_casa = pygame.Rect(34, 192, 752, 274)

        self._banner_ahorro = pygame.Rect(24, 488, 772, 36)
        self._pill_watchdog = pygame.Rect(24, 536, 344, 40)
        self._btn_vacaciones = pygame.Rect(384, 536, 412, 40)
        self._switch_vacaciones = pygame.Rect(
            self._btn_vacaciones.right - 64, self._btn_vacaciones.y + 7, 50, 26
        )
        self._card_pie = pygame.Rect(24, 588, 772, 56)

    def _cb_estado_casa(self, msg: EstadoCasa) -> None:
        """Almacena el ultimo EstadoCasa recibido y su marca temporal."""
        self._ultimo_estado = msg
        self._ultimo_estado_ts = time.monotonic()

    def _tick_consultar_actuadores(self) -> None:
        """Consulta asincronamente /consultar_estado cada 0.4 s."""
        if self._cerrado or self._consulta_en_curso or not self._cli_consultar.service_is_ready():
            return

        self._consulta_en_curso = True
        req = ConsultarEstado.Request()
        req.dispositivo = 'todos'
        future = self._cli_consultar.call_async(req)
        future.add_done_callback(self._cb_respuesta_consultar)

    def _cb_respuesta_consultar(self, future) -> None:
        """Actualiza los estados locales de luz, calefaccion y alarma."""
        self._consulta_en_curso = False
        try:
            res = future.result()
        except Exception:
            return

        if not res.exito:
            return

        for fragmento in res.estado.split('|'):
            partes = [p.strip() for p in fragmento.split(':')]
            if len(partes) == 2 and partes[0] in self._actuadores:
                self._actuadores[partes[0]] = partes[1].upper() == 'ON'

    def _tick_sincronizar_vacaciones(self) -> None:
        """Sincroniza modo_vacaciones desde /controlador_nodo si no hay cambio en vuelo."""
        if (
            self._cerrado
            or self._set_vac_en_curso
            or self._get_vac_en_curso
            or not self._cli_get_params.service_is_ready()
        ):
            return

        self._get_vac_en_curso = True
        req = GetParameters.Request()
        req.names = ['modo_vacaciones']
        future = self._cli_get_params.call_async(req)
        future.add_done_callback(self._cb_respuesta_get_vacaciones)

    def _cb_respuesta_get_vacaciones(self, future) -> None:
        self._get_vac_en_curso = False
        try:
            res = future.result()
        except Exception:
            return
        if res.values:
            self._modo_vacaciones = bool(res.values[0].bool_value)

    def _alternar_modo_vacaciones(self) -> None:
        """Envia de forma asincrona el cambio de modo_vacaciones a /controlador_nodo."""
        if self._set_vac_en_curso or not self._cli_set_params.service_is_ready():
            self.get_logger().warn('Servicio /controlador_nodo/set_parameters no disponible.')
            return

        nuevo_valor = not self._modo_vacaciones
        self._set_vac_en_curso = True

        req = SetParameters.Request()
        req.parameters = [
            RosParameter(
                name='modo_vacaciones',
                value=ParameterValue(
                    type=ParameterType.PARAMETER_BOOL,
                    bool_value=nuevo_valor,
                ),
            )
        ]
        future = self._cli_set_params.call_async(req)
        future.add_done_callback(
            lambda fut, val=nuevo_valor: self._cb_respuesta_set_vacaciones(fut, val)
        )

    def _cb_respuesta_set_vacaciones(self, future, valor_solicitado: bool) -> None:
        self._set_vac_en_curso = False
        try:
            res = future.result()
        except Exception as exc:
            self.get_logger().error(f'Error cambiando modo_vacaciones: {exc}')
            return

        if res.results and res.results[0].successful:
            self._modo_vacaciones = valor_solicitado
            self.get_logger().info(f'Modo Vacaciones -> {self._modo_vacaciones}')

    def _procesar_eventos(self) -> None:
        """Gestiona clics y cierre de ventana Pygame."""
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                self._cerrado = True
                pygame.quit()
                rclpy.try_shutdown()
                return

            if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                if self._btn_vacaciones.collidepoint(evento.pos):
                    self._alternar_modo_vacaciones()

    def _dibujar_icono_actuador(
        self,
        dispositivo: str,
        centro: tuple[int, int],
        encendido: bool,
        color_acento: tuple[int, int, int],
    ) -> None:
        """Dibuja los iconos vectoriales activos/apagados de luz, calefaccion y alarma."""
        cx, cy = centro
        color = color_acento if encendido else COLOR_GRIS_APAGADO

        if dispositivo == 'luz':
            pygame.draw.circle(self._pantalla, color, (cx, cy - 3), 9, 0 if encendido else 2)
            pygame.draw.rect(self._pantalla, color, (cx - 4, cy + 6, 8, 5), border_radius=2)
            if encendido:
                for ang_deg in range(0, 360, 45):
                    rad = math.radians(ang_deg)
                    x1 = cx + int(math.cos(rad) * 12)
                    y1 = (cy - 3) + int(math.sin(rad) * 12)
                    x2 = cx + int(math.cos(rad) * 16)
                    y2 = (cy - 3) + int(math.sin(rad) * 16)
                    pygame.draw.line(self._pantalla, COLOR_AMARILLO, (x1, y1), (x2, y2), 2)

        elif dispositivo == 'calefaccion':
            for dx in (-8, 0, 8):
                pygame.draw.rect(self._pantalla, color, (cx + dx - 2, cy - 2, 4, 14), border_radius=2)
            if encendido:
                fase = (self._tick_anim // 6) % 4
                for dx in (-7, 0, 7):
                    y_base = cy - 6 - fase
                    pygame.draw.line(
                        self._pantalla, COLOR_CORAL, (cx + dx, y_base), (cx + dx + 2, y_base - 5), 2
                    )

        elif dispositivo == 'alarma':
            pygame.draw.arc(self._pantalla, color, (cx - 9, cy - 9, 18, 20), 0.0, math.pi, 3)
            pygame.draw.line(self._pantalla, color, (cx - 11, cy + 5), (cx + 11, cy + 5), 3)
            pygame.draw.circle(self._pantalla, color, (cx, cy + 8), 3)
            if encendido and (self._tick_anim // 8) % 2 == 0:
                pygame.draw.arc(self._pantalla, COLOR_CORAL, (cx - 15, cy - 11, 10, 14), 2.2, 4.0, 2)
                pygame.draw.arc(self._pantalla, COLOR_CORAL, (cx + 5, cy - 11, 10, 14), -0.9, 0.9, 2)

    def _dibujar_fila_actuadores(self) -> None:
        """Renderiza las tres tarjetas superiores (LUZ, CALEFACCION, ALARMA)."""
        config = [
            ('luz', 'LUZ', COLOR_AMARILLO),
            ('calefaccion', 'CALEFACCIÓN', COLOR_CORAL),
            ('alarma', 'ALARMA', COLOR_CORAL),
        ]
        for clave, titulo_txt, color_on in config:
            rect = self._cards_actuadores[clave]
            encendido = self._actuadores[clave]
            borde = mezclar_color(color_on, COLOR_BORDE, 0.7) if encendido else COLOR_BORDE
            dibujar_tarjeta(self._pantalla, rect, color_borde=borde)

            self._dibujar_icono_actuador(clave, (rect.x + 32, rect.centery + 2), encendido, color_on)

            lbl = self._fuentes['seccion'].render(titulo_txt, True, COLOR_SUBTITULO)
            self._pantalla.blit(lbl, (rect.x + 62, rect.y + 15))

            pill_rect = pygame.Rect(rect.x + 62, rect.y + 37, 74, 26)
            if encendido:
                dibujar_pildora(
                    self._pantalla,
                    pill_rect,
                    'ON',
                    self._fuentes['pildora'],
                    color_on,
                    texto_oscuro=True,
                    relleno_solido=True,
                )
            else:
                dibujar_pildora(
                    self._pantalla,
                    pill_rect,
                    'OFF',
                    self._fuentes['pildora'],
                    COLOR_GRIS_APAGADO,
                )

    def _dibujar_ilustracion_casa(self) -> None:
        """Dibuja la casita vectorial en seccion transversal reactiva al estado."""
        dibujar_tarjeta(self._pantalla, self._card_casa)
        lbl = self._fuentes['seccion'].render('ILUSTRACIÓN DE LA CASA', True, COLOR_SUBTITULO)
        self._pantalla.blit(lbl, (self._card_casa.x + 18, self._card_casa.y + 10))

        esc = self._escena_casa
        luz_on = self._actuadores['luz']
        calef_on = self._actuadores['calefaccion']
        alarma_on = self._actuadores['alarma']

        if self._ultimo_estado is not None:
            lux = float(self._ultimo_estado.ambiente.luminosidad)
            presencia = bool(self._ultimo_estado.presencia)
            abiertos = list(self._ultimo_estado.accesos.abiertos)
        else:
            lux = 300.0
            presencia = False
            abiertos = []

        ventana_abierta = any('ventana' in a.lower() for a in abiertos)
        puerta_abierta = any('puerta' in a.lower() for a in abiertos)
        es_noche = lux < 150.0

        # 1. Cielo exterior (noche estrellada o cielo diurno)
        color_cielo = (19, 25, 48) if es_noche else (54, 108, 168)
        pygame.draw.rect(self._pantalla, color_cielo, esc, border_radius=12)

        # Suelo/cesped exterior
        suelo_rect = pygame.Rect(esc.x, esc.bottom - 28, esc.width, 28)
        color_suelo = (28, 62, 54) if es_noche else (52, 118, 86)
        pygame.draw.rect(self._pantalla, color_suelo, suelo_rect, border_bottom_left_radius=12, border_bottom_right_radius=12)

        if es_noche:
            estrellas = [
                (esc.x + 54, esc.y + 34), (esc.x + 110, esc.y + 62),
                (esc.x + 165, esc.y + 28), (esc.x + 620, esc.y + 40),
                (esc.x + 695, esc.y + 70), (esc.x + 660, esc.y + 26),
            ]
            for idx, (sx, sy) in enumerate(estrellas):
                brillo = 255 if (self._tick_anim // 12 + idx) % 3 != 0 else 150
                pygame.draw.circle(self._pantalla, (brillo, brillo, 220), (sx, sy), 2)
            dibujar_icono_luna(self._pantalla, (esc.x + 76, esc.y + 54), 16, COLOR_AMARILLO, color_cielo)
        else:
            dibujar_icono_sol(self._pantalla, (esc.x + 76, esc.y + 54), 15, COLOR_AMARILLO)

        # Geometria de la casa centrada en esc
        casa_x = esc.centerx - 190
        casa_w = 380
        pared_top = esc.y + 88
        pared_bot = esc.bottom - 28
        pared_h = pared_bot - pared_top
        cumbrera_y = esc.y + 24

        # 2. Chimenea y volutas de humo animadas (si calefaccion ON)
        chim_rect = pygame.Rect(casa_x + 272, cumbrera_y + 12, 34, 52)
        pygame.draw.rect(self._pantalla, (124, 72, 76), chim_rect, border_radius=3)
        if calef_on:
            for i in range(4):
                progreso = ((self._tick_anim * 0.6 + i * 16) % 64) / 64.0
                hx = chim_rect.centerx + int(math.sin(progreso * 5.0 + i) * 10 + progreso * 14)
                hy = chim_rect.y - 6 - int(progreso * 34)
                radio = int(5 + progreso * 7)
                pygame.draw.circle(self._pantalla, (195, 205, 225), (hx, hy), radio)

        # 3. Paredes exteriores e interior de la casa
        interior_rect = pygame.Rect(casa_x, pared_top, casa_w, pared_h)
        color_interior = (56, 52, 46) if luz_on else (30, 34, 48)
        pygame.draw.rect(self._pantalla, color_interior, interior_rect)

        # Suelo interior de madera
        pygame.draw.rect(self._pantalla, (108, 78, 56), (casa_x, pared_bot - 12, casa_w, 12))

        # Cono de luz calida desde la lampara colgante cuando luz ON
        lampara_x = esc.centerx
        lampara_y = pared_top + 22
        if luz_on:
            cono_surf = pygame.Surface((esc.width, esc.height), pygame.SRCALPHA)
            rel_x = lampara_x - esc.x
            rel_y = lampara_y - esc.y
            rel_bot = pared_bot - 12 - esc.y
            pygame.draw.polygon(
                cono_surf,
                (255, 214, 110, 82),
                [(rel_x - 10, rel_y), (rel_x + 10, rel_y), (rel_x + 150, rel_bot), (rel_x - 150, rel_bot)],
            )
            self._pantalla.blit(cono_surf, esc.topleft)

        # Lampara colgante
        pygame.draw.line(self._pantalla, COLOR_SUBTITULO, (lampara_x, pared_top), (lampara_x, lampara_y - 6), 2)
        pygame.draw.polygon(
            self._pantalla,
            COLOR_AMARILLO if luz_on else COLOR_GRIS_APAGADO,
            [(lampara_x - 18, lampara_y + 4), (lampara_x + 18, lampara_y + 4), (lampara_x + 10, lampara_y - 8), (lampara_x - 10, lampara_y - 8)],
        )
        pygame.draw.circle(
            self._pantalla,
            (255, 244, 180) if luz_on else COLOR_GRIS_APAGADO,
            (lampara_x, lampara_y + 6),
            6,
        )

        # Contorno de paredes
        pygame.draw.rect(self._pantalla, COLOR_BORDE, interior_rect, 3)

        # Tejado triangular
        tejado_pts = [
            (casa_x - 22, pared_top + 2),
            (esc.centerx, cumbrera_y),
            (casa_x + casa_w + 22, pared_top + 2),
        ]
        pygame.draw.polygon(self._pantalla, (148, 76, 82), tejado_pts)
        pygame.draw.polygon(self._pantalla, COLOR_BORDE, tejado_pts, 2)

        # Baliza de alarma en la cumbrera del tejado
        baliza_rect = pygame.Rect(esc.centerx - 9, cumbrera_y - 14, 18, 14)
        if alarma_on and (self._tick_anim // 8) % 2 == 0:
            pygame.draw.circle(self._pantalla, (255, 123, 107), (esc.centerx, cumbrera_y - 8), 16)
            color_baliza = (255, 210, 200)
        else:
            color_baliza = COLOR_CORAL if alarma_on else COLOR_GRIS_APAGADO
        pygame.draw.rect(self._pantalla, color_baliza, baliza_rect, border_top_left_radius=7, border_top_right_radius=7)

        # 4. Ventana izquierda (con hoja batiente si "ventana" esta abierta)
        vent_rect = pygame.Rect(casa_x + 28, pared_top + 28, 64, 56)
        pygame.draw.rect(self._pantalla, color_cielo, vent_rect)
        pygame.draw.rect(self._pantalla, COLOR_AZUL_CIELO, vent_rect, 2)
        if ventana_abierta:
            # Hoja abierta hacia fuera/arriba mostrando hueco abierto en coral
            pygame.draw.rect(self._pantalla, COLOR_CORAL, vent_rect, 2)
            hoja_pts = [
                (vent_rect.x, vent_rect.y),
                (vent_rect.x - 22, vent_rect.y + 8),
                (vent_rect.x - 22, vent_rect.bottom + 6),
                (vent_rect.x, vent_rect.bottom),
            ]
            pygame.draw.polygon(self._pantalla, (164, 214, 250), hoja_pts)
            pygame.draw.polygon(self._pantalla, COLOR_CORAL, hoja_pts, 2)
        else:
            pygame.draw.line(self._pantalla, COLOR_AZUL_CIELO, (vent_rect.centerx, vent_rect.y), (vent_rect.centerx, vent_rect.bottom), 2)
            pygame.draw.line(self._pantalla, COLOR_AZUL_CIELO, (vent_rect.x, vent_rect.centery), (vent_rect.right, vent_rect.centery), 2)

        # 5. Radiador bajo la ventana
        rad_rect = pygame.Rect(casa_x + 28, pared_bot - 42, 64, 26)
        color_rad = COLOR_CORAL if calef_on else COLOR_GRIS_APAGADO
        pygame.draw.rect(self._pantalla, COLOR_TARJETA, rad_rect, border_radius=4)
        for rx in range(rad_rect.x + 6, rad_rect.right - 4, 10):
            pygame.draw.rect(self._pantalla, color_rad, (rx, rad_rect.y + 4, 5, rad_rect.height - 8), border_radius=2)
        if calef_on:
            fase = (self._tick_anim // 5) % 8
            for rx in (rad_rect.x + 14, rad_rect.centerx, rad_rect.right - 14):
                y0 = rad_rect.y - 3 - fase
                pygame.draw.line(self._pantalla, COLOR_AMARILLO, (rx, y0), (rx + 3, y0 - 7), 2)

        # 6. Sofa central + persona leyendo y gatito (si presencia == True)
        sofa_x = esc.centerx - 52
        sofa_y = pared_bot - 44
        pygame.draw.rect(self._pantalla, (74, 92, 134), (sofa_x, sofa_y + 10, 104, 22), border_radius=6)
        pygame.draw.rect(self._pantalla, (62, 78, 116), (sofa_x + 4, sofa_y - 6, 96, 20), border_radius=5)
        pygame.draw.rect(self._pantalla, (88, 108, 152), (sofa_x - 4, sofa_y + 6, 12, 26), border_radius=4)
        pygame.draw.rect(self._pantalla, (88, 108, 152), (sofa_x + 96, sofa_y + 6, 12, 26), border_radius=4)

        if presencia:
            # Persona sentada leyendo un libro
            px = sofa_x + 34
            pygame.draw.circle(self._pantalla, (245, 212, 184), (px, sofa_y - 12), 9)
            pygame.draw.rect(self._pantalla, COLOR_MENTA, (px - 10, sofa_y - 2, 20, 20), border_radius=5)
            # Libro abierto
            pygame.draw.polygon(
                self._pantalla,
                COLOR_BLANCO,
                [(px + 4, sofa_y + 4), (px + 18, sofa_y), (px + 18, sofa_y + 12), (px + 4, sofa_y + 14)],
            )
            # Gatito junto a la persona
            gx = sofa_x + 76
            gy = sofa_y + 10
            pygame.draw.ellipse(self._pantalla, COLOR_AMARILLO, (gx - 9, gy - 4, 18, 12))
            pygame.draw.circle(self._pantalla, COLOR_AMARILLO, (gx + 6, gy - 6), 6)
            pygame.draw.polygon(self._pantalla, COLOR_AMARILLO, [(gx + 2, gy - 11), (gx + 4, gy - 17), (gx + 7, gy - 11)])
            pygame.draw.polygon(self._pantalla, COLOR_AMARILLO, [(gx + 7, gy - 11), (gx + 10, gy - 17), (gx + 11, gy - 10)])
            pygame.draw.arc(self._pantalla, COLOR_AMARILLO, (gx - 18, gy - 8, 12, 14), 1.5, 4.2, 2)

        # 7. Puerta a la derecha (se abre fisicamente si "puerta" esta abierta)
        puerta_rect = pygame.Rect(casa_x + casa_w - 72, pared_bot - 88, 46, 76)
        if puerta_abierta:
            pygame.draw.rect(self._pantalla, color_cielo, puerta_rect)
            pygame.draw.rect(self._pantalla, COLOR_CORAL, puerta_rect, 2)
            hoja_p = [
                (puerta_rect.right, puerta_rect.y),
                (puerta_rect.right + 28, puerta_rect.y + 10),
                (puerta_rect.right + 28, puerta_rect.bottom + 8),
                (puerta_rect.right, puerta_rect.bottom),
            ]
            pygame.draw.polygon(self._pantalla, (148, 102, 74), hoja_p)
            pygame.draw.polygon(self._pantalla, COLOR_CORAL, hoja_p, 2)
        else:
            pygame.draw.rect(self._pantalla, (132, 92, 66), puerta_rect, border_top_left_radius=3, border_top_right_radius=3)
            pygame.draw.rect(self._pantalla, COLOR_BORDE, puerta_rect, 2)
            pygame.draw.circle(self._pantalla, COLOR_AMARILLO, (puerta_rect.x + 10, puerta_rect.centery), 3)

    def _dibujar_alertas_y_controles(self) -> None:
        """Renderiza el banner de ahorro, el watchdog y el switch de Modo Vacaciones."""
        calef_on = self._actuadores['calefaccion']
        abiertos = list(self._ultimo_estado.accesos.abiertos) if self._ultimo_estado else []

        # Banner de ahorro energetico
        desperdicio = calef_on and len(abiertos) > 0
        if desperdicio:
            color_banner = COLOR_AMARILLO
            texto_banner = '⚠ AVISO DE AHORRO: ¡Calefacción encendida con ventana abierta!'
        else:
            color_banner = COLOR_MENTA
            texto_banner = '✓ Eficiencia energética correcta'

        fondo_ban = mezclar_color(color_banner, COLOR_TARJETA, 0.22)
        borde_ban = mezclar_color(color_banner, COLOR_TARJETA, 0.70)
        dibujar_tarjeta(self._pantalla, self._banner_ahorro, fondo_ban, borde_ban, radio=10)
        txt_ban = self._fuentes['boton'].render(texto_banner, True, color_banner)
        self._pantalla.blit(txt_ban, txt_ban.get_rect(center=self._banner_ahorro.center))

        # Pildora Watchdog
        ref_ts = self._ultimo_estado_ts if self._ultimo_estado_ts is not None else self._inicio_ts
        watchdog_ok = (self._ultimo_estado_ts is not None) and (
            (time.monotonic() - ref_ts) <= self.WATCHDOG_TIMEOUT
        )
        if watchdog_ok:
            dibujar_pildora(
                self._pantalla,
                self._pill_watchdog,
                '✓ Watchdog: Sensores activos',
                self._fuentes['pildora'],
                COLOR_MENTA,
            )
        else:
            dibujar_pildora(
                self._pantalla,
                self._pill_watchdog,
                '⚠ Watchdog: Sin señal de sensores',
                self._fuentes['pildora'],
                COLOR_CORAL,
            )

        # Interruptor Modo Vacaciones
        color_vac = COLOR_CORAL if self._modo_vacaciones else COLOR_BORDE
        fondo_vac = mezclar_color(COLOR_CORAL, COLOR_TARJETA, 0.18) if self._modo_vacaciones else COLOR_TARJETA
        dibujar_tarjeta(self._pantalla, self._btn_vacaciones, fondo_vac, color_vac, radio=12)
        estado_vac = 'ACTIVADO' if self._modo_vacaciones else 'DESACTIVADO'
        txt_vac = self._fuentes['pildora'].render(
            f'Modo Vacaciones: {estado_vac}',
            True,
            COLOR_CORAL if self._modo_vacaciones else COLOR_BLANCO,
        )
        self._pantalla.blit(txt_vac, (self._btn_vacaciones.x + 16, self._btn_vacaciones.y + 12))
        dibujar_interruptor(self._pantalla, self._switch_vacaciones, self._modo_vacaciones, COLOR_CORAL)

    def _dibujar_pie(self) -> None:
        """Renderiza el ultimo EstadoCasa recibido y la disponibilidad de servicios."""
        dibujar_tarjeta(self._pantalla, self._card_pie, color_fondo=COLOR_OSCURO_BOTON, radio=12)

        if self._ultimo_estado is not None:
            m = self._ultimo_estado
            pres_txt = 'Sí' if m.presencia else 'No'
            abiertos_txt = str(list(m.accesos.abiertos))
            linea1 = (
                f'Último EstadoCasa: Temp {m.ambiente.temperatura:.1f} °C | '
                f'Luz {m.ambiente.luminosidad:.0f} lux | Presencia: {pres_txt} | '
                f'Accesos: {abiertos_txt}'
            )
        else:
            linea1 = 'Último EstadoCasa: Esperando lecturas de /estado_casa_topic...'

        ok_ctrl = 'OK' if self._cli_controlar.service_is_ready() else 'NO DISP.'
        ok_cons = 'OK' if self._cli_consultar.service_is_ready() else 'NO DISP.'
        linea2 = f'Servicios: /controlar_dispositivo [{ok_ctrl}] · /consultar_estado [{ok_cons}]'

        t1 = self._fuentes['pie'].render(linea1, True, COLOR_BLANCO)
        t2 = self._fuentes['pie'].render(linea2, True, COLOR_MENTA if ok_ctrl == 'OK' and ok_cons == 'OK' else COLOR_SUBTITULO)
        self._pantalla.blit(t1, (self._card_pie.x + 14, self._card_pie.y + 9))
        self._pantalla.blit(t2, (self._card_pie.x + 14, self._card_pie.y + 30))

    def _tick_ui(self) -> None:
        """Callback de 30 FPS: procesa eventos y redibuja el monitor del hub."""
        if self._cerrado:
            return

        self._procesar_eventos()
        if self._cerrado:
            return

        self._tick_anim += 1
        self._pantalla.fill(COLOR_FONDO)

        titulo = self._fuentes['titulo'].render(
            'ORDENADOR B: MONITOR DE LA CASA INTELIGENTE', True, COLOR_BLANCO
        )
        subtitulo = self._fuentes['subtitulo'].render(
            'ROS 2: agregador_nodo · controlador_nodo · actuadores_nodo',
            True,
            COLOR_SUBTITULO,
        )
        self._pantalla.blit(titulo, (24, 16))
        self._pantalla.blit(subtitulo, (24, 44))

        self._dibujar_fila_actuadores()
        self._dibujar_ilustracion_casa()
        self._dibujar_alertas_y_controles()
        self._dibujar_pie()

        pygame.display.flip()


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = PanelHubNodo()
    try:
        rclpy.spin(nodo)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        pygame.quit()
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
