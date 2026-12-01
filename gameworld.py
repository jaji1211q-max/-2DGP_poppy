from pico2d import SDL_KEYDOWN, SDLK_1, draw_rectangle

from combat import (
    SPIRIT_MARK_SIZE,
    TARGET_HEIGHT,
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
    JEOL_COOLDOWN_DURATION,
    KANG_DAMAGE_MULTIPLIER,
    KANG_DOT_DAMAGE_PER_SECOND,
    KANG_DOT_DURATION,
    KANG_DURATION,
    Player,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SPIRIT_MAX,
    SPELL_JEOL,
    SPELL_KANG,
    WEAPON_GUN,
    WEAPON_SWORD,
)

JEOL_COOLDOWN_UI_WIDTH = 100
JEOL_COOLDOWN_UI_HEIGHT = 12
HUD_MARGIN = 20
HUD_PIP_WIDTH = 16
HUD_PIP_SPACING = 22
HUD_BAR_HEIGHT = 12
HUD_ROW_GAP = 10
HUD_SPIRIT_BOTTOM = CANVAS_HEIGHT - HUD_MARGIN - HUD_BAR_HEIGHT
HUD_ACTION_BOTTOM = HUD_SPIRIT_BOTTOM - HUD_ROW_GAP - HUD_BAR_HEIGHT
HUD_COOLDOWN_LEFT = HUD_MARGIN
HUD_GUN_MODE_LEFT = HUD_COOLDOWN_LEFT + JEOL_COOLDOWN_UI_WIDTH + 12
HUD_AMMO_LEFT = HUD_GUN_MODE_LEFT + HUD_PIP_WIDTH + 6
KANG_UI_WIDTH = 100
KANG_UI_HEIGHT = 12
KANG_UI_LEFT = HUD_MARGIN
KANG_UI_BOTTOM = HUD_ACTION_BOTTOM - HUD_ROW_GAP - KANG_UI_HEIGHT
MAP_SCREEN_COUNT = 3


