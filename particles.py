"""
particles.py — Lightweight particle system for Temple Runner visual effects.

Supports: dust trails, torch sparks, collection bursts, speed lines.
"""

import pygame
import random
import math


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life",
                 "color", "size", "gravity", "fade", "shrink")

    def __init__(self, x, y, vx, vy, life, color, size,
                 gravity=0.0, fade=True, shrink=True):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size
        self.gravity = gravity
        self.fade = fade
        self.shrink = shrink


class ParticleSystem:
    """Manages all active particles in one flat list."""

    def __init__(self):
        self.particles: list[Particle] = []

    def update(self):
        alive = []
        for p in self.particles:
            p.life -= 1
            if p.life <= 0:
                continue
            p.x += p.vx
            p.y += p.vy
            p.vy += p.gravity
            alive.append(p)
        self.particles = alive

    def draw(self, surface: pygame.Surface):
        for p in self.particles:
            t = p.life / p.max_life  # 1.0 → 0.0
            alpha = int(255 * t) if p.fade else 255
            sz = max(1, int(p.size * t)) if p.shrink else max(1, int(p.size))

            if sz <= 2:
                # Tiny dot — direct pixel
                if 0 <= int(p.x) < surface.get_width() and 0 <= int(p.y) < surface.get_height():
                    try:
                        c = (*p.color[:3], alpha)
                        s = pygame.Surface((sz * 2, sz * 2), pygame.SRCALPHA)
                        s.fill(c)
                        surface.blit(s, (int(p.x) - sz, int(p.y) - sz))
                    except Exception:
                        pass
            else:
                s = pygame.Surface((sz * 2 + 2, sz * 2 + 2), pygame.SRCALPHA)
                c = (*p.color[:3], alpha)
                pygame.draw.circle(s, c, (sz + 1, sz + 1), sz)
                surface.blit(s, (int(p.x) - sz - 1, int(p.y) - sz - 1))

    # ------------------------------------------------------------------
    # Emitters
    # ------------------------------------------------------------------
    def emit_burst(self, x, y, color, count=12, speed=3.0,
                   life=25, size=4, gravity=0.05):
        """Radial burst (coin/powerup collection)."""
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            spd = random.uniform(speed * 0.4, speed)
            vx = math.cos(angle) * spd
            vy = math.sin(angle) * spd
            c = tuple(min(255, max(0, ch + random.randint(-20, 20)))
                      for ch in color[:3])
            self.particles.append(
                Particle(x, y, vx, vy,
                         life=random.randint(life // 2, life),
                         color=c, size=random.randint(2, size),
                         gravity=gravity))

    def emit_dust(self, x, y, count=3):
        """Small ground dust behind player."""
        for _ in range(count):
            vx = random.uniform(-0.8, 0.8)
            vy = random.uniform(-1.5, -0.3)
            c = (180 + random.randint(-20, 20),
                 150 + random.randint(-20, 20),
                 100 + random.randint(-20, 20))
            self.particles.append(
                Particle(x + random.randint(-8, 8),
                         y + random.randint(-2, 2),
                         vx, vy,
                         life=random.randint(12, 22),
                         color=c, size=random.randint(2, 4),
                         gravity=0.04))

    def emit_torch(self, x, y, count=2):
        """Torch flame particles (upward, warm colors)."""
        for _ in range(count):
            vx = random.uniform(-0.6, 0.6)
            vy = random.uniform(-2.5, -0.8)
            r = random.choice([
                (255, 160, 30),
                (255, 100, 20),
                (255, 200, 60),
                (255, 80, 10),
            ])
            self.particles.append(
                Particle(x + random.randint(-4, 4),
                         y + random.randint(-3, 3),
                         vx, vy,
                         life=random.randint(15, 30),
                         color=r, size=random.randint(3, 6),
                         gravity=-0.02))

    def emit_speed_lines(self, screen_width, screen_height, count=2):
        """Vertical speed lines rushing past."""
        for _ in range(count):
            x = random.randint(0, screen_width)
            self.particles.append(
                Particle(x, -5, 0, random.uniform(12, 20),
                         life=random.randint(20, 40),
                         color=(255, 255, 255),
                         size=1, gravity=0, fade=True, shrink=False))

    def emit_sparkle(self, x, y, color, count=4):
        """Small twinkling sparkles."""
        for _ in range(count):
            vx = random.uniform(-1.5, 1.5)
            vy = random.uniform(-2, 0.5)
            self.particles.append(
                Particle(x + random.randint(-6, 6),
                         y + random.randint(-6, 6),
                         vx, vy,
                         life=random.randint(10, 20),
                         color=color, size=random.randint(1, 3),
                         gravity=0.03))

    def emit_trail(self, x, y, color, count=2):
        """Trailing glow behind moving objects."""
        for _ in range(count):
            self.particles.append(
                Particle(x + random.randint(-3, 3),
                         y + random.randint(-3, 3),
                         random.uniform(-0.2, 0.2),
                         random.uniform(0.5, 1.5),
                         life=random.randint(8, 16),
                         color=color, size=random.randint(2, 5),
                         gravity=0))
