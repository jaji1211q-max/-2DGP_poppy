from pico2d import draw_rectangle

from combat import (
    TrainingTarget,
    circle_overlaps_rectangle,
    rectangles_overlap,
)
from player import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    FLOOR_HEIGHT,
    GUN_MAGAZINE_SIZE,
    Player,
    WEAPON_GUN,
    WEAPON_SWORD,
)


class GameWorld:
    canvas_size = (1200, 900)

    def __init__(self):
        self.player = None
        self.targets = []
        self.projectiles = []

    def initialize(self):
        self.player = Player()
        self.targets = [TrainingTarget(CANVAS_WIDTH * 2 / 3, FLOOR_HEIGHT)]
        self.projectiles = []

    def handle_event(self, event):
        player = self._get_player()
        requested_attack = player.handle_event(event)
        if requested_attack == WEAPON_SWORD:
            self._resolve_sword_attack(player)
        elif requested_attack == WEAPON_GUN:
            projectile = player.create_gun_projectile()
            if projectile is not None:
                self.projectiles.append(projectile)

    def update(self, delta_time):
        player = self._get_player()
        player.update(delta_time)
        self._update_projectiles(delta_time)

    def draw(self):
        draw_rectangle(
            0,
            0,
            CANVAS_WIDTH,
            FLOOR_HEIGHT,
            58,
            63,
            70,
            filled=True,
        )
        for target in self.targets:
            target.draw()
        for projectile in self.projectiles:
            projectile.draw()
        player = self._get_player()
        player.draw()
        for ammo_index in range(GUN_MAGAZINE_SIZE):
            color = (
                (236, 201, 102)
                if ammo_index < player.ammo
                else (64, 69, 76)
            )
            left = 20 + ammo_index * 22
            draw_rectangle(
                left,
                CANVAS_HEIGHT - 32,
                left + 16,
                CANVAS_HEIGHT - 20,
                *color,
                filled=True,
            )

    def finalize(self):
        self.player = None
        self.targets.clear()
        self.projectiles.clear()

    def _get_player(self):
        if self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player

    def _resolve_sword_attack(self, player):
        attack_bounds = player.start_sword_attack()
        if attack_bounds is None:
            return

        for target in self.targets:
            if not target.is_alive:
                continue
            if player.sword_attack_circle is not None:
                is_hit = circle_overlaps_rectangle(
                    player.sword_attack_circle,
                    target.bounds,
                )
            else:
                is_hit = rectangles_overlap(attack_bounds, target.bounds)
            if is_hit:
                target.take_damage(1)

    def _update_projectiles(self, delta_time):
        active_projectiles = []
        for projectile in self.projectiles:
            projectile.update(delta_time)
            if projectile.is_outside(CANVAS_WIDTH, CANVAS_HEIGHT):
                continue

            hit_target = False
            for target in self.targets:
                if target.is_alive and rectangles_overlap(
                    projectile.bounds,
                    target.bounds,
                ):
                    target.take_damage(1)
                    hit_target = True
                    break

            if not hit_target:
                active_projectiles.append(projectile)

        self.projectiles = active_projectiles
