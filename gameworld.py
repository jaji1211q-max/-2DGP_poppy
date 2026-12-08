from pico2d import SDL_KEYDOWN, SDLK_1, draw_rectangle

import map_structure
from combat import (
    SPIRIT_MARK_SIZE,
    TARGET_HEIGHT,
    PROJECTILE_SIZE,
    TrainingTarget,
    circle_overlaps_rectangle,
    rectangles_overlap,
    segment_intersects_rectangle,
)
from enemy import (
    ENEMY_MELEE,
    ENEMY_MELEE_DAMAGE,
    ENEMY_MISSILE_DAMAGE,
    ENEMY_MISSILE_SIZE,
    ENEMY_RANGED,
    Enemy,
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
    PLAYER_MAX_HEALTH,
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
HEALTH_UI_WIDTH = 120
HEALTH_UI_HEIGHT = 12
HEALTH_UI_LEFT = HUD_MARGIN
HEALTH_UI_BOTTOM = KANG_UI_BOTTOM - HUD_ROW_GAP - HEALTH_UI_HEIGHT


class GameWorld:
    canvas_size = (1200, 900)
    map_width = map_structure.MAP_WIDTH

    def __init__(self):
        self.player = None
        self.targets = []
        self.enemies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.camera_x = 0
        self.camera_y = 0

    def initialize(self):
        self.player = Player()
        self.player.x = map_structure.PLAYER_START_X
        self.player.y = map_structure.PLAYER_START_Y
        self.player.ground_y = map_structure.PLAYER_START_Y
        self.targets = [
            TrainingTarget(
                map_structure.TRAINING_TARGET_START_X,
                map_structure.TRAINING_TARGET_START_Y,
            )
        ]
        self.enemies = [
            Enemy(
                map_structure.MELEE_ENEMY_START_X,
                map_structure.MELEE_ENEMY_START_Y,
                ENEMY_MELEE,
            ),
            Enemy(
                map_structure.RANGED_ENEMY_START_X,
                map_structure.RANGED_ENEMY_START_Y,
                ENEMY_RANGED,
            ),
        ]
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.camera_x = 0
        self.camera_y = 0
        self._update_camera(self.player)
        self.player.aim_x = self.player.x + 200
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2
        self.player.mouse_x = self.player.aim_x - self.camera_x
        self.player.mouse_y = (
            CANVAS_HEIGHT - (self.player.aim_y - self.camera_y)
        )

    def handle_event(self, event):
        player = self._get_player()
        add_target = (
            event.type == SDL_KEYDOWN
            and event.key == SDLK_1
            and event.key not in player.pressed_keys
        )
        requested_attack = player.handle_event(
            event,
            self.camera_x,
            self.camera_y,
        )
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
        player.update(
            delta_time,
            self.map_width,
            map_structure.MAP_PLATFORMS,
            map_structure.MAP_TOP,
            map_structure.MAP_BOTTOM,
            map_regions=map_structure.MAP_REGIONS,
        )
        self._update_camera(player)
        self._update_enemy_projectiles(delta_time)
        self._update_enemies(delta_time, player)
        self._update_projectiles(delta_time)
        self._resolve_enemy_projectile_hits(player)
        self._update_targets(delta_time)

    def draw(self):
        draw_rectangle(
            0,
            0,
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
            13,
            22,
            24,
            filled=True,
        )
        map_structure.draw(self.camera_x, self.camera_y)
        for target in self.targets:
            target.draw(self.camera_x, self.camera_y)
        for enemy in self.enemies:
            enemy.draw(self.camera_x, self.camera_y)
        if self.spirit_mark is not None:
            mark_x, mark_y = self.spirit_mark
            half_mark = SPIRIT_MARK_SIZE / 2
            draw_rectangle(
                mark_x - self.camera_x - half_mark,
                mark_y - self.camera_y - half_mark,
                mark_x - self.camera_x + half_mark,
                mark_y - self.camera_y + half_mark,
                166,
                112,
                224,
                filled=True,
            )
        for projectile in self.projectiles:
            projectile.draw(self.camera_x, self.camera_y)
        for projectile in self.enemy_projectiles:
            projectile.draw(self.camera_x, self.camera_y)
        player = self._get_player()
        player.draw(self.camera_x, self.camera_y)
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
        draw_rectangle(
            HEALTH_UI_LEFT,
            HEALTH_UI_BOTTOM,
            HEALTH_UI_LEFT + HEALTH_UI_WIDTH,
            HEALTH_UI_BOTTOM + HEALTH_UI_HEIGHT,
            64,
            69,
            76,
            filled=True,
        )
        health_fill_width = HEALTH_UI_WIDTH * player.health / PLAYER_MAX_HEALTH
        if health_fill_width > 0:
            draw_rectangle(
                HEALTH_UI_LEFT,
                HEALTH_UI_BOTTOM,
                HEALTH_UI_LEFT + health_fill_width,
                HEALTH_UI_BOTTOM + HEALTH_UI_HEIGHT,
                220,
                76,
                82,
                filled=True,
            )

    def finalize(self):
        self.player = None
        self.targets.clear()
        self.enemies.clear()
        self.projectiles.clear()
        self.enemy_projectiles.clear()
        self.spirit_mark = None

    def _get_player(self):
        if self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player

    def _update_camera(self, player):
        camera_x = player.x - CANVAS_WIDTH / 2
        if camera_x != self.camera_x:
            self.camera_x = camera_x
            player.set_camera_x(camera_x)
        camera_y = player.y + PLAYER_HEIGHT / 2 - CANVAS_HEIGHT / 2
        if camera_y != self.camera_y:
            self.camera_y = camera_y
            player.set_camera_y(camera_y)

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
        for enemy in self.enemies:
            if not enemy.is_alive:
                continue
            if player.sword_attack_circle is not None:
                is_hit = circle_overlaps_rectangle(
                    player.sword_attack_circle,
                    enemy.bounds,
                )
            else:
                is_hit = rectangles_overlap(attack_bounds, enemy.bounds)
            if is_hit:
                if not enemy.try_parry():
                    self._damage_enemy(player, enemy)

    def _resolve_jeol(self, player):
        mark_position = self.spirit_mark
        attack_segment = player.start_jeol(
            mark_position,
            world_width=self.map_width,
            world_bottom=map_structure.MAP_BOTTOM,
            world_top=map_structure.MAP_TOP,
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
        for enemy in self.enemies:
            if not enemy.is_alive:
                continue
            left, bottom, right, top = enemy.bounds
            expanded_bounds = (
                left - PLAYER_WIDTH / 2,
                bottom - PLAYER_HEIGHT / 2,
                right + PLAYER_WIDTH / 2,
                top + PLAYER_HEIGHT / 2,
            )
            if segment_intersects_rectangle(start, end, expanded_bounds):
                if self._damage_enemy(player, enemy):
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
            start = (projectile.x, projectile.y)
            projectile.update(delta_time)
            if self._parry_enemy_projectile(
                start,
                (projectile.x, projectile.y),
            ):
                continue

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
                    if not projectile.has_hit_target:
                        for enemy in self.enemies:
                            if enemy.is_alive and rectangles_overlap(
                                projectile.bounds,
                                enemy.bounds,
                            ):
                                self._damage_enemy(
                                    self._get_player(),
                                    enemy,
                                )
                                projectile.has_hit_target = True
                                break

                if projectile.has_reached_target or projectile.is_outside(
                    self.map_width,
                    map_structure.MAP_TOP,
                    map_structure.MAP_BOTTOM,
                ):
                    self._place_spirit_mark(
                        projectile.target_x,
                        projectile.target_y,
                    )
                else:
                    active_projectiles.append(projectile)
                continue

            if projectile.is_outside(
                self.map_width,
                map_structure.MAP_TOP,
                map_structure.MAP_BOTTOM,
            ):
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
                for enemy in self.enemies:
                    if enemy.is_alive and rectangles_overlap(
                        projectile.bounds,
                        enemy.bounds,
                    ):
                        self._damage_enemy(
                            self._get_player(),
                            enemy,
                        )
                        hit_target = True
                        break

            if hit_target:
                continue

            if not hit_target:
                active_projectiles.append(projectile)

        self.projectiles = active_projectiles

    def _parry_enemy_projectile(self, projectile_start, projectile_end):
        half_width = (PROJECTILE_SIZE + ENEMY_MISSILE_SIZE) / 2
        collision_bounds = (
            -half_width,
            -half_width,
            half_width,
            half_width,
        )
        for missile in self.enemy_projectiles:
            if missile.is_reflected:
                continue
            relative_start = (
                projectile_start[0] - missile.previous_x,
                projectile_start[1] - missile.previous_y,
            )
            relative_end = (
                projectile_end[0] - missile.x,
                projectile_end[1] - missile.y,
            )
            if segment_intersects_rectangle(
                relative_start,
                relative_end,
                collision_bounds,
            ):
                missile.reflect()
                return True
        return False

    def _place_spirit_mark(self, x, y):
        self.spirit_mark = (
            min(max(x, 0), self.map_width),
            min(max(y, map_structure.MAP_BOTTOM), map_structure.MAP_TOP),
        )

    def _update_enemies(self, delta_time, player):
        for enemy in self.enemies:
            if enemy.update_damage_over_time(delta_time):
                player.gain_spirit()
                continue
            missile, melee_hit = enemy.update(
                delta_time,
                player.x,
                player.bounds,
                self.map_width,
            )
            if missile is not None:
                self.enemy_projectiles.append(missile)
            if melee_hit:
                player.take_damage(ENEMY_MELEE_DAMAGE)

    def _update_enemy_projectiles(self, delta_time):
        for projectile in self.enemy_projectiles:
            projectile.update(delta_time)

    def _resolve_enemy_projectile_hits(self, player):
        active_projectiles = []
        missile_radius = ENEMY_MISSILE_SIZE / 2
        for projectile in self.enemy_projectiles:
            start = (projectile.previous_x, projectile.previous_y)
            end = (projectile.x, projectile.y)
            hit_platform = any(
                segment_intersects_rectangle(
                    start,
                    end,
                    (
                        left - missile_radius,
                        surface_y - missile_radius,
                        right + missile_radius,
                        surface_y + missile_radius,
                    ),
                )
                for left, right, surface_y in map_structure.MAP_PLATFORMS
            )
            if hit_platform or projectile.is_outside_regions(
                map_structure.MAP_REGIONS
            ):
                continue

            if projectile.is_reflected:
                enemy = projectile.source_enemy
                if enemy.is_alive:
                    left, bottom, right, top = enemy.bounds
                    enemy_bounds = (
                        left - missile_radius,
                        bottom - missile_radius,
                        right + missile_radius,
                        top + missile_radius,
                    )
                    if segment_intersects_rectangle(start, end, enemy_bounds):
                        self._damage_enemy(
                            player,
                            enemy,
                            ENEMY_MISSILE_DAMAGE,
                        )
                        continue
            else:
                left, bottom, right, top = player.bounds
                player_bounds = (
                    left - missile_radius,
                    bottom - missile_radius,
                    right + missile_radius,
                    top + missile_radius,
                )
                if segment_intersects_rectangle(start, end, player_bounds):
                    player.take_damage(ENEMY_MISSILE_DAMAGE)
                    continue

            if not projectile.is_outside(
                self.map_width,
                map_structure.MAP_TOP,
                map_structure.MAP_BOTTOM,
            ):
                active_projectiles.append(projectile)
        self.enemy_projectiles = active_projectiles

    def _damage_enemy(self, player, enemy, base_damage=1.0):
        damage = (
            base_damage * KANG_DAMAGE_MULTIPLIER
            if player.kang_time_remaining > 0
            else base_damage
        )
        enemy_defeated = enemy.take_damage(damage)
        if enemy_defeated:
            player.gain_spirit()
        elif player.kang_time_remaining > 0:
            enemy.apply_damage_over_time(
                KANG_DOT_DAMAGE_PER_SECOND,
                KANG_DOT_DURATION,
            )
        return enemy_defeated
