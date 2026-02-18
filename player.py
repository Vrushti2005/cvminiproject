"""
player.py — Player class for the endless runner game.

City theme: Kid in red hoodie, blue jeans, red sneakers.
Viewed from behind, running forward (upward on screen).
"""

import pygame
import math

# ---------------------------------------------------------------------------
# Screen & Lane constants
# ---------------------------------------------------------------------------
SCREEN_WIDTH = 450
SCREEN_HEIGHT = 750

LANE_X = [SCREEN_WIDTH // 4, SCREEN_WIDTH // 2, 3 * SCREEN_WIDTH // 4]
LANE_COUNT = 3

PLAYER_GROUND_Y = SCREEN_HEIGHT - 120

PLAYER_WIDTH = 44
PLAYER_HEIGHT = 64
DUCK_HEIGHT = 32

JUMP_VELOCITY = -15
GRAVITY = 0.85

LANE_SWITCH_SPEED = 14


class Player:
    """City kid runner with cartoon style."""

    def __init__(self):
        self.lane = 1
        self.target_x = float(LANE_X[self.lane])
        self.x = float(LANE_X[self.lane])
        self.y = float(PLAYER_GROUND_Y)

        self.width = PLAYER_WIDTH
        self.height = PLAYER_HEIGHT

        self.vel_y = 0.0
        self.is_jumping = False
        self.jump_offset = 0.0
        self.is_ducking = False
        self.has_shield = False

        # City kid colours
        self.color_hair = (80, 50, 30)
        self.color_hair_light = (110, 70, 40)
        self.color_skin = (240, 200, 165)
        self.color_skin_dark = (215, 175, 140)
        self.color_hoodie = (220, 50, 50)
        self.color_hoodie_dark = (180, 35, 35)
        self.color_hoodie_light = (240, 80, 80)
        self.color_jeans = (60, 90, 160)
        self.color_jeans_dark = (45, 70, 130)
        self.color_shoes = (220, 55, 55)
        self.color_shoes_sole = (240, 240, 240)
        self.color_shoes_dark = (180, 40, 40)

        self.anim_timer = 0
        self._trail: list[tuple[float, float, int]] = []

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self._switch_lane(-1)
            elif event.key == pygame.K_RIGHT:
                self._switch_lane(1)
            elif event.key == pygame.K_UP and not self.is_jumping:
                self._jump()
            elif event.key == pygame.K_DOWN and not self.is_ducking:
                self._set_ducking(True)
        elif event.type == pygame.KEYUP:
            if event.key == pygame.K_DOWN and self.is_ducking:
                self._set_ducking(False)

    def update(self):
        dx = self.target_x - self.x
        if abs(dx) < LANE_SWITCH_SPEED:
            self.x = self.target_x
        else:
            self.x += LANE_SWITCH_SPEED if dx > 0 else -LANE_SWITCH_SPEED

        if self.is_jumping:
            self.jump_offset += self.vel_y
            self.vel_y += GRAVITY
            if self.jump_offset >= 0:
                self.jump_offset = 0.0
                self.vel_y = 0.0
                self.is_jumping = False

        self.anim_timer += 1

        draw_y = self.y + self.jump_offset
        self._trail.append((self.x, draw_y, self.anim_timer))
        if len(self._trail) > 5:
            self._trail.pop(0)

    def draw(self, surface: pygame.Surface):
        cx = self.x
        draw_y = self.y + self.jump_offset

        # --- Drop shadow ---
        shadow_alpha = 50 if not self.is_jumping else max(12, 50 - int(abs(self.jump_offset) * 0.6))
        shadow_w = self.width + 8
        shadow_surf = pygame.Surface((shadow_w + 4, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, shadow_alpha),
                            (2, 2, shadow_w, 8))
        surface.blit(shadow_surf,
                     (int(cx) - shadow_w // 2 - 2, int(self.y) + 2))

        # --- Motion trail ---
        if abs(self.target_x - self.x) > 2 or self.is_jumping:
            for i, (tx, ty, _) in enumerate(self._trail[:-1]):
                alpha = int(20 * (i + 1) / len(self._trail))
                ts = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
                ts.fill((220, 50, 50, alpha))
                surface.blit(ts, (int(tx) - self.width // 2, int(ty) - self.height))

        if self.is_ducking:
            self._draw_ducking(surface, cx, draw_y)
        else:
            self._draw_standing(surface, cx, draw_y)

        if self.has_shield:
            self._draw_shield(surface, cx, draw_y)

    def _draw_ducking(self, surface, cx, draw_y):
        bx = cx - self.width // 2
        by = draw_y - DUCK_HEIGHT

        # Squashed hoodie body
        pygame.draw.rect(surface, self.color_hoodie_dark,
                         pygame.Rect(bx, by, self.width, DUCK_HEIGHT), border_radius=8)
        pygame.draw.rect(surface, self.color_hoodie,
                         pygame.Rect(bx + 2, by + 2, self.width - 4, DUCK_HEIGHT - 4), border_radius=6)
        # Hood highlight
        pygame.draw.rect(surface, self.color_hoodie_light,
                         pygame.Rect(bx + 4, by + 2, self.width - 8, 8), border_radius=4)
        # Head peeking
        pygame.draw.ellipse(surface, self.color_hair,
                            pygame.Rect(cx - 12, by - 10, 24, 16))
        pygame.draw.ellipse(surface, self.color_hair_light,
                            pygame.Rect(cx - 10, by - 9, 20, 12))

    def _draw_standing(self, surface, cx, draw_y):
        bx = cx - self.width // 2
        top = draw_y - self.height

        # --- Running animation ---
        phase = (self.anim_timer // 5) % 4
        offsets = [(-7, 7), (7, -7), (-5, 5), (5, -5)]
        lo = offsets[phase]
        leg_w, leg_h = 13, 22

        # --- Legs (blue jeans) ---
        for side, off_val in [(-13, lo[0]), (1, lo[1])]:
            pygame.draw.rect(surface, self.color_jeans_dark,
                             pygame.Rect(cx + side, draw_y - leg_h + off_val,
                                         leg_w, leg_h), border_radius=4)
            pygame.draw.rect(surface, self.color_jeans,
                             pygame.Rect(cx + side + 1, draw_y - leg_h + off_val + 1,
                                         leg_w - 2, leg_h - 2), border_radius=3)
            # Red sneakers
            shoe_y = draw_y - 5 + off_val
            pygame.draw.rect(surface, self.color_shoes_dark,
                             pygame.Rect(cx + side - 2, shoe_y, 16, 8), border_radius=3)
            pygame.draw.rect(surface, self.color_shoes,
                             pygame.Rect(cx + side - 1, shoe_y, 15, 6), border_radius=3)
            # White sole
            pygame.draw.rect(surface, self.color_shoes_sole,
                             pygame.Rect(cx + side - 1, shoe_y + 5, 15, 3), border_radius=1)

        # --- Red Hoodie body ---
        body_h = 30
        body_top = top + 18
        # Shadow/dark edge
        pygame.draw.rect(surface, self.color_hoodie_dark,
                         pygame.Rect(bx + 1, body_top, self.width - 2, body_h), border_radius=8)
        # Main body
        pygame.draw.rect(surface, self.color_hoodie,
                         pygame.Rect(bx + 3, body_top + 1, self.width - 6, body_h - 2), border_radius=7)
        # Chest highlight
        pygame.draw.rect(surface, self.color_hoodie_light,
                         pygame.Rect(bx + 6, body_top + 2, self.width - 14, 10), border_radius=5)
        # Hood/collar at back of neck
        pygame.draw.ellipse(surface, self.color_hoodie_dark,
                            pygame.Rect(cx - 10, body_top - 4, 20, 10))
        pygame.draw.ellipse(surface, self.color_hoodie,
                            pygame.Rect(cx - 8, body_top - 3, 16, 8))

        # --- Arms (swinging in hoodie sleeves) ---
        arm_swing = int(math.sin(self.anim_timer * 0.3) * 10)
        for sign, arm_off in [(-1, arm_swing), (1, -arm_swing)]:
            ax = bx + (1 if sign == -1 else self.width - 1)
            ay1 = body_top + 6
            ay2 = body_top + 24 + arm_off
            # Hoodie sleeve
            pygame.draw.line(surface, self.color_hoodie_dark,
                             (ax + sign * 1, ay1), (ax + sign * 5, ay2), 7)
            pygame.draw.line(surface, self.color_hoodie,
                             (ax + sign * 1, ay1), (ax + sign * 5, ay2), 5)
            # Hand
            pygame.draw.circle(surface, self.color_skin,
                               (ax + sign * 5, ay2), 4)

        # --- Head (from behind — mostly hair) ---
        head_r = 14
        head_cx = int(cx)
        head_cy = top + head_r + 1

        # Head/skin base (small sliver visible)
        pygame.draw.circle(surface, self.color_skin_dark,
                           (head_cx, head_cy + 2), head_r - 1)
        # Hair covering most of head (seen from behind)
        pygame.draw.circle(surface, self.color_hair,
                           (head_cx, head_cy), head_r)
        # Hair highlight
        pygame.draw.circle(surface, self.color_hair_light,
                           (head_cx - 3, head_cy - 4), 6)
        # Hair texture lines
        for dx in [-6, -2, 2, 6]:
            pygame.draw.line(surface, self.color_hair_light,
                             (head_cx + dx, head_cy - head_r + 3),
                             (head_cx + dx + 1, head_cy - 2), 1)

        # Ears peeking from sides
        pygame.draw.circle(surface, self.color_skin,
                           (head_cx - head_r + 2, head_cy + 2), 4)
        pygame.draw.circle(surface, self.color_skin,
                           (head_cx + head_r - 2, head_cy + 2), 4)

    def _draw_shield(self, surface, cx, draw_y):
        sw, sh = self.width + 24, self.height + 24
        ss = pygame.Surface((sw, sh), pygame.SRCALPHA)
        center = (sw // 2, sh // 2)
        pulse = 1.0 + 0.1 * math.sin(self.anim_timer * 0.12)
        r = int((max(self.width, self.height) // 2 + 10) * pulse)
        pygame.draw.circle(ss, (40, 180, 255, 25), center, r + 8)
        pygame.draw.circle(ss, (80, 200, 255, 50), center, r)
        pygame.draw.circle(ss, (120, 220, 255, 90), center, r, 3)
        shimmer_a = self.anim_timer * 0.08
        sx = center[0] + int(r * 0.6 * math.cos(shimmer_a))
        sy = center[1] + int(r * 0.6 * math.sin(shimmer_a))
        pygame.draw.circle(ss, (200, 240, 255, 140), (sx, sy), 4)
        surface.blit(ss, (int(cx) - sw // 2,
                          int(draw_y - self.height // 2) - sh // 2))

    @property
    def rect(self) -> pygame.Rect:
        draw_y = self.y + self.jump_offset
        return pygame.Rect(self.x - self.width // 2, draw_y - self.height,
                           self.width, self.height)

    def set_lane(self, target_lane: int):
        if 0 <= target_lane < LANE_COUNT and target_lane != self.lane:
            self.lane = target_lane
            self.target_x = float(LANE_X[self.lane])

    def jump(self):
        if not self.is_jumping:
            self._jump()

    def set_ducking(self, enabled: bool):
        if enabled and not self.is_ducking:
            self._set_ducking(True)
        elif not enabled and self.is_ducking:
            self._set_ducking(False)

    def _switch_lane(self, direction: int):
        new_lane = self.lane + direction
        if 0 <= new_lane < LANE_COUNT:
            self.lane = new_lane
            self.target_x = float(LANE_X[self.lane])

    def _jump(self):
        self.is_jumping = True
        self.vel_y = JUMP_VELOCITY
        self.jump_offset = 0.0

    def _set_ducking(self, enabled: bool):
        self.is_ducking = enabled
        self.height = DUCK_HEIGHT if enabled else PLAYER_HEIGHT

    def reset(self):
        self.__init__()
