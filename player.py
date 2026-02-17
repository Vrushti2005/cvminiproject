"""
player.py — Player class for the endless runner game.

Vertical orientation: player at the bottom of the screen,
running "forward" (upward). Three lanes are left/center/right
X-positions. Jumping displaces upward, ducking shrinks height.
"""

import pygame
import math

# ---------------------------------------------------------------------------
# Screen & Lane constants
# ---------------------------------------------------------------------------
SCREEN_WIDTH = 450
SCREEN_HEIGHT = 750

# Three lanes — X-centre positions
LANE_X = [SCREEN_WIDTH // 4, SCREEN_WIDTH // 2, 3 * SCREEN_WIDTH // 4]
LANE_COUNT = 3

# Player sits near the bottom
PLAYER_GROUND_Y = SCREEN_HEIGHT - 120

# Player dimensions
PLAYER_WIDTH = 44
PLAYER_HEIGHT = 64
DUCK_HEIGHT = 32

# Physics
JUMP_VELOCITY = -15
GRAVITY = 0.85

# Smooth lane-switch speed (pixels per frame)
LANE_SWITCH_SPEED = 14


class Player:
    """Represents the runner character."""

    def __init__(self):
        self.lane = 1                              # 0=left, 1=centre, 2=right
        self.target_x = float(LANE_X[self.lane])
        self.x = float(LANE_X[self.lane])
        self.y = float(PLAYER_GROUND_Y)

        self.width = PLAYER_WIDTH
        self.height = PLAYER_HEIGHT

        # Jump
        self.vel_y = 0.0
        self.is_jumping = False
        self.jump_offset = 0.0

        # Duck
        self.is_ducking = False

        # Power-up states (managed by GameManager)
        self.has_shield = False

        # Colours (Temple Explorer Outfit)
        self.color_head = (240, 200, 160)  # Skin tone
        self.color_body = (180, 120, 60)   # Leather jacket/brown
        self.color_legs = (80, 60, 40)     # Dark pants
        self.color_shoes = (220, 180, 100)  # Golden boots

        # Running animation timer
        self.anim_timer = 0

    # ------------------------------------------------------------------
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
        # Smooth horizontal lane transition
        dx = self.target_x - self.x
        if abs(dx) < LANE_SWITCH_SPEED:
            self.x = self.target_x
        else:
            self.x += LANE_SWITCH_SPEED if dx > 0 else -LANE_SWITCH_SPEED

        # Jump physics
        if self.is_jumping:
            self.jump_offset += self.vel_y
            self.vel_y += GRAVITY
            if self.jump_offset >= 0:
                self.jump_offset = 0.0
                self.vel_y = 0.0
                self.is_jumping = False

        self.anim_timer += 1

    def draw(self, surface: pygame.Surface):
        cx = self.x                                # centre X of lane
        draw_y = self.y + self.jump_offset         # vertical with jump

        if self.is_ducking:
            # Squashed body
            bx = cx - self.width // 2
            by = draw_y - DUCK_HEIGHT
            pygame.draw.rect(surface, self.color_body,
                             pygame.Rect(bx, by, self.width, DUCK_HEIGHT),
                             border_radius=8)
            # Head peeking
            pygame.draw.ellipse(surface, self.color_head,
                                pygame.Rect(cx - 11, by - 12, 22, 18))
        else:
            bx = cx - self.width // 2
            top = draw_y - self.height

            # --- Legs with running animation ---
            phase = (self.anim_timer // 5) % 4
            offsets = [(-6, 6), (6, -6), (-4, 4), (4, -4)]
            lo = offsets[phase]
            leg_w, leg_h = 11, 20
            # Left leg
            pygame.draw.rect(surface, self.color_legs,
                             pygame.Rect(cx - 13, draw_y - leg_h + lo[0], leg_w, leg_h),
                             border_radius=3)
            # Right leg
            pygame.draw.rect(surface, self.color_legs,
                             pygame.Rect(cx + 2, draw_y - leg_h + lo[1], leg_w, leg_h),
                             border_radius=3)
            # Shoes
            pygame.draw.rect(surface, self.color_shoes,
                             pygame.Rect(cx - 14, draw_y - 4 + lo[0], 13, 6),
                             border_radius=2)
            pygame.draw.rect(surface, self.color_shoes,
                             pygame.Rect(cx + 1, draw_y - 4 + lo[1], 13, 6),
                             border_radius=2)

            # --- Body ---
            body_h = 28
            pygame.draw.rect(surface, self.color_body,
                             pygame.Rect(bx + 3, top + 22, self.width - 6, body_h),
                             border_radius=6)

            # --- Arms (swinging) ---
            arm_swing = int(math.sin(self.anim_timer * 0.3) * 8)
            pygame.draw.line(surface, self.color_body,
                             (bx + 2, top + 28), (bx - 4, top + 40 + arm_swing), 4)
            pygame.draw.line(surface, self.color_body,
                             (bx + self.width - 2, top + 28),
                             (bx + self.width + 4, top + 40 - arm_swing), 4)

            # --- Head ---
            head_r = 13
            pygame.draw.circle(surface, self.color_head,
                               (int(cx), top + head_r), head_r)
            # Eyes (facing forward = towards top of screen)
            pygame.draw.circle(surface, (0, 0, 0), (int(cx) - 4, top + 10), 2)
            pygame.draw.circle(surface, (0, 0, 0), (int(cx) + 4, top + 10), 2)

        # Shield bubble (drawn on top)
        if self.has_shield:
            shield_surf = pygame.Surface((self.width + 20, self.height + 20), pygame.SRCALPHA)
            shield_center = (shield_surf.get_width() // 2, shield_surf.get_height() // 2)
            pulse = 1.0 + 0.08 * math.sin(self.anim_timer * 0.15)
            r = int((max(self.width, self.height) // 2 + 8) * pulse)
            pygame.draw.circle(shield_surf, (60, 160, 255, 60), shield_center, r)
            pygame.draw.circle(shield_surf, (80, 200, 255, 120), shield_center, r, 3)
            blit_x = int(cx) - shield_surf.get_width() // 2
            blit_y = int(draw_y - self.height // 2) - shield_surf.get_height() // 2
            surface.blit(shield_surf, (blit_x, blit_y))

    @property
    def rect(self) -> pygame.Rect:
        draw_y = self.y + self.jump_offset
        return pygame.Rect(
            self.x - self.width // 2,
            draw_y - self.height,
            self.width,
            self.height
        )

    # ------------------------------------------------------------------
    # Public control helpers (keyboard or CV input)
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

    # ------------------------------------------------------------------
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
