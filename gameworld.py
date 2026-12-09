from pico2d import SDL_KEYDOWN, SDLK_1, SDLK_2, SDLK_3, draw_rectangle

import hud
import map_structure
import skull
from sprites import draw_translucent_rectangle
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
    ENEMY_WIDTH,
    Enemy,
)

# Debug keys: spawn an enemy on the platform under the mouse cursor.
SPAWN_ENEMY_KEYS = {SDLK_2: ENEMY_MELEE, SDLK_3: ENEMY_RANGED}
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
# The 창귀 portrait / 착란 / HP block (hud.py) sits in the corner; the
# resource rows below it.
HUD_SPIRIT_BOTTOM = hud.PORTRAIT_BOTTOM - HUD_ROW_GAP - HUD_BAR_HEIGHT
HUD_ACTION_BOTTOM = HUD_SPIRIT_BOTTOM - HUD_ROW_GAP - HUD_BAR_HEIGHT
HUD_COOLDOWN_LEFT = HUD_MARGIN
HUD_GUN_MODE_LEFT = HUD_COOLDOWN_LEFT + JEOL_COOLDOWN_UI_WIDTH + 12
HUD_AMMO_LEFT = HUD_GUN_MODE_LEFT + HUD_PIP_WIDTH + 6
KANG_UI_WIDTH = 100
KANG_UI_HEIGHT = 12
KANG_UI_LEFT = HUD_MARGIN
KANG_UI_BOTTOM = HUD_ACTION_BOTTOM - HUD_ROW_GAP - KANG_UI_HEIGHT
# Walking into the right end of the last sewer room starts the boss fight.
BOSS_GATE_MARGIN = 80
BOSS_TRANSITION_DURATION = 1.0


