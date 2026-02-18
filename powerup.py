"""
powerup.py - Power-up items for the city runner.

Four power-up types:
  - shield: Absorbs one obstacle hit
  - magnet: Attracts coins from all lanes for 8 seconds
  - x2: Doubles score gain for 8 seconds
  - speed: Temporary speed boost for 8 seconds

Bright, colorful, cartoon-style floating power-ups.
"""

import pygame
import math
import random

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

POWERUP_SIZE = 28
POWERUP_DURATION = 480

POWERUP_TYPES = ["shield", "magnet", "x2", "speed"]
POWERUP_COLORS = {
    "shield": (80, 180, 255),
    "magnet": (255, 80, 180),
    "x2":     (80, 220, 80),
    "speed":  (255, 160, 40),
}
POWERUP_ICONS = {
    "shield": "S",
    "magnet": "M",
    "x2":     "2x",
    "speed":  ">>",
}


class PowerUp:
    """Cartoon floating power-up orb."""

    def __init__(self, speed: float, lane: int = None, kind: str = None):
        self.lane = lane if lane is not None else random.randint(0, LANE_COUNT - 1)
        self.kind = kind if kind is not None else random.choice(POWERUP_TYPES)
        self.speed = speed
        self.active = True
        self.collected = False

        self.x = float(LANE_X[self.lane])
        self.y = -POWERUP_SIZE * 2.0
        self.size = POWERUP_SIZE

        self.color = POWERUP_COLORS[self.kind]
        self.icon = POWERUP_ICONS[self.kind]
        self.anim_timer = random.randint(0, 100)
        self._font = None

    def update(self):
        self.y += self.speed
        self.anim_timer += 1
        if self.y > PLAYER_GROUND_Y + 100:
            self.active = False

    def draw(self, surface: pygame.Surface):
        if self.collected:
            return

        if self._font is None:
            self._font = pygame.font.SysFont(None, 20, bold=True)

        cx, cy_base = int(self.x), int(self.y)
        bob = math.sin(self.anim_timer * 0.08) * 5
        cy = int(cy_base + bob)

        pulse = 1.0 + 0.08 * math.sin(self.anim_timer * 0.1)
        r = int((self.size // 2) * pulse)

        # Drop shadow
        shadow_w = self.size + 4
        shadow_surf = pygame.Surface((shadow_w, 6), pygame.SRCALPHA)
        shadow_alpha = max(12, 35 - int(abs(bob) * 3))
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, shadow_alpha),
                            (0, 0, shadow_w, 6))
        surface.blit(shadow_surf, (cx - shadow_w // 2, cy_base + r + 6))

        # Outer glow
        glow_size = r * 4
        glow_surf = pygame.Surface((glow_size, glow_size), pygame.SRCALPHA)
        gc = glow_size // 2
        pygame.draw.circle(glow_surf, (*self.color, 25), (gc, gc), r + 14)
        pygame.draw.circle(glow_surf, (*self.color, 45), (gc, gc), r + 6)
        surface.blit(glow_surf, (cx - gc, cy - gc))

        # Sphere body (cartoon orb)
        darker = tuple(max(0, c - 50) for c in self.color)
        lighter = tuple(min(255, c + 60) for c in self.color)
        brightest = tuple(min(255, c + 100) for c in self.color)

        # Dark circle (base)
        pygame.draw.circle(surface, darker, (cx, cy), r)
        # Main color
        pygame.draw.circle(surface, self.color, (cx, cy), r - 2)
        # Lighter upper half (3D highlight)
        highlight_surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.ellipse(highlight_surf, (*lighter, 120),
                            (3, 2, r * 2 - 6, r - 2))
        surface.blit(highlight_surf, (cx - r, cy - r))
        # Bright specular highlight
        pygame.draw.circle(surface, brightest, (cx - r // 3, cy - r // 3), max(2, r // 4))

        # Border ring
        pygame.draw.circle(surface, (255, 255, 255), (cx, cy), r, 2)

        # Icon text
        txt = self._font.render(self.icon, True, (255, 255, 255))
        txt_shadow = self._font.render(self.icon, True, darker)
        surface.blit(txt_shadow, (cx - txt.get_width() // 2 + 1,
                                   cy - txt.get_height() // 2 + 1))
        surface.blit(txt, (cx - txt.get_width() // 2,
                           cy - txt.get_height() // 2))

        # Orbiting sparkles
        for i in range(3):
            sa = self.anim_timer * 0.07 + i * (2 * math.pi / 3)
            sx = cx + int((r + 8) * math.cos(sa))
            sy = cy + int((r + 8) * math.sin(sa) * 0.6)
            sz = 2 + int(math.sin(self.anim_timer * 0.2 + i))
            pygame.draw.circle(surface, (255, 255, 230),
                               (sx, sy), max(1, sz))

    @property
    def rect(self) -> pygame.Rect:
        half = self.size // 2
        return pygame.Rect(int(self.x - half), int(self.y - half),
                           self.size, self.size)
