from pico2d import draw_rectangle

from combat import (
    PROJECTILE_SIZE,
    SPIRIT_MARK_SIZE,
    TrainingTarget,
    circle_overlaps_rectangle,
    rectangles_overlap,
    segment_intersects_rectangle,
)
from player import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    FLOOR_HEIGHT,
    GUN_MAGAZINE_SIZE,
    GUN_MODE_POSSESSED,
    Player,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SPIRIT_MAX,
    SPELL_JEOL,
    WEAPON_GUN,
    WEAPON_SWORD,
)


class GameWorld:
    canvas_size = (1200, 900)

    def __init__(self):
        self.player = None
        self.targets = []
        self.projectiles = []
        self.spirit_mark = None

    def initialize(self):
        self.player = Player()
        self.targets = [TrainingTarget(CANVAS_WIDTH * 2 / 3, FLOOR_HEIGHT)]
        self.projectiles = []
        self.spirit_mark = None

    def handle_event(self, event):
        player = self._get_player()
        requested_attack = player.handle_event(event)
        if requested_attack == WEAPON_SWORD:
            self._resolve_sword_attack(player)
        elif requested_attack == WEAPON_GUN:
            projectile = player.create_gun_projectile()
            if projectile is not None:
                self.projectiles.append(projectile)
        elif requested_attack == SPELL_JEOL:
            self._resolve_jeol(player)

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
        if self.spirit_mark is not None:
            mark_x, mark_y = self.spirit_mark
            half_mark = SPIRIT_MARK_SIZE / 2
            draw_rectangle(
                mark_x - half_mark,
                mark_y - half_mark,
                mark_x + half_mark,
                mark_y + half_mark,
                166,
                112,
                224,
                filled=True,
            )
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
        for spirit_index in range(SPIRIT_MAX):
            color = (
                (166, 112, 224)
                if spirit_index < player.spirit
                else (64, 69, 76)
            )
            left = 20 + spirit_index * 22
            draw_rectangle(
                left,
                CANVAS_HEIGHT - 56,
                left + 16,
                CANVAS_HEIGHT - 44,
                *color,
                filled=True,
            )
        if player.weapon == WEAPON_GUN:
            mode_color = (
                (166, 112, 224)
                if player.gun_mode == GUN_MODE_POSSESSED
                else (244, 218, 112)
            )
            draw_rectangle(
                140,
                CANVAS_HEIGHT - 32,
                156,
                CANVAS_HEIGHT - 20,
                *mode_color,
                filled=True,
            )

    def finalize(self):
        self.player = None
        self.targets.clear()
        self.projectiles.clear()
        self.spirit_mark = None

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
                self._damage_target_with_sword(player, target)

    def _resolve_jeol(self, player):
        attack_segment = player.start_jeol(self.spirit_mark)
        if attack_segment is None:
            return

        start, end = attack_segment
        for target in self.targets:
            if not target.is_alive:
                continue
            left, bottom, right, top = target.bounds
            expanded_bounds = (
                left - PLAYER_WIDTH / 2,
                bottom - PLAYER_HEIGHT / 2,
                right + PLAYER_WIDTH / 2,
                top + PLAYER_HEIGHT / 2,
            )
            if segment_intersects_rectangle(start, end, expanded_bounds):
                self._damage_target_with_sword(player, target)

    @staticmethod
    def _damage_target_with_sword(player, target):
        if target.take_damage(1):
            player.gain_spirit()

    def _update_projectiles(self, delta_time):
        active_projectiles = []
        for projectile in self.projectiles:
            previous_x = projectile.x
            previous_y = projectile.y
            projectile.update(delta_time)
            hit_target = False
            if not projectile.is_outside(CANVAS_WIDTH, CANVAS_HEIGHT):
                for target in self.targets:
                    if target.is_alive and rectangles_overlap(
                        projectile.bounds,
                        target.bounds,
                    ):
                        target.take_damage(1)
                        if projectile.is_possessed:
                            self._place_spirit_mark(projectile.x, projectile.y)
                        hit_target = True
                        break

            if hit_target:
                continue

            crossed_floor = (
                projectile.is_possessed
                and projectile.velocity_y < 0
                and previous_y > FLOOR_HEIGHT + PROJECTILE_SIZE / 2
                and projectile.y <= FLOOR_HEIGHT + PROJECTILE_SIZE / 2
            )
            if crossed_floor:
                floor_contact_y = FLOOR_HEIGHT + PROJECTILE_SIZE / 2
                floor_fraction = (
                    previous_y - floor_contact_y
                ) / (previous_y - projectile.y)
                impact_x = previous_x + (
                    projectile.x - previous_x
                ) * floor_fraction
                self._place_spirit_mark(
                    impact_x,
                    FLOOR_HEIGHT + SPIRIT_MARK_SIZE / 2,
                )
                continue

            if projectile.is_outside(CANVAS_WIDTH, CANVAS_HEIGHT):
                if projectile.is_possessed:
                    self._place_spirit_mark(projectile.x, projectile.y)
                continue

            active_projectiles.append(projectile)

        self.projectiles = active_projectiles

    def _place_spirit_mark(self, x, y):
        self.spirit_mark = (
            min(max(x, 0), CANVAS_WIDTH),
            min(max(y, 0), CANVAS_HEIGHT),
        )
