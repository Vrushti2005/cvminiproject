"""
coin.py - Collectible coins for the city runner.

Bright golden coins with "C" marking, matching the reference image.
3D rotation effect with sparkles.
"""

import pygame
import math
import random

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

COIN_RADIUS = 14
COIN_SCORE = 15


class Coin:
    """Golden coin with 3D rotation and sparkle."""

    def __init__(self, speed: float, lane: int = None, y: float = None):
        self.lane = lane if lane is not None else random.randint(0, LANE_COUNT - 1)
        self.speed = speed
        self.active = True
        self.collected = False

        self.x = float(LANE_X[self.lane])
        self.y = y if y is not None else -COIN_RADIUS * 2
        self.radius = COIN_RADIUS

        self.anim_timer = random.randint(0, 60)
        self._font = None

    def update(self):
        self.y += self.speed
        self.anim_timer += 1
        if self.y > PLAYER_GROUND_Y + 80:
            self.active = False

    def draw(self, surface: pygame.Surface):
        if self.collected:
            return

        if self._font is None:
            self._font = pygame.font.SysFont(None, 20, bold=True)

        cx, cy = int(self.x), int(self.y)
        pulse = 1.0 + 0.12 * math.sin(self.anim_timer * 0.12)
        r = int(self.radius * pulse)

        # 3D rotation
        rotation = self.anim_timer * 0.07
        width_factor = abs(math.cos(rotation))
        coin_w = max(4, int(r * 2 * width_factor))
        coin_h = r * 2

        # Warm golden glow
        glow_surf = pygame.Surface((r * 5, r * 5), pygame.SRCALPHA)
        gc = (r * 5) // 2
        pygame.draw.circle(glow_surf, (255, 210, 50, 30), (gc, gc), r + 14)
        pygame.draw.circle(glow_surf, (255, 200, 40, 50), (gc, gc), r + 7)
        surface.blit(glow_surf, (cx - gc, cy - gc))

        # Drop shadow
        shadow_surf = pygame.Surface((coin_w + 4, 6), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 25),
                            (0, 0, coin_w + 4, 6))
        surface.blit(shadow_surf, (cx - coin_w // 2 - 2, cy + r + 2))

        # Coin body
        coin_rect = pygame.Rect(cx - coin_w // 2, cy - coin_h // 2,
                                coin_w, coin_h)

        # Rim (dark gold)
        rim = coin_rect.inflate(4, 4)
        pygame.draw.ellipse(surface, (190, 145, 30), rim)

        if width_factor > 0.25:
            # Main coin face - bright yellow gold
            pygame.draw.ellipse(surface, (250, 200, 50), coin_rect)

            # Inner circle
            inner_w = max(2, int(coin_w * 0.75))
            inner_h = int(coin_h * 0.75)
            inner_rect = pygame.Rect(cx - inner_w // 2, cy - inner_h // 2,
                                     inner_w, inner_h)
            pygame.draw.ellipse(surface, (255, 220, 80), inner_rect)
            pygame.draw.ellipse(surface, (230, 185, 45), inner_rect, 2)

            # "C" letter (like reference image)
            if width_factor > 0.45:
                txt = self._font.render("C", True, (200, 155, 30))
                txt_w = int(txt.get_width() * width_factor)
                if txt_w > 2:
                    txt_scaled = pygame.transform.scale(txt, (txt_w, txt.get_height()))
                    surface.blit(txt_scaled,
                                 (cx - txt_scaled.get_width() // 2,
                                  cy - txt_scaled.get_height() // 2))

            # Shine
            if width_factor > 0.3:
                sx = cx - int(coin_w * 0.2)
                sy = cy - int(coin_h * 0.25)
                pygame.draw.circle(surface, (255, 255, 230),
                                   (sx, sy), max(2, int(3 * width_factor)))
        else:
            pygame.draw.ellipse(surface, (220, 175, 40), coin_rect)

        # Sparkles orbiting
        if self.anim_timer % 6 < 3:
            for i in range(3):
                a = self.anim_timer * 0.12 + i * (2 * math.pi / 3)
                sx = cx + int((r + 9) * math.cos(a))
                sy = cy + int((r + 9) * math.sin(a))
                sz = 2 + int(math.sin(self.anim_timer * 0.25 + i) * 1)
                pygame.draw.circle(surface, (255, 255, 200),
                                   (sx, sy), max(1, sz))

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - self.radius), int(self.y - self.radius),
                           self.radius * 2, self.radius * 2)
