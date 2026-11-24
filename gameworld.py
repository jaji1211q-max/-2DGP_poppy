from pathlib import Path
from typing import Optional

from pico2d import SDL_KEYDOWN, SDLK_1, load_image

from enemy import ENEMY_DISPLAY_SIZE, Enemy
from laboratory_map import (
    ENEMY_START_POSITION,
    PLAYER_START_POSITION,
    POPPY_START_POSITION,
    PRESSURE_PLATE_POSITIONS,
    LaboratoryMap,
)
from player import Player
from poppy import CANVAS_HEIGHT, CANVAS_WIDTH, Poppy
from stepping_platform import Platform


PLATFORM_POSITION = PRESSURE_PLATE_POSITIONS[0]

ENEMY_SPAWN_POINTS = (
    (CANVAS_WIDTH - ENEMY_DISPLAY_SIZE / 2, CANVAS_HEIGHT / 2),
    (
        CANVAS_WIDTH - ENEMY_DISPLAY_SIZE / 2,
        CANVAS_HEIGHT - ENEMY_DISPLAY_SIZE / 2,
    ),
    (ENEMY_DISPLAY_SIZE / 2, CANVAS_HEIGHT - ENEMY_DISPLAY_SIZE / 2),
    (ENEMY_DISPLAY_SIZE / 2, ENEMY_DISPLAY_SIZE / 2),
    (
        CANVAS_WIDTH - ENEMY_DISPLAY_SIZE / 2,
        ENEMY_DISPLAY_SIZE / 2,
    ),
)


class GameWorld:
    canvas_size = (CANVAS_WIDTH, CANVAS_HEIGHT)

    def __init__(self):
        self.poppy: Optional[Poppy] = None
        self.player: Optional[Player] = None
        self.enemy_image = None
        self.enemies: list[Enemy] = []
        self.platform: Optional[Platform] = None
        self.platforms: list[Platform] = []
        self.level_map: Optional[LaboratoryMap] = None
        self.spawn_index = 0

    def initialize(self):
        self.poppy = Poppy()
        self.player = Player(self.poppy)
        self.poppy.x, self.poppy.y = POPPY_START_POSITION
        self.player.x, self.player.y = PLAYER_START_POSITION
        self.platforms = [
            Platform(*position) for position in PRESSURE_PLATE_POSITIONS
        ]
        self.platform = self.platforms[0]
        map_image_path = Path(__file__).resolve().with_name(
            "laboratory_map.png"
        )
        self.level_map = LaboratoryMap(
            load_image(str(map_image_path))
        )
        image_path = Path(__file__).resolve().with_name("enemy.png")
        self.enemy_image = load_image(str(image_path))
        self.enemies.append(
            Enemy(
                *ENEMY_START_POSITION,
                self._get_poppy(),
                self._get_player(),
                self.enemy_image,
            )
        )

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN and event.key == SDLK_1:
            self._spawn_enemy()
            return
        self._get_player().handle_event(event)

    def update(self, delta_time):
        poppy = self._get_poppy()
        player = self._get_player()
        level_map = self._get_map()
        previous_poppy_position = (poppy.x, poppy.y)
        previous_player_position = (player.x, player.y)

        poppy.update(delta_time)
        player.update(delta_time)
        level_map.constrain_character(player, previous_player_position)
        level_map.constrain_character(poppy, previous_poppy_position)
        level_map.update(player, poppy, self.platforms)

        active_enemies = []
        for enemy in self.enemies:
            previous_enemy_position = (enemy.x, enemy.y)
            if enemy.update(delta_time, level_map.is_path_blocked):
                level_map.constrain_character(
                    enemy,
                    previous_enemy_position,
                )
                active_enemies.append(enemy)
        self.enemies = active_enemies

    def draw(self):
        self._get_map().draw()
        for platform in self.platforms:
            platform.draw()
        self._get_poppy().draw()
        self._get_player().draw()
        for enemy in self.enemies:
            enemy.draw()

    def finalize(self):
        self.poppy = None
        self.player = None
        self.enemy_image = None
        self.enemies.clear()
        self.platform = None
        self.platforms.clear()
        self.level_map = None
        self.spawn_index = 0

    def _spawn_enemy(self):
        if self.enemy_image is None:
            raise RuntimeError("GameWorld must be initialized before use.")

        x, y = ENEMY_SPAWN_POINTS[
            self.spawn_index % len(ENEMY_SPAWN_POINTS)
        ]
        self.enemies.append(
            Enemy(
                x,
                y,
                self._get_poppy(),
                self._get_player(),
                self.enemy_image,
            )
        )
        self.spawn_index += 1

    def _get_poppy(self) -> Poppy:
        if self.poppy is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.poppy

    def _get_player(self) -> Player:
        if self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player

    def _get_map(self) -> LaboratoryMap:
        if self.level_map is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.level_map
