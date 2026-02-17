"""
coin.py - Treasure/Gemstone collectibles for the temple runner.

Gems spawn in lanes and scroll downward. The player collects
them by touching them for bonus score.
"""

import pygame
import math
import random

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

# Treasure/Gem properties
COIN_RADIUS = 13
COIN_SCORE = 15


class Coin:
    """A collectible gemstone/treasure that scrolls downward."""

    def __init__(self, speed: float, lane: int = None, y: float = None):
        self.lane = lane if lane is not None else random.randint(0, LANE_COUNT - 1)
        self.speed = speed
        self.active = True
        self.collected = False

        self.x = float(LANE_X[self.lane])
        self.y = y if y is not None else -COIN_RADIUS * 2
        self.radius = COIN_RADIUS

        # Animation
        self.anim_timer = random.randint(0, 60)

        # Colours (Gemstone Theme)
        self.color_outer = (220, 180, 60)  # Gold
        self.color_inner = (255, 220, 100)  # Bright gold
        self.color_shine = (255, 250, 200)  # Shine

    def update(self):
        self.y += self.speed
        self.anim_timer += 1
        if self.y > PLAYER_GROUND_Y + 80:
            self.active = False

    def draw(self, surface: pygame.Surface):
        if self.collected:
            return

        cx, cy = int(self.x), int(self.y)

        # Pulsing glow
        pulse = 1.0 + 0.2 * math.sin(self.anim_timer * 0.15)
        r = int(self.radius * pulse)

        # Bright glow ring
        glow_surf = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (255, 220, 100, 60), (r * 2, r * 2), r + 8)
        pygame.draw.circle(glow_surf, (255, 200, 80, 40), (r * 2, r * 2), r + 14)
        surface.blit(glow_surf, (cx - r * 2, cy - r * 2))

        # Gemstone shape (octagon/diamond-like)
        # Outer circle
        pygame.draw.circle(surface, self.color_outer, (cx, cy), r)
        # Inner diamond/star
        pygame.draw.circle(surface, self.color_inner, (cx, cy), r - 2)
        # Cross pattern for gem facets
        pygame.draw.line(surface, self.color_outer,
                        (cx - r + 3, cy), (cx + r - 3, cy), 1)
        pygame.draw.line(surface, self.color_outer,
                        (cx, cy - r + 3), (cx, cy + r - 3), 1)
        # Shine highlight
        shine_x = cx - r // 3
        shine_y = cy - r // 3
        pygame.draw.circle(surface, self.color_shine, (shine_x, shine_y), 4)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.x - self.radius),
            int(self.y - self.radius),
            self.radius * 2,
            self.radius * 2
        )