class GameWorld:
    canvas_size = (1200, 900)

    def __init__(self):
        self.player = None
        self.targets = []
        self.enemies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.camera_x = 0
        self.camera_y = 0
        self.battle = None
        self.battle_rng = None
        self.transition_time = None

    # --- current map (sewer stage or boss arena) ---------------------------
    @property
    def map_width(self):
        if self.battle is not None:
            return skull.ARENA_WIDTH
        return map_structure.MAP_WIDTH

    @property
    def map_platforms(self):
        if self.battle is not None:
            return skull.ARENA_PLATFORMS
        return map_structure.MAP_PLATFORMS

    @property
    def map_regions(self):
        if self.battle is not None:
            return skull.ARENA_REGIONS
        return map_structure.MAP_REGIONS

    @property
    def map_top(self):
        if self.battle is not None:
            return skull.ARENA_TOP
        return map_structure.MAP_TOP

    @property
    def map_bottom(self):
        if self.battle is not None:
            return skull.ARENA_BOTTOM
        return map_structure.MAP_BOTTOM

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
        self.enemies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.battle = None
        self.transition_time = None
        self.spawn_enemy(
            ENEMY_MELEE,
            map_structure.MELEE_ENEMY_START_X,
            map_structure.MELEE_ENEMY_START_Y,
        )
        self.spawn_enemy(
            ENEMY_RANGED,
            map_structure.RANGED_ENEMY_START_X,
            map_structure.RANGED_ENEMY_START_Y,
        )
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
        is_new_key_press = (
            event.type == SDL_KEYDOWN
            and event.key not in player.pressed_keys
        )
        add_target = is_new_key_press and event.key == SDLK_1
        spawn_type = (
            SPAWN_ENEMY_KEYS.get(event.key) if is_new_key_press else None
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
        elif spawn_type is not None:
            self.spawn_enemy(spawn_type, player.aim_x, player.aim_y)
        self._update_camera(player)

    def update(self, delta_time):
        player = self._get_player()
        if self.transition_time is not None:
            self._update_transition(delta_time)
            return
        player.update(
            delta_time,
            self.map_width,
            self.map_platforms,
            self.map_top,
            self.map_bottom,
            map_regions=self.map_regions,
        )
        self._update_camera(player)
        if self.battle is None and self._reached_boss_gate(player):
            self.transition_time = 0.0
            return
        if self.battle is not None:
            self.battle.update(
                delta_time,
                player,
                lambda enemy, damage: self._damage_enemy(
                    player,
                    enemy,
                    damage,
                ),
            )
            self.enemies = self.battle.enemies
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
        if self.battle is not None:
            skull.draw_arena(self.camera_x, self.camera_y)
            self.battle.draw_ground(self.camera_x, self.camera_y)
        else:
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
        if self.battle is not None:
            self.battle.draw_air(self.camera_x, self.camera_y)
            self.battle.draw_hud(CANVAS_WIDTH, CANVAS_HEIGHT)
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
        hud.draw_player_status(player)
        if self.transition_time is not None:
            half = BOSS_TRANSITION_DURATION / 2
            progress = (
                self.transition_time / half
                if self.transition_time < half
                else 1 - (self.transition_time - half) / half
            )
            draw_translucent_rectangle(
                0,
                0,
                CANVAS_WIDTH,
                CANVAS_HEIGHT,
                0,
                0,
                0,
                int(255 * min(max(progress, 0), 1)),
            )

    def finalize(self):
        self.player = None
        self.targets.clear()
        self.enemies.clear()
        self.projectiles.clear()
        self.enemy_projectiles.clear()
        self.spirit_mark = None
        self.battle = None
        self.transition_time = None

    # --- boss fight ----------------------------------------------------------
    def _reached_boss_gate(self, player):
        return (
            player.x >= map_structure.MAP_WIDTH - BOSS_GATE_MARGIN
            and player.y < map_structure.SEWER_03_HORIZONTAL_TOP
        )

    def _update_transition(self, delta_time):
        half = BOSS_TRANSITION_DURATION / 2
        previous = self.transition_time
        self.transition_time += delta_time
        if previous < half <= self.transition_time and self.battle is None:
            self.start_boss_battle()
        if self.transition_time >= BOSS_TRANSITION_DURATION:
            if self.battle is None:
                self.start_boss_battle()
            self.transition_time = None

    def start_boss_battle(self):
        """Switch to the boss arena and start the Skull fight."""
        player = self._get_player()
        self.battle = skull.SkullBattle(self.battle_rng)
        player.x = skull.ARENA_PLAYER_START_X
        player.y = skull.ARENA_FLOOR_Y
        player.ground_y = skull.ARENA_FLOOR_Y
        player.vertical_velocity = 0.0
        player.jump_count = 0
        player.is_grounded = True
        player.facing_direction = 1
        self.targets = []
        self.enemies = self.battle.enemies
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self._update_camera(player)

    def _get_player(self):
        if self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player

    def _update_camera(self, player):
        camera_x = player.x - CANVAS_WIDTH / 2
        if self.battle is not None:
            camera_x = min(
                max(camera_x, 0),
                max(skull.ARENA_WIDTH - CANVAS_WIDTH, 0),
            )
        if camera_x != self.camera_x:
            self.camera_x = camera_x
            player.set_camera_x(camera_x)
        camera_y = player.y + PLAYER_HEIGHT / 2 - CANVAS_HEIGHT / 2
        if self.battle is not None:
            camera_y = (skull.ARENA_BOTTOM + skull.ARENA_TOP) / 2 - (
                CANVAS_HEIGHT / 2
            )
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
        if self.battle is not None:
            self.battle.parry_with_sword(
                attack_bounds,
                player.sword_attack_circle,
            )

    def _resolve_jeol(self, player):
        mark_position = self.spirit_mark
        attack_segment = player.start_jeol(
            mark_position,
            world_width=self.map_width,
            world_bottom=self.map_bottom,
            world_top=self.map_top,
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

    def spawn_enemy(self, enemy_type, x, y):
        """Put an enemy on the highest platform at or below (x, y).

        Returns the enemy, or None when there is no platform under x.
        """
        platform = self._platform_below(x, y)
        if platform is None:
            return None
        left, right, surface_y = platform
        walk_left = min(left + ENEMY_WIDTH / 2, (left + right) / 2)
        walk_right = max(right - ENEMY_WIDTH / 2, (left + right) / 2)
        enemy = Enemy(min(max(x, walk_left), walk_right), surface_y, enemy_type)
        enemy.walk_range = (walk_left, walk_right)
        if self.battle is not None:
            self.battle.extra_enemies.append(enemy)
            self.enemies = self.battle.enemies
        else:
            self.enemies.append(enemy)
        return enemy

    def _platform_below(self, x, y):
        covering = [
            platform
            for platform in self.map_platforms
            if platform[0] <= x <= platform[1]
        ]
        below = [platform for platform in covering if platform[2] <= y]
        if below:
            return max(below, key=lambda platform: platform[2])
        if covering:
            return min(covering, key=lambda platform: platform[2])
        return None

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
                    self.map_top,
                    self.map_bottom,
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
                self.map_top,
                self.map_bottom,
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
        if self.battle is not None and self.battle.parry_with_shot(
            projectile_start,
            projectile_end,
        ):
            return True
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
            min(max(y, self.map_bottom), self.map_top),
        )

    def _update_enemies(self, delta_time, player):
        for enemy in self.enemies:
            if enemy.update_damage_over_time(delta_time):
                player.gain_spirit(getattr(enemy, "spirit_reward", 1))
                continue
            if getattr(enemy, "is_battle_entity", False):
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
                for left, right, surface_y in self.map_platforms
            )
            if hit_platform or projectile.is_outside_regions(
                self.map_regions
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
                self.map_top,
                self.map_bottom,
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
            player.gain_spirit(getattr(enemy, "spirit_reward", 1))
        elif player.kang_time_remaining > 0:
            enemy.apply_damage_over_time(
                KANG_DOT_DAMAGE_PER_SECOND,
                KANG_DOT_DURATION,
            )
        return enemy_defeated
