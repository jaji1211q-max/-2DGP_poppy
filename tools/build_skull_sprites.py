"""Build the Skull boss sprite strips from the source sheets.

Run with a Python that has Pillow installed (the game itself does not need
it):

    python tools/build_skull_sprites.py

Input:  enemies/assets/skull_source/*.webp (the original AI-generated sheets)
Output: enemies/assets/skull/*.png       (one horizontal strip per animation)
        enemies/skull_sprite_data.py       (frame counts, cell sizes, pivots)

The source sheets are not laid out on an even grid and their effects
(poison floors, dash trails, thrown bombs) spill into neighbouring frames,
so every frame is cut out around its own anchor instead of by fixed-size
slicing. Every boss animation is also rescaled so the body matches the
idle animation, because each sheet was drawn at a different size.
"""

from collections import deque
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "enemies" / "assets" / "skull_source"
OUTPUT = ROOT / "enemies" / "assets" / "skull"
DATA_FILE = ROOT / "enemies" / "skull_sprite_data.py"

# Boss body height (pixels) every boss animation is normalised to.
BOSS_REFERENCE_HEIGHT = 290

_cache = {}


def load(name):
    if name not in _cache:
        image = Image.open(SOURCE / name).convert("RGBA")
        if name == "bomb.webp":
            remove_white_background(image)
        _cache[name] = image
    return _cache[name]


def remove_white_background(image):
    """Flood-fill the near-white background from the borders to alpha 0."""
    width, height = image.size
    pixels = image.load()

    def is_background(x, y):
        r, g, b, _ = pixels[x, y]
        return min(r, g, b) >= 205 and max(r, g, b) - min(r, g, b) < 40

    seen = bytearray(width * height)
    queue = deque()
    for x in range(width):
        queue.append((x, 0))
        queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y))
        queue.append((width - 1, y))
    while queue:
        x, y = queue.popleft()
        index = y * width + x
        if seen[index]:
            continue
        seen[index] = 1
        if not is_background(x, y):
            continue
        pixels[x, y] = (0, 0, 0, 0)
        if x > 0:
            queue.append((x - 1, y))
        if x < width - 1:
            queue.append((x + 1, y))
        if y > 0:
            queue.append((x, y - 1))
        if y < height - 1:
            queue.append((x, y + 1))

    # Fade the light anti-aliased fringe left around the shapes.
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a and min(r, g, b) >= 185:
                touching_hole = any(
                    0 <= x + dx < width
                    and 0 <= y + dy < height
                    and pixels[x + dx, y + dy][3] == 0
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                )
                if touching_hole:
                    pixels[x, y] = (r, g, b, 0)


def is_green(r, g, b):
    return (g > 50 and g > r + 15 and g > b + 15) or (
        g > 150 and b < g - 60 and r < g + 20
    )


def erase_green(image):
    pixels = image.load()
    width, height = image.size
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a and is_green(r, g, b):
                pixels[x, y] = (0, 0, 0, 0)


def keep_green(image):
    pixels = image.load()
    width, height = image.size
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a and not is_green(r, g, b):
                pixels[x, y] = (0, 0, 0, 0)


def refine_center(sheet, approx_x, top, feet, search=70):
    """Centre of the tall dark body column cluster near approx_x."""
    pixels = sheet.load()
    width = sheet.size[0]
    counts = {}
    for x in range(max(0, approx_x - search), min(width, approx_x + search)):
        count = 0
        for y in range(top, feet + 1):
            r, g, b, a = pixels[x, y]
            if a > 160 and max(r, g, b) < 110 and max(r, g, b) - min(r, g, b) < 60:
                count += 1
        counts[x] = count
    peak = max(counts.values())
    tall = {x: c for x, c in counts.items() if c >= peak * 0.5}
    total = sum(tall.values())
    return round(sum(x * c for x, c in tall.items()) / total)


def body_height(sheet, center_x, top, feet, half_width=60):
    pixels = sheet.load()
    for y in range(top, feet + 1):
        for x in range(center_x - half_width, center_x + half_width):
            r, g, b, a = pixels[x, y]
            if a > 160 and max(r, g, b) < 110:
                return feet - y
    return feet - top


