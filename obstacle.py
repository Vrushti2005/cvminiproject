"""
obstacle.py - Obstacle class for the city runner.

City theme obstacles:
  - barrier: Cardboard boxes / crates; player must JUMP over them.
  - overhead: Street signs / scaffolding; player must DUCK under them.
"""

import pygame
import random
import math

from player import LANE_X, LANE_COUNT, PLAYER_GROUND_Y

BARRIER_WIDTH = 50
BARRIER_HEIGHT = 36

OVERHEAD_WIDTH = 58
OVERHEAD_HEIGHT = 22


class Obstacle:
    """City obstacle with cartoon rendering."""

    def __init__(self, speed: float, lane: int = None, kind: str = None):
        self.lane = lane if lane is not None else random.randint(0, LANE_COUNT - 1)
        self.kind = kind if kind is not None else random.choice(["barrier", "overhead"])
        self.speed = speed
        self.active = True

        cx = LANE_X[self.lane]

        if self.kind == "barrier":
            self.width = BARRIER_WIDTH
            self.height = BARRIER_HEIGHT
            self.x = cx - self.width // 2
            self.y = -self.height - 10
        else:
            self.width = OVERHEAD_WIDTH
            self.height = OVERHEAD_HEIGHT
            self.x = cx - self.width // 2
            self.y = -self.height - 10

        self.anim_timer = random.randint(0, 100)

    def update(self):
        self.y += self.speed
        self.anim_timer += 1
        if self.y > PLAYER_GROUND_Y + 150:
            self.active = False

    def draw(self, surface: pygame.Surface):
        r = pygame.Rect(int(self.x), int(self.y), self.width, self.height)

        # Drop shadow
        shadow_surf = pygame.Surface((self.width + 6, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, 35),
                            (0, 0, self.width + 6, 8))
        surface.blit(shadow_surf, (r.left - 3, r.bottom + 1))

        if self.kind == "barrier":
            self._draw_cardboard_box(surface, r)
        else:
            self._draw_street_sign(surface, r)

    def _draw_cardboard_box(self, surface, r):
        """3D cardboard box / crate like in the reference image."""
        depth = 10

        # Side face (darker)
        side_color = (180, 140, 80)
        side_pts = [
            (r.right, r.top),
            (r.right + depth, r.top - depth),
            (r.right + depth, r.bottom - depth),
            (r.right, r.bottom),
        ]
        pygame.draw.polygon(surface, side_color, side_pts)
        pygame.draw.polygon(surface, (150, 115, 60), side_pts, 1)

        # Top face (lighter)
        top_color = (220, 185, 130)
        top_pts = [
            (r.left, r.top),
            (r.left + depth, r.top - depth),
            (r.right + depth, r.top - depth),
            (r.right, r.top),
        ]
        pygame.draw.polygon(surface, top_color, top_pts)
        pygame.draw.polygon(surface, (190, 155, 100), top_pts, 1)

        # Front face (main cardboard color)
        box_color = (200, 160, 100)
        pygame.draw.rect(surface, box_color, r, border_radius=3)

        # Box tape (cross pattern)
        tape_color = (170, 135, 75)
        tape_h_color = (210, 175, 115)
        # Horizontal tape
        tape_y = r.top + self.height // 2 - 2
        pygame.draw.rect(surface, tape_color,
                         pygame.Rect(r.left + 2, tape_y, self.width - 4, 5))
        pygame.draw.rect(surface, tape_h_color,
                         pygame.Rect(r.left + 2, tape_y + 1, self.width - 4, 2))

        # Vertical tape
        tape_x = r.left + self.width // 2 - 3
        pygame.draw.rect(surface, tape_color,
                         pygame.Rect(tape_x, r.top + 2, 6, self.height - 4))
        pygame.draw.rect(surface, tape_h_color,
                         pygame.Rect(tape_x + 1, r.top + 2, 3, self.height - 4))

        # Top edge highlight
        pygame.draw.line(surface, (230, 200, 150),
                         (r.left + 1, r.top + 1), (r.right - 1, r.top + 1), 1)

        # Box outline
        pygame.draw.rect(surface, (150, 115, 60), r, 2, border_radius=3)

    def _draw_street_sign(self, surface, r):
        """Overhead street sign / scaffolding the player must duck under."""
        # Support poles
        pole_color = (120, 120, 130)
        pole_light = (160, 160, 170)
        pole_bottom = r.bottom + 44

        for px in [r.left + 6, r.right - 6]:
            pygame.draw.line(surface, pole_color,
                             (px + 1, r.bottom), (px + 1, pole_bottom), 5)
            pygame.draw.line(surface, pole_light,
                             (px, r.bottom), (px, pole_bottom), 3)
            # Base plate
            pygame.draw.rect(surface, pole_color,
                             pygame.Rect(px - 5, pole_bottom - 2, 10, 4), border_radius=1)

        # Sign board background
        sign_colors = [(230, 70, 50), (50, 130, 220), (240, 180, 40)]
        sign_color = sign_colors[self.lane % 3]
        sign_dark = tuple(max(0, c - 40) for c in sign_color)

        # Sign with slight 3D effect
        pygame.draw.rect(surface, sign_dark,
                         pygame.Rect(r.left - 1, r.top + 1, self.width + 2, self.height), border_radius=4)
        pygame.draw.rect(surface, sign_color, r, border_radius=4)

        # Sign highlight
        highlight = tuple(min(255, c + 50) for c in sign_color)
        pygame.draw.rect(surface, highlight,
                         pygame.Rect(r.left + 2, r.top + 2, self.width - 4, 6), border_radius=3)

        # Warning text/stripes
        stripe_color = (255, 255, 255)
        pygame.draw.line(surface, stripe_color,
                         (r.left + 8, r.centery), (r.right - 8, r.centery), 2)

        # Sign border
        pygame.draw.rect(surface, (255, 255, 255), r, 2, border_radius=4)

        # Bolts on sign
        for bx in [r.left + 8, r.right - 8]:
            pygame.draw.circle(surface, (200, 200, 210), (bx, r.top + 5), 3)
            pygame.draw.circle(surface, (160, 160, 170), (bx, r.top + 5), 2)

    @property
    def rect(self) -> pygame.Rect:
        if self.kind == "overhead":
            return pygame.Rect(int(self.x), int(self.y), self.width, self.height + 48)
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)
