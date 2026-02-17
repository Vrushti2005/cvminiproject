"""
obstacle.py - Obstacle class for the endless runner game.

Vertical orientation: obstacles spawn at the top and scroll
downward toward the player.

Types (Temple Ruins Theme):
  - barrier: stone block / collapsed wall; player must JUMP over it.
  - overhead: trap beam / falling rock; player must DUCK under it.
"""

import pygame
import random

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

# ---------------------------------------------------------------------------
# Dimensions
# ---------------------------------------------------------------------------
BARRIER_WIDTH = 50
BARRIER_HEIGHT = 36

OVERHEAD_WIDTH = 58
OVERHEAD_HEIGHT = 22


class Obstacle:
    """A single obstacle that scrolls downward."""

    def __init__(self, speed: float, lane: int = None, kind: str = None):
        self.lane = lane if lane is not None else random.randint(0, LANE_COUNT - 1)
        self.kind = kind if kind is not None else random.choice(["barrier", "overhead"])
        self.speed = speed
        self.active = True

        # Centre on lane X
        cx = LANE_X[self.lane]

        if self.kind == "barrier":
            self.width = BARRIER_WIDTH
            self.height = BARRIER_HEIGHT
            self.x = cx - self.width // 2
            self.y = -self.height - 10         # spawn above screen
        else:
            self.width = OVERHEAD_WIDTH
            self.height = OVERHEAD_HEIGHT
            self.x = cx - self.width // 2
            self.y = -self.height - 10

        # Visual colours (Temple Ruins Theme)
        self._color = (200, 60, 40) if self.kind == "barrier" else (120, 50, 150)  # Temple red stone / dark trap

    def update(self):
        self.y += self.speed
        if self.y > PLAYER_GROUND_Y + 150:
            self.active = False

    def draw(self, surface: pygame.Surface):
        r = pygame.Rect(int(self.x), int(self.y), self.width, self.height)

        if self.kind == "barrier":
            # Stone block/wall with cracks and dust effect
            pygame.draw.rect(surface, self._color, r, border_radius=4)
            # Stone texture lines
            crease_color = (150, 40, 30)
            for k in range(2, self.width - 2, 12):
                pygame.draw.line(surface, crease_color,
                                 (r.left + k, r.top), (r.left + k + 6, r.bottom), 1)
            # Danger stripes
            stripe = (255, 200, 60)
            for i in range(0, self.width + self.height, 10):
                x1 = r.left + i
                y1 = r.top
                x2 = x1 - self.height
                y2 = r.bottom
                pygame.draw.line(surface, stripe,
                                 (max(x1, r.left), max(y1, r.top)),
                                 (max(x2, r.left), min(y2, r.bottom)), 2)
            # Top gloss
            pygame.draw.rect(surface, (220, 80, 50),
                             pygame.Rect(r.left, r.top, self.width, 3),
                             border_radius=2)
        else:
            # Dark trap beam / falling block
            bar_rect = pygame.Rect(r.left, r.top, self.width, self.height)
            pygame.draw.rect(surface, self._color, bar_rect, border_radius=3)
            # Danger markings
            mark_color = (255, 150, 0)
            pygame.draw.line(surface, mark_color,
                             (r.left + 3, r.top + 3),
                             (r.right - 3, r.top + 3), 1)
            pygame.draw.line(surface, mark_color,
                             (r.left + 3, r.bottom - 3),
                             (r.right - 3, r.bottom - 3), 1)
            # Support chains/poles
            pole_color = (80, 60, 40)
            pole_bottom = r.bottom + 40
            pygame.draw.line(surface, pole_color,
                             (r.left + 6, r.bottom), (r.left + 6, pole_bottom), 4)
            pygame.draw.line(surface, pole_color,
                             (r.right - 6, r.bottom), (r.right - 6, pole_bottom), 4)

    @property
    def rect(self) -> pygame.Rect:
        if self.kind == "overhead":
            # The dangerous zone is the bar itself (player must duck)
            return pygame.Rect(int(self.x), int(self.y), self.width, self.height + 48)
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)
