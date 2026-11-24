from pathlib import Path
from typing import Optional

from pico2d import SDL_KEYDOWN, SDLK_1, load_image

from enemy import ENEMY_DISPLAY_SIZE, Enemy
from player import Player
from poppy import CANVAS_HEIGHT, CANVAS_WIDTH, Poppy
from stepping_platform import Platform


PLATFORM_POSITION = (900, 450)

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
        self.spawn_index = 0

    def initialize(self):
        self.poppy = Poppy()
        self.player = Player(self.poppy)
        self.platform = Platform(*PLATFORM_POSITION)
        image_path = Path(__file__).resolve().with_name("enemy.png")
        self.enemy_image = load_image(str(image_path))

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN and event.key == SDLK_1:
            self._spawn_enemy()
            return
        self._get_player().handle_event(event)

    def update(self, delta_time):
        self._get_poppy().update(delta_time)
        self._get_player().update(delta_time)
        self._get_platform().update(self._get_player())
        self.enemies = [
            enemy for enemy in self.enemies if enemy.update(delta_time)
        ]

    def draw(self):
        self._get_poppy().draw()
        self._get_platform().draw()
        self._get_player().draw()
        for enemy in self.enemies:
            enemy.draw()

    def finalize(self):
        self.poppy = None
        self.player = None
        self.enemy_image = None
        self.enemies.clear()
        self.platform = None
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

    def _get_platform(self) -> Platform:
        if self.platform is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.platform