class GameWorld:
    canvas_size = (1200, 900)
    map_width = CANVAS_WIDTH * MAP_SCREEN_COUNT

    def __init__(self):
        self.player = None
        self.targets = []
        self.projectiles = []
        self.spirit_mark = None
        self.camera_x = 0

    def initialize(self):
        self.player = Player()
        self.targets = [TrainingTarget(CANVAS_WIDTH * 2 / 3, FLOOR_HEIGHT)]
        self.projectiles = []
        self.spirit_mark = None
        self.camera_x = 0

    def handle_event(self, event):
        player = self._get_player()
        add_target = (
            event.type == SDL_KEYDOWN
            and event.key == SDLK_1
            and event.key not in player.pressed_keys
        )
        requested_attack = player.handle_event(event, self.camera_x)
        if requested_attack == WEAPON_SWORD:
            self._resolve_sword_attack(player)
        elif requested_attack == WEAPON_GUN:
            projectile = player.create_gun_projectile()
            if projectile is not None:
                self.projectiles.append(projectile)
        elif requested_attack == SPELL_JEOL:
            self._resolve_jeol(player)
        elif requested_attack == SPELL_KANG:
            player.activate_kang()
        elif add_target:
            self._add_training_target(player.aim_x, player.aim_y)
        self._update_camera(player)

    def update(self, delta_time):
        player = self._get_player()
        player.update(delta_time, self.map_width)
        self._update_camera(player)
        self._update_projectiles(delta_time)
        self._update_targets(delta_time)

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
            target.draw(self.camera_x)
        if self.spirit_mark is not None:
            mark_x, mark_y = self.spirit_mark
            half_mark = SPIRIT_MARK_SIZE / 2
            draw_rectangle(
                mark_x - self.camera_x - half_mark,
                mark_y - half_mark,
                mark_x - self.camera_x + half_mark,
                mark_y + half_mark,
                166,
                112,
                224,
                filled=True,
            )
        for projectile in self.projectiles:
            projectile.draw(self.camera_x)
        player = self._get_player()
        player.draw(self.camera_x)
        ammo_left = HUD_AMMO_LEFT
        for ammo_index in range(GUN_MAGAZINE_SIZE):
            color = (
                (236, 201, 102)
                if ammo_index < player.ammo
                else (64, 69, 76)
            )
            left = ammo_left + ammo_index * HUD_PIP_SPACING
            draw_rectangle(
                left,
                HUD_ACTION_BOTTOM,
                left + HUD_PIP_WIDTH,
                HUD_ACTION_BOTTOM + HUD_BAR_HEIGHT,
                *color,
                filled=True,
            )
        cooldown_ratio = min(
            max(
                1
                - player.jeol_cooldown_remaining
                / JEOL_COOLDOWN_DURATION,
                0,
            ),
            1,
        )
        cooldown_left = HUD_COOLDOWN_LEFT
        cooldown_bottom = HUD_ACTION_BOTTOM
        draw_rectangle(
            cooldown_left,
            cooldown_bottom,
            cooldown_left + JEOL_COOLDOWN_UI_WIDTH,
            cooldown_bottom + JEOL_COOLDOWN_UI_HEIGHT,
            64,
            69,
            76,
            filled=True,
        )
        kang_ratio = min(
            max(player.kang_time_remaining / KANG_DURATION, 0),
            1,
        )
        draw_rectangle(
            KANG_UI_LEFT,
            KANG_UI_BOTTOM,
            KANG_UI_LEFT + KANG_UI_WIDTH,
            KANG_UI_BOTTOM + KANG_UI_HEIGHT,
            64,
            69,
            76,
            filled=True,
        )
        kang_fill_width = KANG_UI_WIDTH * kang_ratio
        if kang_fill_width > 0:
            draw_rectangle(
                KANG_UI_LEFT,
                KANG_UI_BOTTOM,
                KANG_UI_LEFT + kang_fill_width,
                KANG_UI_BOTTOM + KANG_UI_HEIGHT,
                94,
                196,
                132,
                filled=True,
            )
        cooldown_fill_width = JEOL_COOLDOWN_UI_WIDTH * cooldown_ratio
        if cooldown_fill_width > 0:
            draw_rectangle(
                cooldown_left,
                cooldown_bottom,
                cooldown_left + cooldown_fill_width,
                cooldown_bottom + JEOL_COOLDOWN_UI_HEIGHT,
                168,
                222,
                255,
                filled=True,
            )
        for spirit_index in range(SPIRIT_MAX):
            color = (
                (166, 112, 224)
                if spirit_index < player.spirit
                else (64, 69, 76)
            )
            left = HUD_MARGIN + spirit_index * HUD_PIP_SPACING
            draw_rectangle(
                left,
                HUD_SPIRIT_BOTTOM,
                left + HUD_PIP_WIDTH,
                HUD_SPIRIT_BOTTOM + HUD_BAR_HEIGHT,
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
                HUD_GUN_MODE_LEFT,
                HUD_ACTION_BOTTOM,
                HUD_GUN_MODE_LEFT + HUD_PIP_WIDTH,
                HUD_ACTION_BOTTOM + HUD_BAR_HEIGHT,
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

    def _update_camera(self, player):
        camera_x = min(
            max(player.x - CANVAS_WIDTH / 2, 0),
            self.map_width - CANVAS_WIDTH,
        )
        if camera_x != self.camera_x:
            self.camera_x = camera_x
            player.set_camera_x(camera_x)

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
        mark_position = self.spirit_mark
        attack_segment = player.start_jeol(
            mark_position,
            world_width=self.map_width,
        )
        if attack_segment is None:
            return

        if player.jeol_mark_hit:
            self.spirit_mark = None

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
                if self._damage_target_with_sword(player, target):
                    player.jeol_cooldown_remaining = 0.0

    def _add_training_target(self, mouse_x, mouse_y):
        self.targets.append(
            TrainingTarget(mouse_x, mouse_y - TARGET_HEIGHT / 2)
        )

    def _update_targets(self, delta_time):
        player = self._get_player()
        for target in self.targets:
            if target.update(delta_time):
                player.gain_spirit()

    def _damage_target_with_sword(self, player, target):
        damage = (
            KANG_DAMAGE_MULTIPLIER
            if player.kang_time_remaining > 0
            else 1.0
        )
        target_defeated = target.take_damage(damage)
        if target_defeated:
            player.gain_spirit()
        elif player.kang_time_remaining > 0:
            target.apply_damage_over_time(
                KANG_DOT_DAMAGE_PER_SECOND,
                KANG_DOT_DURATION,
            )
        return target_defeated

    def _update_projectiles(self, delta_time):
        active_projectiles = []
        for projectile in self.projectiles:
            projectile.update(delta_time)

            if projectile.is_possessed:
                if not projectile.has_hit_target:
                    for target in self.targets:
                        if target.is_alive and rectangles_overlap(
                            projectile.bounds,
                            target.bounds,
                        ):
                            target.take_damage(1)
                            projectile.has_hit_target = True
                            break

                if projectile.has_reached_target or projectile.is_outside(
                    self.map_width,
                    CANVAS_HEIGHT,
                ):
                    self._place_spirit_mark(
                        projectile.target_x,
                        projectile.target_y,
                    )
                else:
                    active_projectiles.append(projectile)
                continue

            if projectile.is_outside(self.map_width, CANVAS_HEIGHT):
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

            if hit_target:
                continue

            if not hit_target:
                active_projectiles.append(projectile)

        self.projectiles = active_projectiles

    def _place_spirit_mark(self, x, y):
        self.spirit_mark = (
            min(max(x, 0), self.map_width),
            min(max(y, 0), CANVAS_HEIGHT),
        )