def build_boss_animation(name, rows, left, right, erase=None, normalize=True):
    """rows: list of (sheet, top, feet, [frame, ...]); a frame is either an
    approximate centre x or (centre x, left, right) to override the window.
    Centres given as negative numbers are used as-is (no refinement)."""
    frames = []
    for sheet_name, top, feet, centers in rows:
        sheet = load(sheet_name)
        for entry in centers:
            if isinstance(entry, tuple):
                approx, frame_left, frame_right = entry
            else:
                approx, frame_left, frame_right = entry, left, right
            if approx < 0:
                center = -approx
            else:
                center = refine_center(sheet, approx, top, feet)
            frames.append((sheet, top, feet, center, frame_left, frame_right))

    first_sheet, first_top, first_feet, first_center, _, _ = frames[0]
    scale = (
        BOSS_REFERENCE_HEIGHT
        / body_height(first_sheet, first_center, first_top, first_feet)
        if normalize
        else 1.0
    )
    max_left = max(f[4] for f in frames)
    max_right = max(f[5] for f in frames)
    max_above = max(f[2] - f[1] for f in frames)
    cell_width = round((max_left + max_right) * scale)
    cell_height = round(max_above * scale)
    pivot = round(max_left * scale)

    strip = Image.new("RGBA", (cell_width * len(frames), cell_height))
    for index, (sheet, top, feet, center, frame_left, frame_right) in enumerate(
        frames
    ):
        crop = sheet.crop(
            (center - frame_left, top, center + frame_right, feet + 1)
        )
        if erase == "green":
            erase_green(crop)
        crop = crop.resize(
            (
                max(1, round(crop.width * scale)),
                max(1, round(crop.height * scale)),
            ),
            Image.LANCZOS,
        )
        x = index * cell_width + pivot - round(frame_left * scale)
        y = cell_height - crop.height
        strip.alpha_composite(crop, (max(0, x), max(0, y)))
    strip.save(OUTPUT / f"{name}.png")
    return name, len(frames), cell_width, cell_height, pivot


