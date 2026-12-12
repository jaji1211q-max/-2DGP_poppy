from math import exp
import random
from collections import Counter

from pico2d import (
    SDL_KEYDOWN,
    SDLK_1,
    SDLK_2,
    SDLK_3,
    draw_circle,
    draw_rectangle,
)

import hud
import map_structure
import tutorial_map
import skull
from sprites import (
    WORLD_ZOOM,
    alpha_blending,
    draw_translucent_rectangle,
    world_zoom,
)
from tutorial import Tutorial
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
    KANG_DAMAGE_MULTIPLIER,
    KANG_DOT_DAMAGE_PER_SECOND,
    KANG_DOT_DURATION,
    Player,
    PLAYER_HEIGHT,
    PLAYER_SPRITE_HEIGHT,
    PLAYER_SPRITE_WIDTH,
    PLAYER_WIDTH,
    VIEW_HEIGHT,
    VIEW_WIDTH,
    BOOM_DAMAGE,
    BOOM_EFFECT_DURATION,
    BOOM_RADIUS,
    SPELL_BOOM,
    SPELL_FULL_RELOAD,
    SPELL_JEOL,
    SPELL_KANG,
    WEAPON_GUN,
    WEAPON_SWORD,
)

# Camera: eases toward the player instead of locking onto them, looks a
# little ahead in the facing direction, and only follows jumps vertically
# once the player leaves a band above the last ground they stood on.
CAMERA_FOLLOW_RATE_X = 7.0
CAMERA_FOLLOW_RATE_Y = 5.0
CAMERA_LOOK_AHEAD = 90.0
CAMERA_LOOK_AHEAD_RATE = 2.5
CAMERA_AIR_MARGIN = 150.0

# Hit feel: (hit-stop seconds, shake strength in px, shake seconds).
FEEDBACK_HIT = (0.05, 4.0, 0.12)
FEEDBACK_KILL = (0.09, 7.0, 0.2)
FEEDBACK_PARRY = (0.12, 8.0, 0.22)
FEEDBACK_JEOL = (0.07, 6.0, 0.18)
FEEDBACK_BOOM = (0.08, 12.0, 0.3)
FEEDBACK_PLAYER_HURT = (0.08, 10.0, 0.3)

# Walking into the right end of the last sewer room starts the boss fight.
BOSS_GATE_MARGIN = 80
BOSS_TRANSITION_DURATION = 1.0


def _fit_view(start, low, high, view_size):
    """Clamp a view [start, start + view_size] inside [low, high], or centre
    it when the span is smaller than the view."""
    if high - low <= view_size:
        return (low + high) / 2 - view_size / 2
    return min(max(start, low), high - view_size)


