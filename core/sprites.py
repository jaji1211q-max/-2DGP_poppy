from contextlib import contextmanager
from math import cos, sin
from pathlib import Path

import pico2d.pico2d as _pico2d_core
from pico2d import draw_rectangle, load_image
from sdl2 import (
    SDL_BLENDMODE_ADD,
    SDL_BLENDMODE_BLEND,
    SDL_BLENDMODE_NONE,
    SDL_RenderSetScale,
    SDL_SetRenderDrawBlendMode,
    SDL_SetTextureAlphaMod,
    SDL_SetTextureBlendMode,
    SDL_SetTextureColorMod,
)
import core.paths as paths


# Sprite names are looked up in these folders in order, so the game code
# only names the file ("run.png", "skull/boss_idle.png").
ASSET_DIRECTORIES = (paths.PLAYER_ASSETS, paths.ENEMY_ASSETS, paths.MAP_ASSETS)
ANIMATION_SPEED_MULTIPLIER = 0.5
# Scale of the game (산나비 style: a big world, a small character).
# WORLD_ZOOM: on-screen pixels per world unit, so the map (and its rooms)
# looks bigger and the camera shows less of it at once.
# CHARACTER_SCALE: player and basic enemies (sprites, hitboxes, attack
# reach) relative to the original art size. Movement, jumps and dashes are
# measured in map units and do not change, so every ledge stays reachable.
WORLD_ZOOM = 1.5
CHARACTER_SCALE = 0.8
# How long something flashes white after taking damage.
HIT_FLASH_DURATION = 0.12
_IMAGES = {}


def _get_image(filename):
    image = _IMAGES.get(filename)
    if image is None:
        image = load_image(str(asset_path(filename)))
        _IMAGES[filename] = image
    return image


def asset_path(filename):
    """Where the sprite ``filename`` lives (its package's assets folder)."""
    for directory in ASSET_DIRECTORIES:
        path = directory / filename
        if path.exists():
            return path
    return ASSET_DIRECTORIES[0] / filename


# Folders whose images the game draws, as (assets folder, subfolder). The
# "source" folders hold original art only and are not loaded.
PRELOAD_DIRECTORIES = (
    (paths.PLAYER_ASSETS, ""),
    (paths.ENEMY_ASSETS, ""),
    (paths.ENEMY_ASSETS, "skull"),
)
# Single images to preload from folders that also hold unused art.
PRELOAD_FILES = ("skull_map.png",)


def asset_filenames():
    """Every image the game may draw, as names accepted by get_image()."""
    names = []
    for root, folder in PRELOAD_DIRECTORIES:
        directory = root / folder
        if directory.is_dir():
            names.extend(
                (Path(folder) / path.name).as_posix()
                for path in sorted(directory.glob("*.png"))
            )
    names.extend(PRELOAD_FILES)
    return names


def pending_assets():
    return [name for name in asset_filenames() if name not in _IMAGES]


def preload_assets(limit=None):
    """Load not-yet-loaded images (at most ``limit``); return how many remain.

    Loading lazily on first use stalls the frame where a sprite first
    appears (a jump, an attack, the boss arena), so the game loads them up
    front instead.
    """
    pending = pending_assets()
    to_load = pending if limit is None else pending[:limit]
    for name in to_load:
        _get_image(name)
    return len(pending) - len(to_load)


@contextmanager
def world_zoom(zoom=WORLD_ZOOM):
    """Draw the world magnified by ``zoom``.

    SDL scales every coordinate; pico2d flips y with its canvas height, so
    that is shrunk to the zoomed view for the duration.
    """
    renderer = getattr(_pico2d_core, "renderer", None)
    canvas_height = getattr(_pico2d_core, "canvas_height", None)
    if not renderer or canvas_height is None or zoom == 1:
        yield
        return
    SDL_RenderSetScale(renderer, zoom, zoom)
    _pico2d_core.canvas_height = canvas_height / zoom
    try:
        yield
    finally:
        _pico2d_core.canvas_height = canvas_height
        SDL_RenderSetScale(renderer, 1.0, 1.0)


@contextmanager
def alpha_blending():
    """Let pico2d's primitives (circles, lines, rectangles) use alpha."""
    renderer = getattr(_pico2d_core, "renderer", None)
    if renderer:
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND)
    try:
        yield
    finally:
        if renderer:
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_NONE)


def draw_translucent_rectangle(x1, y1, x2, y2, r, g, b, a):
    """Filled rectangle that really blends with what is under it.

    pico2d's draw_rectangle ignores alpha because it never enables SDL
    blending, so this switches blending on just for this rectangle.
    """
    renderer = _pico2d_core.renderer
    if renderer:
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND)
    draw_rectangle(x1, y1, x2, y2, r, g, b, a, filled=True)
    if renderer:
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_NONE)


def get_image(filename):
    """Load (once) and return an image from the assets directory."""
    return _get_image(filename)


def draw_sprite_region(
    filename,
    source_left,
    source_top,
    source_width,
    source_height,
    anchor_x,
    x,
    y,
    scale,
    angle=0,
):
    """Draw a source rectangle (top-left origin) so that the source column
    ``anchor_x`` (relative to ``source_left``, vertically centred) lands on
    (x, y), rotated by ``angle`` around that anchor."""
    image = _get_image(filename)
    offset = (source_width / 2 - anchor_x) * scale
    image.clip_composite_draw(
        source_left,
        image.h - source_top - source_height,
        source_width,
        source_height,
        angle,
        "",
        x + cos(angle) * offset,
        y + sin(angle) * offset,
        source_width * scale,
        source_height * scale,
    )


def draw_sprite(
    filename,
    frame_index,
    columns,
    frame_width,
    frame_height,
    crop_top,
    crop_bottom,
    x,
    floor_y,
    draw_width,
    draw_height,
    flip_x=False,
    pivot_x=None,
    angle=0,
    opacity=1.0,
    tint=None,
    flash=0.0,
):
    """``flash`` (0..1) adds a white overlay of the same frame on top, used
    for the short hit flash when something takes damage."""
    image = _get_image(filename)
    if opacity < 1.0:
        image.opacify(max(0.0, opacity))
    if tint is not None:
        SDL_SetTextureColorMod(image.texture, *tint)

    column = frame_index % columns
    row = frame_index // columns
    source_left = column * frame_width
    source_bottom = image.h - (
        row * frame_height + frame_height - crop_bottom
    )
    source_height = frame_height - crop_top - crop_bottom

    if pivot_x is None:
        pivot_x = frame_width / 2
    if flip_x:
        pivot_x = frame_width - pivot_x

    scale_x = draw_width / frame_width
    draw_x = x + (frame_width / 2 - pivot_x) * scale_x
    draw_arguments = (
        source_left,
        source_bottom,
        frame_width,
        source_height,
        angle,
        "h" if flip_x else "",
        draw_x,
        floor_y + draw_height / 2,
        draw_width,
        draw_height,
    )
    image.clip_composite_draw(*draw_arguments)
    if flash > 0:
        SDL_SetTextureBlendMode(image.texture, SDL_BLENDMODE_ADD)
        SDL_SetTextureAlphaMod(
            image.texture,
            int(255 * min(flash, 1.0) * min(opacity, 1.0)),
        )
        image.clip_composite_draw(*draw_arguments)
        SDL_SetTextureBlendMode(image.texture, SDL_BLENDMODE_BLEND)
        SDL_SetTextureAlphaMod(image.texture, 255)
    if opacity < 1.0:
        image.opacify(1.0)
    if tint is not None:
        SDL_SetTextureColorMod(image.texture, 255, 255, 255)
