from math import cos, sin
from pathlib import Path

from pico2d import load_image


ASSET_DIRECTORY = Path(__file__).resolve().parent / "assets"
ANIMATION_SPEED_MULTIPLIER = 0.5
_IMAGES = {}


def _get_image(filename):
    image = _IMAGES.get(filename)
    if image is None:
        image = load_image(str(ASSET_DIRECTORY / filename))
        _IMAGES[filename] = image
    return image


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
):
    image = _get_image(filename)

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
    image.clip_composite_draw(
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