class GameWorld:
    canvas_size = (1200, 900)

    def __init__(self):
        self.player = None
        self.targets = []
        self.enemies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.boom_effects = []
        self.stage = map_structure
        self.tutorial = None
        self.stats = Counter()
        self.camera_x = 0
        self.camera_y = 0
        self.battle = None
        self.battle_rng = None
        self.transition_time = None
        self.camera_look_ahead = 0.0
        self.camera_anchor_y = 0.0
        # Requested freeze for hit-stop; the Game consumes it (see game.py).
        self.hitstop_request = 0.0
        self.shake_strength = 0.0
        self.shake_time_remaining = 0.0
        self.shake_duration = 0.0
        self.shake_rng = random.Random()

    # --- current map (sewer stage or boss arena) ---------------------------
    @property
    def map_width(self):
        if self.battle is not None:
            return skull.ARENA_WIDTH
        return self.stage.MAP_WIDTH

    @property
    def map_platforms(self):
        if self.battle is not None:
            return skull.ARENA_PLATFORMS
        return self.stage.MAP_PLATFORMS

    @property
    def map_regions(self):
        if self.battle is not None:
            return skull.ARENA_REGIONS
        return self.stage.MAP_REGIONS

    @property
    def map_top(self):
        if self.battle is not None:
            return skull.ARENA_TOP
        return self.stage.MAP_TOP

    @property
    def map_bottom(self):
        if self.battle is not None:
            return skull.ARENA_BOTTOM
        return self.stage.MAP_BOTTOM

    def initialize(self, tutorial=False):
        """Start the sewer stage, or the tutorial room when ``tutorial``."""
        self.stage = tutorial_map if tutorial else map_structure
        self.tutorial = Tutorial() if tutorial else None
        self.stats = Counter()
        self.player = Player()
        self.player.x = self.stage.PLAYER_START_X
        self.player.y = self.stage.PLAYER_START_Y
        self.player.ground_y = self.stage.PLAYER_START_Y
        self.targets = []
        self.enemies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.spirit_mark = None
        self.boom_effects = []
        self.battle = None
        self.transition_time = None
        if not tutorial:
            self.targets.append(
                TrainingTarget(
                    map_structure.TRAINING_TARGET_START_X,
                    map_structure.TRAINING_TARGET_START_Y,
                )
            )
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
        self.hitstop_request = 0.0
        self.shake_time_remaining = 0.0
        self._update_camera(self.player)
        self.player.aim_x = self.player.x + 200
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2
        self.player.mouse_x = (
            self.player.aim_x - self.camera_x
        ) * WORLD_ZOOM
        self.player.mouse_y = CANVAS_HEIGHT - (
            self.player.aim_y - self.camera_y
        ) * WORLD_ZOOM

    def handle_event(self, event):
        player = self._get_player()
        if self.tutorial is not None and self.tutorial.handle_event(
            self, event
        ):
            return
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
        elif requested_attack == SPELL_BOOM:
            self._resolve_boom(player)
        elif requested_attack == SPELL_FULL_RELOAD:
            player.activate_full_reload()
        elif add_target:
            self._add_training_target(player.aim_x, player.aim_y)
        elif spawn_type is not None:
            self.spawn_enemy(spawn_type, player.aim_x, player.aim_y)

    def update(self, delta_time):
        self._update_world(delta_time)
        if self.tutorial is not None and self.player is not None:
            self.tutorial.update(self, delta_time)

    def _update_world(self, delta_time):
        player = self._get_player()
        if self.transition_time is not None:
            self._update_transition(delta_time)
            return
        health_before = player.health
        player.update(
            delta_time,
            self.map_width,
            self.map_platforms,
            self.map_top,
            self.map_bottom,
            map_regions=self.map_regions,
        )
        self._update_camera(player, delta_time)
        self.update_effects(delta_time)
        hud.update_hud(
            player,
            delta_time,
            self.player_screen_bounds(player),
        )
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
        if player.health < health_before:
            self.add_feedback(FEEDBACK_PLAYER_HURT)

    def draw(self, show_cursor=True):
        camera_x, camera_y = self.render_camera()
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
        player = self._get_player()
        with world_zoom():
            self._draw_world(player, camera_x, camera_y)
        if self.battle is not None:
            self.battle.draw_hud(CANVAS_WIDTH, CANVAS_HEIGHT)
        hud.draw_hud(
            player,
            show_cursor=show_cursor,
            has_mark=self.spirit_mark is not None,
        )
        if self.tutorial is not None:
            self.tutorial.draw(self)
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

    def _draw_world(self, player, camera_x, camera_y):
        """Everything in world units, drawn magnified by WORLD_ZOOM."""
        if self.battle is not None:
            skull.draw_arena(camera_x, camera_y)
            self.battle.draw_ground(camera_x, camera_y)
        else:
            self.stage.draw(camera_x, camera_y)
        for target in self.targets:
            target.draw(camera_x, camera_y)
        for enemy in self.enemies:
            enemy.draw(camera_x, camera_y)
        self._draw_boom_effects(camera_x, camera_y)
        if self.spirit_mark is not None:
            mark_x, mark_y = self.spirit_mark
            half_mark = SPIRIT_MARK_SIZE / 2
            draw_rectangle(
                mark_x - camera_x - half_mark,
                mark_y - camera_y - half_mark,
                mark_x - camera_x + half_mark,
                mark_y - camera_y + half_mark,
                166,
                112,
                224,
                filled=True,
            )
        for projectile in self.projectiles:
            projectile.draw(camera_x, camera_y)
        for projectile in self.enemy_projectiles:
            projectile.draw(camera_x, camera_y)
        player.draw(camera_x, camera_y)
        if self.battle is not None:
            self.battle.draw_air(camera_x, camera_y)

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
        if self.tutorial is not None:
            return False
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

    def refresh_camera(self):
        self._update_camera(self._get_player())

    def _get_player(self):
        if self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player

    def _update_camera(self, player, delta_time=None):
        """Ease the camera toward the player; ``delta_time=None`` snaps."""
        snap = delta_time is None
        look_ahead_target = CAMERA_LOOK_AHEAD * player.facing_direction
        if snap:
            self.camera_look_ahead = look_ahead_target
            self.camera_anchor_y = player.y
        else:
            self.camera_look_ahead += (
                look_ahead_target - self.camera_look_ahead
            ) * (1 - exp(-CAMERA_LOOK_AHEAD_RATE * delta_time))
            if player.is_grounded or player.y < self.camera_anchor_y:
                self.camera_anchor_y = player.y
            elif player.y > self.camera_anchor_y + CAMERA_AIR_MARGIN:
                self.camera_anchor_y = player.y - CAMERA_AIR_MARGIN

        target_x = player.x - VIEW_WIDTH / 2 + self.camera_look_ahead
        target_y = (
            self.camera_anchor_y + PLAYER_HEIGHT / 2 - VIEW_HEIGHT / 2
        )
        # Keep the view inside the player's room so the empty space around
        # the map never shows; a room smaller than the view is centred.
        room = self._camera_room(player)
        if room is not None:
            left, right, bottom, top = room
            target_x = _fit_view(target_x, left, right, VIEW_WIDTH)
            target_y = _fit_view(target_y, bottom, top, VIEW_HEIGHT)

        if snap:
            camera_x, camera_y = target_x, target_y
        else:
            camera_x = self.camera_x + (target_x - self.camera_x) * (
                1 - exp(-CAMERA_FOLLOW_RATE_X * delta_time)
            )
            camera_y = self.camera_y + (target_y - self.camera_y) * (
                1 - exp(-CAMERA_FOLLOW_RATE_Y * delta_time)
            )
        if camera_x != self.camera_x:
            self.camera_x = camera_x
            player.set_camera_x(camera_x)
        if camera_y != self.camera_y:
            self.camera_y = camera_y
            player.set_camera_y(camera_y)

    def player_screen_bounds(self, player):
        """Where the player's sprite is on screen (for HUD fading)."""
        half_width = PLAYER_SPRITE_WIDTH / 2
        return (
            (player.x - half_width - self.camera_x) * WORLD_ZOOM,
            (player.y - self.camera_y) * WORLD_ZOOM,
            (player.x + half_width - self.camera_x) * WORLD_ZOOM,
            (player.y + PLAYER_SPRITE_HEIGHT - self.camera_y) * WORLD_ZOOM,
        )

    def _camera_room(self, player):
        """The map room the player's body is in (None if outside all)."""
        if self.battle is not None:
            # The boss arena is one picture: frame the whole image.
            return (0.0, skull.ARENA_WIDTH, skull.ARENA_BOTTOM, skull.ARENA_TOP)
        camera_bounds = getattr(self.stage, "CAMERA_BOUNDS", None)
        if camera_bounds is not None:
            return camera_bounds
        center_y = player.y + PLAYER_HEIGHT / 2
        rooms = [
            room
            for room in self.map_regions
            if room[0] <= player.x <= room[1] and room[2] <= center_y <= room[3]
        ]
        if not rooms:
            return None
        # On a shared edge prefer the room the player stands in.
        return min(rooms, key=lambda room: room[2] > player.y)

    # --- hit feel --------------------------------------------------------------
    def add_feedback(self, feedback):
        hitstop, strength, duration = feedback
        self.hitstop_request = max(self.hitstop_request, hitstop)
        if strength >= self.shake_strength * (
            self.shake_time_remaining / self.shake_duration
            if self.shake_duration
            else 0
        ):
            self.shake_strength = strength
            self.shake_duration = duration
            self.shake_time_remaining = duration

    def take_hitstop(self):
        """Return (and clear) the freeze time requested since last call."""
        hitstop = self.hitstop_request
        self.hitstop_request = 0.0
        return hitstop

    def update_effects(self, delta_time):
        self.shake_time_remaining = max(
            0.0, self.shake_time_remaining - delta_time
        )
        for effect in self.boom_effects:
            effect[2] += delta_time
        self.boom_effects = [
            effect
            for effect in self.boom_effects
            if effect[2] < BOOM_EFFECT_DURATION
        ]

    def render_camera(self):
        """Camera position for drawing: the real camera plus screen shake."""
        # Whole pixels, so the map and sprites never wobble against each
        # other while the camera eases.
        if self.shake_time_remaining <= 0 or self.shake_duration <= 0:
            return round(self.camera_x), round(self.camera_y)
        amount = self.shake_strength * (
            self.shake_time_remaining / self.shake_duration
        ) ** 2
        return (
            round(self.camera_x + self.shake_rng.uniform(-amount, amount)),
            round(self.camera_y + self.shake_rng.uniform(-amount, amount)),
        )

    def _resolve_sword_attack(self, player):
        attack_bounds = player.start_sword_attack()
        if attack_bounds is None:
            return
        hit_something = False
        parried = False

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
                hit_something = True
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
                hit_something = True
                if enemy.try_parry():
                    parried = True
                else:
                    self._damage_enemy(player, enemy)
        if self.battle is not None and self.battle.parry_with_sword(
            attack_bounds,
            player.sword_attack_circle,
        ):
            parried = True
        if hit_something:
            self.stats["sword_hits"] += 1
            if player.kang_time_remaining > 0:
                self.stats["kang_hits"] += 1
        if parried:
            self.add_feedback(FEEDBACK_PARRY)
        elif hit_something:
            self.add_feedback(FEEDBACK_HIT)

    def _resolve_jeol(self, player):
        mark_position = self.spirit_mark
        attack_segment = player.start_jeol(
            mark_position,
            world_width=self.map_width,
            world_bottom=self.map_bottom,
            world_top=self.map_top,
            map_regions=self.map_regions,
        )
        if attack_segment is None:
            return

        if player.jeol_mark_hit:
            self.spirit_mark = None

        start, end = attack_segment
        hit_something = False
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
                hit_something = True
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
                hit_something = True
                if self._damage_enemy(player, enemy):
                    player.jeol_cooldown_remaining = 0.0
        if hit_something:
            self.stats["jeol_hits"] += 1
            self.add_feedback(FEEDBACK_JEOL)

    def _resolve_boom(self, player):
        """붐: blow up the 창귀 mark, hurting everything around it."""
        if self.spirit_mark is None:
            return False
        mark_x, mark_y = self.spirit_mark
        self.spirit_mark = None
        blast = (mark_x, mark_y, BOOM_RADIUS)
        hits = 0
        for target in self.targets:
            if target.is_alive and circle_overlaps_rectangle(
                blast, target.bounds
            ):
                target.take_damage(BOOM_DAMAGE)
                hits += 1
        for enemy in list(self.enemies):
            if enemy.is_alive and circle_overlaps_rectangle(
                blast, enemy.bounds
            ):
                self._damage_enemy(player, enemy, BOOM_DAMAGE)
                hits += 1
        if hits:
            self.stats["boom_hits"] += 1
        self.boom_effects.append([mark_x, mark_y, 0.0])
        self.add_feedback(FEEDBACK_BOOM)
        return True

    def _draw_boom_effects(self, camera_x, camera_y):
        if not self.boom_effects:
            return
        with alpha_blending():
            for x, y, time in self.boom_effects:
                progress = min(time / BOOM_EFFECT_DURATION, 1.0)
                fade = 1.0 - progress
                radius = BOOM_RADIUS * (0.35 + 0.65 * progress)
                center_x, center_y = x - camera_x, y - camera_y
                draw_circle(
                    center_x, center_y, int(radius * 0.6),
                    200, 150, 255, int(150 * fade), filled=True,
                )
                for offset in (0, 2, 4):
                    draw_circle(
                        center_x, center_y, int(radius - offset),
                        235, 210, 255, int(255 * fade),
                    )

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
        self.stats["dummies_spawned"] += 1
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
            self.stats["dummies_killed"] += 1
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
                            target.take_damage(projectile.damage)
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
                                    projectile.damage,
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
                    target.take_damage(projectile.damage)
                    self.stats["gun_hits"] += 1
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
                            projectile.damage,
                        )
                        self.stats["gun_hits"] += 1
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
        self.stats["marks_placed"] += 1
        self.spirit_mark = (
            min(max(x, 0), self.map_width),
            min(max(y, self.map_bottom), self.map_top),
        )

    def _update_enemies(self, delta_time, player):
        for enemy in self.enemies:
            if getattr(enemy, "hit_flash_time", 0) > 0:
                enemy.hit_flash_time = max(
                    0.0, enemy.hit_flash_time - delta_time
                )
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
            self.add_feedback(FEEDBACK_KILL)
            player.gain_spirit(getattr(enemy, "spirit_reward", 1))
        elif player.kang_time_remaining > 0:
            enemy.apply_damage_over_time(
                KANG_DOT_DAMAGE_PER_SECOND,
                KANG_DOT_DURATION,
            )
        return enemy_defeated