def build_effect(name, sheet_name, top, bottom, boxes, keep=None):
    """Cut frames by explicit (left, right) boxes, centred in equal cells."""
    sheet = load(sheet_name)
    crops = []
    for left, right in boxes:
        crop = sheet.crop((left, top, right + 1, bottom + 1))
        if keep == "green":
            keep_green(crop)
        crops.append(crop)
    cell_width = max(c.width for c in crops)
    cell_height = bottom - top + 1
    strip = Image.new("RGBA", (cell_width * len(crops), cell_height))
    for index, crop in enumerate(crops):
        strip.alpha_composite(
            crop,
            (index * cell_width + (cell_width - crop.width) // 2, 0),
        )
    strip.save(OUTPUT / f"{name}.png")
    return name, len(crops), cell_width, cell_height, cell_width // 2


def build():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    entries = []

    # ----- Boss body animations (sheet faces right, anchor = feet centre) --
    entries.append(build_boss_animation(
        "boss_idle", [("idle_walk.webp", 10, 305,
                       [159, 408, 659, 909, 1159, 1409, 1659, 1909])],
        85, 85))
    entries.append(build_boss_animation(
        "boss_walk", [("idle_walk.webp", 348, 642,
                       [158, 403, 653, 904, 1158, 1404, 1656, 1909])],
        90, 90))
    entries.append(build_boss_animation(
        "boss_throw",
        [("bomb_throw.webp", 48, 291,
          [114, 364, 617, 868, 1117, 1367, 1620, 1855]),
         ("bomb_throw.webp", 382, 625,
          [102, 349, 609, 862, 1114, 1366, 1615, 1865])],
        100, 120))
    entries.append(build_boss_animation(
        "boss_poison",
        [("poison_floor.webp", 200, 447,
          [111, 297, 482, 683, 897, 1279, 1602, 1859])],
        80, 105, erase="green"))
    entries.append(build_boss_animation(
        "boss_summon",
        [("summon_bomber.webp", 140, 347,
          [77, 208, 347, 488, 644, 793, 944, 1104, 1275,
           1450, 1605, 1765, 1914])],
        70, 80, erase="green"))
    entries.append(build_boss_animation(
        "boss_transform",
        [("phase2_transform.webp", 4, 200,
          [93, 270, 446, 627, 812, 994, 1177, 1360, 1546, 1730, 1912])],
        88, 70))
    entries.append(build_boss_animation(
        "boss_poison2",
        [("phase2_transform.webp", 250, 407,
          [57, 174, 317, 456, 614, 795, 983, 1178, 1369, 1565, 1755, 1918])],
        58, 62, erase="green"))
    entries.append(build_boss_animation(
        "boss_throw2",
        [("phase2_transform.webp", 474, 631,
          [61, 176, 305, 433, 567, 715, 840, 986, 1927])],
        60, 70))
    entries.append(build_boss_animation(
        "boss_shoot",
        [("phase2_attacks.webp", 0, 150,
          [118, 368, 603, 836, 1069, 1329, 1582, 1857])],
        72, 78))
    entries.append(build_boss_animation(
        "boss_drill",
        [("phase2_attacks.webp", 172, 320,
          [(88, 75, 80), (274, 80, 85), (482, 75, 88),
           (725, 143, 98), (1001, 166, 89), (1296, 211, 114),
           (1515, 105, 57), (1692, 80, 80), (1875, 80, 80)])],
        80, 80))
    entries.append(build_boss_animation(
        "boss_drone_summon",
        [("phase2_attacks.webp", 326, 499,
          [120, 364, 601, 827, (1089, 78, 140), (1336, 78, 140),
           (1586, 78, 140), (1838, 78, 140)])],
        78, 70))

    # ----- Minions ------------------------------------------------------
    entries.append(build_effect(
        "bomber_walk", "summon_bomber.webp", 448, 558,
        [(36, 111), (159, 235), (277, 352), (385, 460), (494, 569)]))
    entries.append(build_effect(
        "bomber_fuse", "summon_bomber.webp", 440, 558,
        [(596, 690), (712, 806), (830, 932)]))
    entries.append(build_effect(
        "bomber_explode", "summon_bomber.webp", 440, 560,
        [(960, 1080), (1093, 1229), (1237, 1389), (1397, 1532),
         (1541, 1666), (1700, 1773)]))
    entries.append(build_effect(
        "drone_hover", "phase2_attacks.webp", 532, 636,
        [(72, 174), (242, 344), (410, 512), (575, 677), (739, 842),
         (900, 1004), (1116, 1228)]))
    entries.append(build_effect(
        "drone_death", "phase2_attacks.webp", 532, 636,
        [(1300, 1412), (1481, 1597), (1641, 1766), (1808, 1941)]))

    # ----- Projectiles and hazards ---------------------------------------
    entries.append(build_effect(
        "virus_bomb", "bomb.webp", 22, 167,
        [(46, 203), (241, 397), (437, 593), (634, 788), (831, 987),
         (1024, 1183), (1217, 1374)]))
    entries.append(build_effect(
        "virus_bomb_parry", "bomb.webp", 190, 337,
        [(42, 186), (227, 375), (420, 585), (621, 777), (829, 965),
         (1026, 1164)]))
    entries.append(build_effect(
        "virus_bomb_charged", "bomb.webp", 341, 501,
        [(42, 185), (230, 379), (419, 579), (603, 774), (798, 980),
         (1002, 1200)]))
    entries.append(build_effect(
        "virus_explosion", "bomb.webp", 509, 648,
        [(49, 165), (180, 324), (347, 491), (508, 654), (667, 813),
         (828, 967), (982, 1111), (1124, 1237), (1247, 1338),
         (1355, 1436)]))
    entries.append(build_effect(
        "boss_bolt", "phase2_attacks.webp", 40, 70, [(1422, 1498)]))
    entries.append(build_effect(
        "poison_floor", "poison_floor.webp", 380, 451,
        [(1000, 1160), (1372, 1503)], keep="green"))

    lines = [
        '"""Generated by tools/build_skull_sprites.py - do not edit."""',
        "",
        "# name: (file, frame_count, cell_width, cell_height, pivot_x)",
        "SKULL_SPRITES = {",
    ]
    for name, count, width, height, pivot in entries:
        lines.append(
            f'    "{name}": ("skull/{name}.png", {count}, {width}, '
            f"{height}, {pivot}),"
        )
    lines.append("}")
    DATA_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for entry in entries:
        print(entry)


if __name__ == "__main__":
    build()
