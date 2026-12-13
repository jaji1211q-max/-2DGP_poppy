"""Korean text drawing on top of pico2d fonts.

Fonts are looked up in assets/fonts first, then in the Windows font
folder (맑은 고딕). Without a canvas or a usable font, text is skipped so
headless tests never need a window.
"""

import ctypes
import os
from pathlib import Path

import pico2d.pico2d as _pico2d_core
from pico2d import load_font
from sdl2 import SDL_Color, SDL_CreateTextureFromSurface, SDL_FreeSurface
from sdl2.sdlttf import TTF_RenderUTF8_Blended, TTF_SizeUTF8
import core.paths as paths

ASSET_FONT_DIRECTORY = paths.ASSET_DIRECTORY / "fonts"
SYSTEM_FONT_DIRECTORY = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
FONT_CANDIDATES = {
    False: ("main.ttf", "malgun.ttf"),
    True: ("main_bold.ttf", "malgunbd.ttf", "main.ttf", "malgun.ttf"),
}
_FONTS = {}
# Rendered labels, reused every frame instead of re-rasterising the text.
_TEXT_IMAGES = {}
TEXT_CACHE_LIMIT = 512

ALIGN_LEFT = "left"
ALIGN_CENTER = "center"
ALIGN_RIGHT = "right"


def _font_paths(bold):
    for name in FONT_CANDIDATES[bold]:
        for directory in (ASSET_FONT_DIRECTORY, SYSTEM_FONT_DIRECTORY):
            path = directory / name
            if path.exists():
                yield path


def get_font(size, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        font = None
        for path in _font_paths(bold):
            try:
                font = load_font(str(path), size)
                break
            except (IOError, OSError):
                continue
        _FONTS[key] = font
    return _FONTS[key]


def text_width(font, text):
    width = ctypes.c_int()
    height = ctypes.c_int()
    TTF_SizeUTF8(font.font, text.encode("utf-8"), width, height)
    return width.value


MIN_FIT_SIZE = 7


def draw_text(text, x, y, size, color=(255, 255, 255), align=ALIGN_LEFT,
              bold=False, max_width=None, opacity=1.0):
    """Draw ``text`` with its vertical centre at ``y``.

    With ``max_width`` the font shrinks (down to MIN_FIT_SIZE) to fit.
    """
    if not text or not getattr(_pico2d_core, "renderer", None):
        return
    font = get_font(size, bold)
    if font is None:
        return
    while (
        max_width is not None
        and size > MIN_FIT_SIZE
        and text_width(font, text) > max_width
    ):
        size -= 1
        font = get_font(size, bold)
    image = _text_image(font, text, size, bold, color)
    if image is None:
        return
    if align == ALIGN_CENTER:
        x -= image.w / 2
    elif align == ALIGN_RIGHT:
        x -= image.w
    if opacity < 1.0:
        image.opacify(max(opacity, 0.0))
    image.draw(round(x + image.w / 2), round(y))
    if opacity < 1.0:
        image.opacify(1.0)


def _text_image(font, text, size, bold, color):
    key = (text, size, bold, tuple(color))
    image = _TEXT_IMAGES.get(key)
    if image is None:
        surface = TTF_RenderUTF8_Blended(
            font.font,
            text.encode("utf-8"),
            SDL_Color(*color[:3]),
        )
        if not surface:
            return None
        texture = SDL_CreateTextureFromSurface(_pico2d_core.renderer, surface)
        SDL_FreeSurface(surface)
        if len(_TEXT_IMAGES) >= TEXT_CACHE_LIMIT:
            _TEXT_IMAGES.clear()
        image = _pico2d_core.Image(texture)
        _TEXT_IMAGES[key] = image
    return image


def preload_fonts(sizes=(10, 11, 13, 15, 18, 20, 22, 48, 72, 96)):
    for size in sizes:
        get_font(size, False)
        get_font(size, True)
