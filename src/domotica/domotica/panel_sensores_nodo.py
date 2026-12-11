"""Interfaz grafica Pygame para el Ordenador A (Mando y Simulador de Sensores)."""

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
    COLOR_PISTA,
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
from domotica_interfaces.msg import Accesos, Ambiente
import pygame
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool


class PanelSensoresNodo(Node):
    """Ventana Pygame interactiva (760x620) que publica lecturas de sensores en ROS 2."""

    ANCHO = 760
    ALTO = 620

    def __init__(self) -> None:
        super().__init__('panel_sensores_nodo')

        # Publicadores de los tres topicos de sensores
        self._pub_ambiente = self.create_publisher(Ambiente, '/ambiente_topic', 10)
        self._pub_presencia = self.create_publisher(Bool, '/presencia_topic', 10)
        self._pub_accesos = self.create_publisher(Accesos, '/accesos_topic', 10)

        # Estado interactivo del panel
        self._temperatura = 18.5
        self._luminosidad = 80.0
        self._presencia = True
        self._puerta_abierta = False
        self._ventana_abierta = False

        # Control de publicacion periodica automatica vs manual
        self._auto_publicar = True
        self._slider_activo: str | None = None
        self._flash_envio_ticks = 0
        self._cerrado = False

        # Inicializacion de Pygame
        pygame.init()
        pygame.display.set_caption(
            'ROS 2 - ORDENADOR A: MANDO DE SENSORES (SIMULADOR)'
        )
        self._pantalla = pygame.display.set_mode((self.ANCHO, self.ALTO))
        self._fuentes = cargar_fuentes()

        # Geometria de controles interactivos
        self._definir_geometria()

        # Temporizadores de publicacion automatica con frecuencias nominales
        self.create_timer(1.0, self._tick_auto_ambiente)
        self.create_timer(2.0, self._tick_auto_presencia)
        self.create_timer(5.0, self._tick_auto_accesos)

        # Bucle de refresco e interaccion a 30 FPS sin while bloqueante
        self.create_timer(1.0 / 30.0, self._tick_ui)

        self.get_logger().info('panel_sensores_nodo (Pygame) iniciado a 30 FPS.')

    def _definir_geometria(self) -> None:
        """Calcula los rectangulos de tarjetas, sliders y botones."""
        # Cuadricula 2x2 de tarjetas
        self._card_temp = pygame.Rect(24, 86, 346, 200)
        self._card_lux = pygame.Rect(390, 86, 346, 200)
        self._card_pres = pygame.Rect(24, 300, 346, 174)
        self._card_acc = pygame.Rect(390, 300, 346, 174)

        # Controles de temperatura
        self._btn_temp_menos = pygame.Rect(self._card_temp.x + 20, self._card_temp.y + 104, 32, 32)
        self._slider_temp = pygame.Rect(self._card_temp.x + 64, self._card_temp.y + 115, 218, 10)
        self._btn_temp_mas = pygame.Rect(self._card_temp.x + 294, self._card_temp.y + 104, 32, 32)
        self._pildora_temp = pygame.Rect(self._card_temp.x + 20, self._card_temp.y + 152, 165, 30)

        # Controles de luminosidad
        self._btn_lux_menos = pygame.Rect(self._card_lux.x + 20, self._card_lux.y + 104, 32, 32)
        self._slider_lux = pygame.Rect(self._card_lux.x + 64, self._card_lux.y + 115, 218, 10)
        self._btn_lux_mas = pygame.Rect(self._card_lux.x + 294, self._card_lux.y + 104, 32, 32)
        self._pildora_lux = pygame.Rect(self._card_lux.x + 20, self._card_lux.y + 152, 200, 30)

        # Control de presencia
        self._btn_presencia = pygame.Rect(self._card_pres.x + 20, self._card_pres.y + 104, 214, 46)
        self._switch_presencia = pygame.Rect(self._btn_presencia.right - 64, self._btn_presencia.y + 10, 52, 26)

        # Controles de accesos (apilados)
        self._btn_puerta = pygame.Rect(self._card_acc.x + 20, self._card_acc.y + 54, 306, 46)
        self._btn_ventana = pygame.Rect(self._card_acc.x + 20, self._card_acc.y + 112, 306, 46)

        # Zona inferior
        self._btn_enviar = pygame.Rect(24, 492, 712, 50)
        self._btn_toggle_auto = pygame.Rect(24, 558, 224, 38)
        self._switch_auto = pygame.Rect(self._btn_toggle_auto.x + 12, self._btn_toggle_auto.y + 7, 46, 24)

    def _publicar_ambiente(self) -> None:
        """Publica la lectura actual de temperatura y luminosidad."""
        msg = Ambiente()
        msg.habitacion = 'salon'
        msg.temperatura = float(round(self._temperatura, 1))
        msg.luminosidad = float(round(self._luminosidad, 0))
        self._pub_ambiente.publish(msg)

    def _publicar_presencia(self) -> None:
        """Publica el estado actual de presencia."""
        msg = Bool()
        msg.data = bool(self._presencia)
        self._pub_presencia.publish(msg)

    def _publicar_accesos(self) -> None:
        """Publica la lista actual de accesos abiertos."""
        msg = Accesos()
        abiertos: list[str] = []
        if self._puerta_abierta:
            abiertos.append('puerta_entrada')
        if self._ventana_abierta:
            abiertos.append('ventana_salon')
        msg.abiertos = abiertos
        self._pub_accesos.publish(msg)

    def _enviar_lectura_completa(self) -> None:
        """Fuerza la publicacion inmediata en los 3 topicos para disparar al agregador."""
        self._publicar_ambiente()
        self._publicar_presencia()
        self._publicar_accesos()
        self._flash_envio_ticks = 10
        self.get_logger().info(
            f'Lectura completa enviada: T={self._temperatura:.1f} C, '
            f'L={self._luminosidad:.0f} lux, presencia={self._presencia}, '
            f'puerta={self._puerta_abierta}, ventana={self._ventana_abierta}'
        )

    def _tick_auto_ambiente(self) -> None:
        if self._auto_publicar and not self._cerrado:
            self._publicar_ambiente()

    def _tick_auto_presencia(self) -> None:
        if self._auto_publicar and not self._cerrado:
            self._publicar_presencia()

    def _tick_auto_accesos(self) -> None:
        if self._auto_publicar and not self._cerrado:
            self._publicar_accesos()

    def _actualizar_slider_desde_x(self, tipo: str, x: int) -> None:
        """Convierte la posicion horizontal del raton en el valor del slider."""
        if tipo == 'temp':
            ratio = (x - self._slider_temp.x) / max(1, self._slider_temp.width)
            ratio = max(0.0, min(1.0, ratio))
            valor = 5.0 + ratio * 30.0
            self._temperatura = round(valor * 2.0) / 2.0
        elif tipo == 'lux':
            ratio = (x - self._slider_lux.x) / max(1, self._slider_lux.width)
            ratio = max(0.0, min(1.0, ratio))
            valor = ratio * 500.0
            self._luminosidad = round(valor / 10.0) * 10.0

    def _procesar_eventos(self) -> None:
        """Gestiona raton y cierre de ventana de Pygame sin bloquear."""
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                self._cerrado = True
                pygame.quit()
                rclpy.try_shutdown()
                return

            if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                pos = evento.pos
                area_temp = self._slider_temp.inflate(14, 22)
                area_lux = self._slider_lux.inflate(14, 22)

                if area_temp.collidepoint(pos):
                    self._slider_activo = 'temp'
                    self._actualizar_slider_desde_x('temp', pos[0])
                elif area_lux.collidepoint(pos):
                    self._slider_activo = 'lux'
                    self._actualizar_slider_desde_x('lux', pos[0])
                elif self._btn_temp_menos.collidepoint(pos):
                    self._temperatura = max(5.0, round((self._temperatura - 0.5) * 2.0) / 2.0)
                elif self._btn_temp_mas.collidepoint(pos):
                    self._temperatura = min(35.0, round((self._temperatura + 0.5) * 2.0) / 2.0)
                elif self._btn_lux_menos.collidepoint(pos):
                    self._luminosidad = max(0.0, self._luminosidad - 10.0)
                elif self._btn_lux_mas.collidepoint(pos):
                    self._luminosidad = min(500.0, self._luminosidad + 10.0)
                elif self._btn_presencia.collidepoint(pos):
                    self._presencia = not self._presencia
                elif self._btn_puerta.collidepoint(pos):
                    self._puerta_abierta = not self._puerta_abierta
                elif self._btn_ventana.collidepoint(pos):
                    self._ventana_abierta = not self._ventana_abierta
                elif self._btn_enviar.collidepoint(pos):
                    self._enviar_lectura_completa()
                elif self._btn_toggle_auto.collidepoint(pos):
                    self._auto_publicar = not self._auto_publicar

            elif evento.type == pygame.MOUSEBUTTONUP and evento.button == 1:
                self._slider_activo = None

            elif evento.type == pygame.MOUSEMOTION and self._slider_activo is not None:
                self._actualizar_slider_desde_x(self._slider_activo, evento.pos[0])

    def _dibujar_boton_circular(self, rect: pygame.Rect, texto: str) -> None:
        """Dibuja los botones circulares - y +."""
        pygame.draw.circle(self._pantalla, COLOR_PISTA, rect.center, rect.width // 2)
        pygame.draw.circle(self._pantalla, COLOR_BORDE, rect.center, rect.width // 2, 1)
        render = self._fuentes['boton'].render(texto, True, COLOR_BLANCO)
        self._pantalla.blit(render, render.get_rect(center=rect.center))

    def _dibujar_slider(
        self,
        rect: pygame.Rect,
        ratio: float,
        color_barra: tuple[int, int, int],
    ) -> None:
        """Dibuja una barra deslizante horizontal con tirador circular."""
        pygame.draw.rect(self._pantalla, COLOR_PISTA, rect, border_radius=5)
        ancho_activo = max(0, int(rect.width * ratio))
        if ancho_activo > 0:
            barra = pygame.Rect(rect.x, rect.y, ancho_activo, rect.height)
            pygame.draw.rect(self._pantalla, color_barra, barra, border_radius=5)
        kx = rect.x + ancho_activo
        pygame.draw.circle(self._pantalla, COLOR_BLANCO, (kx, rect.centery), 9)
        pygame.draw.circle(self._pantalla, color_barra, (kx, rect.centery), 9, 2)

    def _dibujar_icono_persona_casa(self, x: int, y: int, presente: bool) -> None:
        """Dibuja un icono vectorial de una persona junto a una casa."""
        color_casa = COLOR_MENTA if presente else COLOR_GRIS_APAGADO
        color_persona = COLOR_BLANCO if presente else COLOR_SUBTITULO

        # Casita pequena
        pygame.draw.polygon(
            self._pantalla,
            color_casa,
            [(x + 12, y + 18), (x + 32, y + 4), (x + 52, y + 18)],
            2,
        )
        pygame.draw.rect(self._pantalla, color_casa, (x + 16, y + 18, 32, 26), 2, border_radius=3)
        pygame.draw.rect(self._pantalla, color_casa, (x + 28, y + 29, 8, 15))

        # Persona al lado
        px = x + 68
        pygame.draw.circle(self._pantalla, color_persona, (px, y + 14), 6)
        pygame.draw.arc(
            self._pantalla,
            color_persona,
            (px - 9, y + 22, 18, 20),
            0.0,
            3.1416,
            3,
        )
        pygame.draw.line(self._pantalla, color_persona, (px - 5, y + 32), (px - 5, y + 44), 3)
        pygame.draw.line(self._pantalla, color_persona, (px + 5, y + 32), (px + 5, y + 44), 3)

    def _dibujar_tarjeta_temperatura(self) -> None:
        """Renderiza la tarjeta interactiva de temperatura."""
        dibujar_tarjeta(self._pantalla, self._card_temp)
        c = self._card_temp
        titulo = self._fuentes['seccion'].render('TEMPERATURA', True, COLOR_SUBTITULO)
        self._pantalla.blit(titulo, (c.x + 20, c.y + 16))

        if self._temperatura < 19.0:
            estado_txt, color_estado = 'FRÍO (< 19 °C)', COLOR_AZUL_CIELO
        elif self._temperatura <= 24.0:
            estado_txt, color_estado = 'CONFORT (19–24 °C)', COLOR_MENTA
        else:
            estado_txt, color_estado = 'CALOR (> 24 °C)', COLOR_CORAL

        val = self._fuentes['valor'].render(f'{self._temperatura:.1f} °C', True, COLOR_BLANCO)
        self._pantalla.blit(val, (c.x + 20, c.y + 46))

        self._dibujar_boton_circular(self._btn_temp_menos, '-')
        ratio = (self._temperatura - 5.0) / 30.0
        self._dibujar_slider(self._slider_temp, ratio, color_estado)
        self._dibujar_boton_circular(self._btn_temp_mas, '+')

        dibujar_pildora(
            self._pantalla, self._pildora_temp, estado_txt, self._fuentes['pildora'], color_estado
        )

    def _dibujar_tarjeta_luminosidad(self) -> None:
        """Renderiza la tarjeta interactiva de luminosidad."""
        dibujar_tarjeta(self._pantalla, self._card_lux)
        c = self._card_lux
        titulo = self._fuentes['seccion'].render('LUMINOSIDAD', True, COLOR_SUBTITULO)
        self._pantalla.blit(titulo, (c.x + 20, c.y + 16))

        val = self._fuentes['valor'].render(f'{self._luminosidad:.0f} lux', True, COLOR_BLANCO)
        self._pantalla.blit(val, (c.x + 20, c.y + 46))

        self._dibujar_boton_circular(self._btn_lux_menos, '-')
        ratio = self._luminosidad / 500.0
        self._dibujar_slider(self._slider_lux, ratio, COLOR_AMARILLO)
        self._dibujar_boton_circular(self._btn_lux_mas, '+')

        poca_luz = self._luminosidad < 150.0
        estado_txt = 'POCA LUZ (< 150 lux)' if poca_luz else 'LUZ SUFICIENTE'
        color_pildora = COLOR_AMARILLO if poca_luz else COLOR_MENTA
        dibujar_pildora(
            self._pantalla,
            self._pildora_lux,
            estado_txt,
            self._fuentes['pildora'],
            color_pildora,
            margen_izq=22,
        )
        icono_centro = (self._pildora_lux.x + 17, self._pildora_lux.centery)
        if poca_luz:
            fondo_pildora = mezclar_color(color_pildora, COLOR_TARJETA, 0.20)
            dibujar_icono_luna(self._pantalla, icono_centro, 7, COLOR_AMARILLO, fondo_pildora)
        else:
            dibujar_icono_sol(self._pantalla, icono_centro, 5, COLOR_AMARILLO)

    def _dibujar_tarjeta_presencia(self) -> None:
        """Renderiza la tarjeta interactiva de presencia."""
        dibujar_tarjeta(self._pantalla, self._card_pres)
        c = self._card_pres
        titulo = self._fuentes['seccion'].render('PRESENCIA', True, COLOR_SUBTITULO)
        self._pantalla.blit(titulo, (c.x + 20, c.y + 16))

        estado_txt = 'SÍ (En casa)' if self._presencia else 'NO (Casa vacía)'
        color_estado = COLOR_MENTA if self._presencia else COLOR_GRIS_APAGADO
        fondo_btn = mezclar_color(color_estado, COLOR_TARJETA, 0.22)
        borde_btn = color_estado if self._presencia else COLOR_BORDE

        pygame.draw.rect(self._pantalla, fondo_btn, self._btn_presencia, border_radius=12)
        pygame.draw.rect(self._pantalla, borde_btn, self._btn_presencia, 1, border_radius=12)

        txt = self._fuentes['boton'].render(
            estado_txt, True, COLOR_MENTA if self._presencia else COLOR_SUBTITULO
        )
        self._pantalla.blit(txt, (self._btn_presencia.x + 14, self._btn_presencia.y + 14))
        dibujar_interruptor(self._pantalla, self._switch_presencia, self._presencia, COLOR_MENTA)

        self._dibujar_icono_persona_casa(c.x + 246, c.y + 98, self._presencia)

    def _dibujar_tarjeta_accesos(self) -> None:
        """Renderiza la tarjeta interactiva de accesos (puerta y ventana)."""
        dibujar_tarjeta(self._pantalla, self._card_acc)
        c = self._card_acc
        titulo = self._fuentes['seccion'].render('ACCESOS', True, COLOR_SUBTITULO)
        self._pantalla.blit(titulo, (c.x + 20, c.y + 16))

        botones = [
            (self._btn_puerta, 'Puerta', self._puerta_abierta),
            (self._btn_ventana, 'Ventana', self._ventana_abierta),
        ]
        for rect, nombre, abierto in botones:
            if abierto:
                fondo = mezclar_color(COLOR_CORAL, COLOR_TARJETA, 0.26)
                borde = COLOR_CORAL
                color_txt = COLOR_CORAL
                etiqueta = f'{nombre}: ABIERTA'
            else:
                fondo = COLOR_OSCURO_BOTON
                borde = COLOR_BORDE
                color_txt = COLOR_SUBTITULO
                etiqueta = f'{nombre}: CERRADA'

            pygame.draw.rect(self._pantalla, fondo, rect, border_radius=12)
            pygame.draw.rect(self._pantalla, borde, rect, 1, border_radius=12)
            txt = self._fuentes['boton'].render(etiqueta, True, color_txt)
            self._pantalla.blit(txt, (rect.x + 16, rect.y + 14))

            ind_rect = pygame.Rect(rect.right - 22, rect.centery - 5, 10, 10)
            pygame.draw.circle(
                self._pantalla,
                COLOR_CORAL if abierto else COLOR_MENTA,
                ind_rect.center,
                5,
            )

    def _dibujar_zona_inferior(self) -> None:
        """Renderiza el boton de envio inmediato y la barra de publicacion automatica."""
        if self._flash_envio_ticks > 0:
            self._flash_envio_ticks -= 1
            color_btn = mezclar_color(COLOR_BLANCO, COLOR_MENTA, 0.35)
        else:
            color_btn = COLOR_MENTA

        pygame.draw.rect(self._pantalla, color_btn, self._btn_enviar, border_radius=14)
        txt_enviar = self._fuentes['boton'].render(
            '→ ENVIAR LECTURA COMPLETA AL AGREGADOR', True, COLOR_OSCURO_BOTON
        )
        self._pantalla.blit(txt_enviar, txt_enviar.get_rect(center=self._btn_enviar.center))

        # Toggle publicacion automatica
        dibujar_tarjeta(self._pantalla, self._btn_toggle_auto, radio=12)
        dibujar_interruptor(self._pantalla, self._switch_auto, self._auto_publicar, COLOR_MENTA)
        lbl_toggle = self._fuentes['pildora'].render(
            'Auto-publicar', True, COLOR_BLANCO if self._auto_publicar else COLOR_SUBTITULO
        )
        self._pantalla.blit(lbl_toggle, (self._switch_auto.right + 12, self._btn_toggle_auto.y + 11))

        # Indicador de estado y frecuencias
        if self._auto_publicar:
            indicador = '● Publicando...  (Ambiente: 1.0 Hz | Presencia: 0.5 Hz | Accesos: 0.2 Hz)'
            color_ind = COLOR_MENTA
        else:
            indicador = '● Modo manual  (Usa el boton superior para enviar lecturas)'
            color_ind = COLOR_AMARILLO

        txt_ind = self._fuentes['pie'].render(indicador, True, color_ind)
        self._pantalla.blit(txt_ind, (self._btn_toggle_auto.right + 18, self._btn_toggle_auto.y + 11))

    def _tick_ui(self) -> None:
        """Callback de 30 FPS: procesa eventos y redibuja la ventana."""
        if self._cerrado:
            return

        self._procesar_eventos()
        if self._cerrado:
            return

        self._pantalla.fill(COLOR_FONDO)

        # Cabecera
        titulo = self._fuentes['titulo'].render(
            'ORDENADOR A: SIMULACIÓN DE SENSORES', True, COLOR_BLANCO
        )
        subtitulo = self._fuentes['subtitulo'].render(
            'Publicando en ROS 2: /ambiente_topic · /presencia_topic · /accesos_topic',
            True,
            COLOR_SUBTITULO,
        )
        self._pantalla.blit(titulo, (24, 20))
        self._pantalla.blit(subtitulo, (24, 49))

        self._dibujar_tarjeta_temperatura()
        self._dibujar_tarjeta_luminosidad()
        self._dibujar_tarjeta_presencia()
        self._dibujar_tarjeta_accesos()
        self._dibujar_zona_inferior()

        pygame.display.flip()


def main(args=None) -> None:
    rclpy.init(args=args)
    nodo = PanelSensoresNodo()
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
