"""
powerup.py - Power-up items for the temple runner.

Four power-up types:
  - shield: Absorbs one obstacle hit (protection)
  - magnet: Attracts coins from all lanes for 8 seconds
  - x2: Doubles score gain for 8 seconds
  - speed: Temporary speed boost (move faster) for 8 seconds
"""

import pygame
import math
import random

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
POWERUP_SIZE = 28
POWERUP_DURATION = 480            # frames (~8 seconds at 60 FPS)

# Types and their colours (Temple Ruins Theme)
POWERUP_TYPES = ["shield", "magnet", "x2", "speed"]
POWERUP_COLORS = {
    "shield": (100, 200, 255),     # cyan/ice
    "magnet": (255, 100, 200),     # pink/electric
    "x2":     (100, 255, 100),     # bright green
    "speed":  (255, 180, 50),      # orange/fire
}
POWERUP_ICONS = {
    "shield": "S",
    "magnet": "M",
    "x2":     "2x",
    "speed":  "v",
}


class PowerUp:
    """A collectible power-up that scrolls downward."""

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

        # Font for the icon letter (will be set on first draw)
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
            self._font = pygame.font.SysFont(None, 22, bold=True)

        cx, cy = int(self.x), int(self.y)
        pulse = 1.0 + 0.12 * math.sin(self.anim_timer * 0.1)
        s = int(self.size * pulse)
        half = s // 2

        # Glow
        glow_surf = pygame.Surface((s * 3, s * 3), pygame.SRCALPHA)
        glow_color = (*self.color, 50)
        pygame.draw.circle(glow_surf, glow_color, (s * 3 // 2, s * 3 // 2), half + 8)
        surface.blit(glow_surf, (cx - s * 3 // 2, cy - s * 3 // 2))

        # Diamond / rotated square shape
        rotation = self.anim_timer * 2
        points = []
        for angle_offset in [0, 90, 180, 270]:
            a = math.radians(rotation + angle_offset)
            px = cx + int(half * math.cos(a))
            py = cy + int(half * math.sin(a))
            points.append((px, py))
        pygame.draw.polygon(surface, self.color, points)

        # Inner highlight
        inner_points = []
        for angle_offset in [0, 90, 180, 270]:
            a = math.radians(rotation + angle_offset)
            px = cx + int((half - 5) * math.cos(a))
            py = cy + int((half - 5) * math.sin(a))
            inner_points.append((px, py))
        lighter = tuple(min(255, c + 60) for c in self.color)
        pygame.draw.polygon(surface, lighter, inner_points)

        # Icon text
        txt = self._font.render(self.icon, True, (255, 255, 255))
        surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))

    @property
    def rect(self) -> pygame.Rect:
        half = self.size // 2
        return pygame.Rect(
            int(self.x - half),
            int(self.y - half),
            self.size,
            self.size
        )
