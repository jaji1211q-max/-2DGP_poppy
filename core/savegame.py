"""Save / load of the player's progress as a small JSON file.

The save stores which stage the player is in (sewer or the Skull boss
arena), where they stand and their resources. Enemies are not stored:
loading rebuilds the stage like a checkpoint and puts the player back.
"""

import json
import os
from pathlib import Path

from player.player import (
    GUN_MAGAZINE_SIZE,
    GUN_MODE_NORMAL,
    GUN_MODE_POSSESSED,
    MADNESS_MAX,
    PLAYER_MAX_HEALTH,
    SPIRIT_MAX,
    WEAPON_GUN,
    WEAPON_SWORD,
    Player,
)
import core.paths as paths

SAVE_PATH = paths.DATA_ROOT / "savegame.json"
SAVE_VERSION = 1
STAGE_SEWER = "sewer"
STAGE_BOSS = "boss"


def snapshot(world):
    """Return the save data for ``world``'s current state."""
    player = world.player
    if player is None:
        raise RuntimeError("Cannot save before the world is initialized.")
    return {
        "version": SAVE_VERSION,
        "stage": STAGE_BOSS if world.battle is not None else STAGE_SEWER,
        "player": {
            "x": player.x,
            "y": player.ground_y if player.is_grounded else player.y,
            "health": player.health,
            "spirit": player.spirit,
            "madness": player.madness,
            "ammo": player.ammo,
            "weapon": player.weapon,
            "gun_mode": player.gun_mode,
        },
    }


def save_game(world, path=SAVE_PATH):
    data = snapshot(world)
    path = Path(path)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    # Replace in one step so a crash never leaves a half-written save.
    os.replace(temporary_path, path)
    return data


def _number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("expected a number")
    return min(max(value, low), high)


def _validate(data):
    if not isinstance(data, dict) or data.get("version") != SAVE_VERSION:
        raise ValueError("unsupported save")
    if data.get("stage") not in (STAGE_SEWER, STAGE_BOSS):
        raise ValueError("unknown stage")
    player = data.get("player")
    if not isinstance(player, dict):
        raise ValueError("missing player")
    if player.get("weapon") not in (WEAPON_SWORD, WEAPON_GUN):
        raise ValueError("unknown weapon")
    if player.get("gun_mode") not in (GUN_MODE_NORMAL, GUN_MODE_POSSESSED):
        raise ValueError("unknown gun mode")
    health = _number(player.get("health"), 0, PLAYER_MAX_HEALTH)
    if health <= 0:
        raise ValueError("dead player")
    return {
        "stage": data["stage"],
        "player": {
            "x": _number(player.get("x"), float("-inf"), float("inf")),
            "y": _number(player.get("y"), float("-inf"), float("inf")),
            "health": health,
            "spirit": int(_number(player.get("spirit"), 0, SPIRIT_MAX)),
            "madness": _number(player.get("madness"), 0, MADNESS_MAX),
            "ammo": int(_number(player.get("ammo"), 0, GUN_MAGAZINE_SIZE)),
            "weapon": player["weapon"],
            "gun_mode": player["gun_mode"],
        },
    }


def load_save(path=SAVE_PATH):
    """Return validated save data, or None if there is no usable save."""
    try:
        with open(path, encoding="utf-8") as file:
            return _validate(json.load(file))
    except (OSError, ValueError, TypeError):
        return None


def has_save(path=SAVE_PATH):
    return load_save(path) is not None


def apply_save(world, data):
    """Rebuild ``world`` from save data returned by load_save()."""
    world.initialize()
    if data["stage"] == STAGE_BOSS:
        world.start_boss_battle()
    player = world.player
    saved = data["player"]
    # A position outside every room (e.g. saved while stuck in the
    # background) falls back to the stage start.
    if data["stage"] == STAGE_SEWER and Player._is_inside_map(
        saved["x"],
        saved["y"],
        world.map_regions,
    ):
        player.x = saved["x"]
        player.y = saved["y"]
        player.ground_y = saved["y"]
        player.vertical_velocity = 0.0
        # Falls on the next update if the save was made in mid-air.
        player.is_grounded = True
        player.jump_count = 0
    player.health = saved["health"]
    player.spirit = saved["spirit"]
    player.madness = saved["madness"]
    player.ammo = saved["ammo"]
    player.weapon = saved["weapon"]
    player.gun_mode = saved["gun_mode"]
    world.refresh_camera()
