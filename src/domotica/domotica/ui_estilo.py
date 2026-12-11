"""Estilos, paleta de colores y utilidades graficas compartidas para Pygame."""

import math
import pygame

# Paleta de colores comun (tema oscuro azul pizarra con acentos pastel)
COLOR_FONDO = (24, 27, 38)          # #181B26
COLOR_TARJETA = (37, 42, 60)        # #252A3C
COLOR_BORDE = (52, 59, 82)          # #343B52
COLOR_BLANCO = (244, 246, 250)      # #F4F6FA
COLOR_SUBTITULO = (154, 163, 188)   # #9AA3BC
COLOR_PISTA = (54, 62, 88)

COLOR_MENTA = (126, 224, 181)       # #7EE0B5
COLOR_AMARILLO = (255, 209, 102)    # #FFD166
COLOR_CORAL = (255, 123, 107)       # #FF7B6B
COLOR_AZUL_CIELO = (124, 198, 254)  # #7CC6FE
COLOR_GRIS_APAGADO = (88, 96, 122)
COLOR_OSCURO_BOTON = (28, 32, 46)


def cargar_fuentes() -> dict[str, pygame.font.Font]:
    """Carga las fuentes dejavusans en distintos tamanos y pesos."""
    return {
        'titulo': pygame.font.SysFont('dejavusans', 21, bold=True),
        'subtitulo': pygame.font.SysFont('dejavusans', 13, bold=False),
        'seccion': pygame.font.SysFont('dejavusans', 13, bold=True),
        'valor': pygame.font.SysFont('dejavusans', 30, bold=True),
        'boton': pygame.font.SysFont('dejavusans', 14, bold=True),
        'pildora': pygame.font.SysFont('dejavusans', 12, bold=True),
        'pie': pygame.font.SysFont('dejavusans', 12, bold=False),
    }


def mezclar_color(
    color_base: tuple[int, int, int],
    color_fondo: tuple[int, int, int],
    factor: float,
) -> tuple[int, int, int]:
    """Mezcla dos colores RGB segun un factor en [0.0, 1.0]."""
    return tuple(
        int(color_base[i] * factor + color_fondo[i] * (1.0 - factor))
        for i in range(3)
    )


def dibujar_tarjeta(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    color_fondo: tuple[int, int, int] = COLOR_TARJETA,
    color_borde: tuple[int, int, int] = COLOR_BORDE,
    radio: int = 14,
) -> None:
    """Dibuja una tarjeta redondeada con borde sutil."""
    pygame.draw.rect(superficie, color_fondo, rect, border_radius=radio)
    pygame.draw.rect(superficie, color_borde, rect, width=1, border_radius=radio)


def dibujar_pildora(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    texto: str,
    fuente: pygame.font.Font,
    color_acento: tuple[int, int, int],
    texto_oscuro: bool = False,
    relleno_solido: bool = False,
    margen_izq: int = 0,
) -> None:
    """Dibuja una pildora de estado con fondo tintado o solido y texto centrado."""
    if relleno_solido:
        fondo = color_acento
        borde = color_acento
        color_txt = COLOR_OSCURO_BOTON if texto_oscuro else COLOR_BLANCO
    else:
        fondo = mezclar_color(color_acento, COLOR_TARJETA, 0.20)
        borde = mezclar_color(color_acento, COLOR_TARJETA, 0.65)
        color_txt = color_acento

    pygame.draw.rect(superficie, fondo, rect, border_radius=rect.height // 2)
    pygame.draw.rect(superficie, borde, rect, width=1, border_radius=rect.height // 2)

    render = fuente.render(texto, True, color_txt)
    cx = rect.x + margen_izq + (rect.width - margen_izq) // 2
    superficie.blit(render, render.get_rect(center=(cx, rect.centery)))


def dibujar_icono_sol(
    superficie: pygame.Surface,
    centro: tuple[int, int],
    radio: int,
    color: tuple[int, int, int],
) -> None:
    """Dibuja un icono vectorial de sol con rayos."""
    cx, cy = centro
    pygame.draw.circle(superficie, color, (cx, cy), radio)
    for i in range(8):
        ang = i * (math.pi / 4.0)
        x1 = cx + int(math.cos(ang) * (radio + 3))
        y1 = cy + int(math.sin(ang) * (radio + 3))
        x2 = cx + int(math.cos(ang) * (radio + 6))
        y2 = cy + int(math.sin(ang) * (radio + 6))
        pygame.draw.line(superficie, color, (x1, y1), (x2, y2), 2)


def dibujar_icono_luna(
    superficie: pygame.Surface,
    centro: tuple[int, int],
    radio: int,
    color: tuple[int, int, int],
    color_recorte: tuple[int, int, int],
) -> None:
    """Dibuja una luna creciente mediante dos circulos superpuestos."""
    cx, cy = centro
    pygame.draw.circle(superficie, color, (cx, cy), radio)
    pygame.draw.circle(
        superficie,
        color_recorte,
        (cx + max(3, radio // 2), cy - max(2, radio // 3)),
        max(3, int(radio * 0.85)),
    )


def dibujar_interruptor(
    superficie: pygame.Surface,
    rect: pygame.Rect,
    activo: bool,
    color_activo: tuple[int, int, int] = COLOR_MENTA,
) -> None:
    """Dibuja un switch tipo toggle moderno."""
    fondo = color_activo if activo else COLOR_PISTA
    pygame.draw.rect(superficie, fondo, rect, border_radius=rect.height // 2)
    radio_knob = rect.height // 2 - 4
    kx = rect.right - radio_knob - 4 if activo else rect.x + radio_knob + 4
    pygame.draw.circle(superficie, COLOR_BLANCO, (kx, rect.centery), radio_knob)
