"""
game_manager.py - City Dash Runner.

Vibrant city street endless runner. Player runs through a colorful
cartoon city, avoiding boxes/signs and collecting coins/power-ups.
Three lanes on a road, buildings on sides, blue sky above.
"""

import pygame
import random
import sys
import math

from player import (Player, LANE_X, LANE_COUNT, PLAYER_GROUND_Y,
                    SCREEN_WIDTH, SCREEN_HEIGHT, PLAYER_HEIGHT)
from obstacle import Obstacle
from coin import Coin, COIN_SCORE
from powerup import PowerUp, POWERUP_DURATION, POWERUP_COLORS
from particles import ParticleSystem

try:
    from cv_controller import VisionController
except Exception:
    VisionController = None

try:
    import cv2
except Exception:
    cv2 = None

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FPS = 60

ROAD_LEFT = SCREEN_WIDTH // 4 - 45
ROAD_RIGHT = 3 * SCREEN_WIDTH // 4 + 45
ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT

VP_X = SCREEN_WIDTH // 2
VP_Y = 100

INITIAL_SPAWN_INTERVAL = 70
MIN_SPAWN_INTERVAL = 20
INITIAL_OBSTACLE_SPEED = 6.5
SPEED_INCREMENT = 0.5
DIFFICULTY_INTERVAL = 400

COIN_SPAWN_INTERVAL = 35
COIN_GROUP_CHANCE = 0.35

POWERUP_SPAWN_INTERVAL = 600
POWERUP_SPAWN_CHANCE = 0.7

FONT_NAME = None

# Bright city colours
SKY_TOP = (135, 206, 250)
SKY_BOTTOM = (200, 230, 255)
ROAD_COLOR = (100, 100, 110)
ROAD_LIGHT = (130, 130, 140)
SIDEWALK = (190, 185, 175)
SIDEWALK_EDGE = (160, 155, 145)
LANE_LINE = (240, 240, 240)
CURB = (170, 165, 155)

# Building colour palettes
BUILDING_COLORS = [
    (220, 80, 80),    # Red shop
    (80, 160, 220),   # Blue shop
    (240, 190, 60),   # Yellow shop
    (100, 190, 100),  # Green
    (220, 130, 60),   # Orange
    (180, 100, 200),  # Purple
    (240, 120, 160),  # Pink
    (100, 200, 200),  # Teal
]


class GameManager:
    """Top-level game controller — City theme."""

    START = "start"
    RUNNING = "running"
    PAUSED = "paused"
    GAME_OVER = "game_over"

    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.clock = pygame.time.Clock()

        self.font_large = pygame.font.SysFont(FONT_NAME, 50, bold=True)
        self.font_medium = pygame.font.SysFont(FONT_NAME, 30)
        self.font_small = pygame.font.SysFont(FONT_NAME, 22)
        self.font_coin = pygame.font.SysFont(FONT_NAME, 24, bold=True)
        self.font_tiny = pygame.font.SysFont(FONT_NAME, 18)
        self.font_title = pygame.font.SysFont(FONT_NAME, 52, bold=True)

        self.particles = ParticleSystem()

        self.vision = None
        self.show_vision_preview = False
        self.last_vision_debug: dict[str, object] = {"status": "disabled"}
        if VisionController is not None:
            try:
                self.vision = VisionController()
                self.last_vision_debug = {"status": "init"}
            except Exception as exc:
                print(f"Vision controls disabled: {exc}")

        # Pre-generate random building data (so they don't flicker)
        random.seed(42)
        self._buildings_left = self._gen_buildings("left")
        self._buildings_right = self._gen_buildings("right")
        random.seed()

        self._reset()

    def _gen_buildings(self, side):
        """Generate building data for one side."""
        buildings = []
        y = VP_Y + 10
        while y < SCREEN_HEIGHT + 60:
            h = random.randint(60, 120)
            color = random.choice(BUILDING_COLORS)
            awning_color = random.choice(BUILDING_COLORS)
            has_sign = random.random() > 0.4
            sign_text = random.choice(["SHOP", "CAFE", "ARCADE", "PIZZA",
                                       "BOOKS", "TOYS", "FOOD", "MUSIC"])
            buildings.append({
                "y": y, "h": h, "color": color,
                "awning": awning_color, "has_sign": has_sign,
                "sign_text": sign_text,
                "window_count": random.randint(1, 3),
            })
            y += h + random.randint(2, 6)
        return buildings

    # ------------------------------------------------------------------
    def run(self):
        while True:
            self.clock.tick(FPS)
            self._handle_events()
            if self.state == self.RUNNING:
                self._update()
            self._draw()
            pygame.display.flip()

    def _reset(self):
        self.state = self.START
        self.player = Player()
        self.obstacles: list[Obstacle] = []
        self.coins: list[Coin] = []
        self.powerups: list[PowerUp] = []
        self.score = 0
        self.coin_count = 0
        self.frames = 0
        self.obstacle_speed = INITIAL_OBSTACLE_SPEED
        self.spawn_timer = 0
        self.spawn_interval = INITIAL_SPAWN_INTERVAL
        self.coin_spawn_timer = 0
        self.powerup_spawn_timer = 0
        self.last_difficulty_tier = 0
        self.road_line_offset = 0.0
        self.active_powerups: dict[str, int] = {}
        self._popups: list[list] = []
        self.particles.particles.clear()
        self._shake_frames = 0
        self._shake_intensity = 0

    def _shutdown(self):
        if self.vision is not None:
            self.vision.close()
            self.vision = None

    # ------------------------------------------------------------------
    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._shutdown()
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self._shutdown()
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_v:
                self.show_vision_preview = not self.show_vision_preview

            if self.state == self.START:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    self.state = self.RUNNING
            elif self.state == self.RUNNING:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
                    self.state = self.PAUSED
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self._pause_button_rect().collidepoint(event.pos):
                        self.state = self.PAUSED
                        return
                self.player.handle_event(event)
            elif self.state == self.PAUSED:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
                    self.state = self.RUNNING
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self._pause_button_rect().collidepoint(event.pos):
                        self.state = self.RUNNING
            elif self.state == self.GAME_OVER:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    self._reset()
                    self.state = self.RUNNING

    # ------------------------------------------------------------------
    def _update(self):
        self.frames += 1
        self.particles.update()

        if self.frames % 3 == 0:
            pts = 2 if "x2" in self.active_powerups else 1
            self.score += pts

        tier = self.score // DIFFICULTY_INTERVAL
        if tier > self.last_difficulty_tier:
            self.last_difficulty_tier = tier
            self.obstacle_speed += SPEED_INCREMENT
            self.spawn_interval = max(MIN_SPAWN_INTERVAL,
                                      self.spawn_interval - 4)

        self.road_line_offset = (self.road_line_offset + self.obstacle_speed) % 40

        expired = []
        for kind in list(self.active_powerups):
            self.active_powerups[kind] -= 1
            if self.active_powerups[kind] <= 0:
                expired.append(kind)
        for kind in expired:
            del self.active_powerups[kind]
            if kind == "shield":
                self.player.has_shield = False

        # Spawn obstacles
        self.spawn_timer += 1
        if self.spawn_timer >= self.spawn_interval:
            self.spawn_timer = 0
            last_lane = self.obstacles[-1].lane if self.obstacles else -1
            lane = random.choice([l for l in range(LANE_COUNT) if l != last_lane]) \
                   if last_lane != -1 else random.randint(0, LANE_COUNT - 1)
            self.obstacles.append(Obstacle(speed=self.obstacle_speed, lane=lane))

        # Spawn coins
        self.coin_spawn_timer += 1
        if self.coin_spawn_timer >= COIN_SPAWN_INTERVAL:
            self.coin_spawn_timer = 0
            occupied = {o.lane for o in self.obstacles if o.y < 100}
            free_lanes = [l for l in range(LANE_COUNT) if l not in occupied]
            if not free_lanes:
                free_lanes = list(range(LANE_COUNT))
            clane = random.choice(free_lanes)
            if random.random() < COIN_GROUP_CHANCE:
                n = random.randint(3, 5)
                for i in range(n):
                    self.coins.append(Coin(speed=self.obstacle_speed,
                                           lane=clane, y=-30.0 - i * 40))
            else:
                self.coins.append(Coin(speed=self.obstacle_speed, lane=clane))

        # Spawn power-ups
        self.powerup_spawn_timer += 1
        if self.powerup_spawn_timer >= POWERUP_SPAWN_INTERVAL:
            self.powerup_spawn_timer = 0
            if random.random() < POWERUP_SPAWN_CHANCE:
                occupied = {o.lane for o in self.obstacles if o.y < 80}
                free_lanes = [l for l in range(LANE_COUNT) if l not in occupied]
                if not free_lanes:
                    free_lanes = list(range(LANE_COUNT))
                plane = random.choice(free_lanes)
                self.powerups.append(PowerUp(speed=self.obstacle_speed, lane=plane))

        # Update entities
        self._apply_vision_controls()
        self.player.update()
        for obs in self.obstacles:
            obs.update()
        for c in self.coins:
            c.update()
        for p in self.powerups:
            p.update()

        self.obstacles = [o for o in self.obstacles if o.active]
        self.coins = [c for c in self.coins if c.active]
        self.powerups = [p for p in self.powerups if p.active]

        # Magnet effect
        if "magnet" in self.active_powerups:
            for c in self.coins:
                if not c.collected:
                    diff = self.player.x - c.x
                    c.x += diff * 0.12

        # Dust particles
        if self.frames % 4 == 0 and not self.player.is_jumping:
            self.particles.emit_dust(self.player.x, self.player.y)

        # Speed lines
        if "speed" in self.active_powerups and self.frames % 2 == 0:
            self.particles.emit_speed_lines(SCREEN_WIDTH, SCREEN_HEIGHT, 3)

        # Collisions: obstacles
        player_rect = self.player.rect
        for obs in self.obstacles:
            if player_rect.colliderect(obs.rect):
                if obs.kind == "barrier" and not self.player.is_jumping:
                    if self._use_shield():
                        obs.active = False
                    else:
                        self._shake_frames = 15
                        self._shake_intensity = 8
                        self.particles.emit_burst(
                            self.player.x, self.player.y - 30,
                            (200, 160, 100), count=20, speed=4, life=25)
                        self.state = self.GAME_OVER
                        return
                elif obs.kind == "overhead" and not self.player.is_ducking:
                    if self._use_shield():
                        obs.active = False
                    else:
                        self._shake_frames = 15
                        self._shake_intensity = 8
                        self.particles.emit_burst(
                            self.player.x, self.player.y - 30,
                            (220, 80, 80), count=20, speed=4, life=25)
                        self.state = self.GAME_OVER
                        return

        # Collisions: coins
        for c in self.coins:
            if not c.collected and player_rect.colliderect(c.rect):
                c.collected = True
                c.active = False
                self.coin_count += 1
                bonus = COIN_SCORE * (2 if "x2" in self.active_powerups else 1)
                self.score += bonus
                self._popups.append([c.x, c.y, f"+{bonus}", 30, (255, 220, 50)])
                self.particles.emit_burst(c.x, c.y, (255, 220, 60),
                                          count=10, speed=2.5, life=18, size=3)

        # Collisions: power-ups
        for p in self.powerups:
            if not p.collected and player_rect.colliderect(p.rect):
                p.collected = True
                p.active = False
                self._activate_powerup(p.kind)
                label = {"shield": "SHIELD!", "magnet": "MAGNET!",
                         "x2": "2x SCORE!", "speed": "SPEED BOOST!"}
                color = POWERUP_COLORS[p.kind]
                self._popups.append([p.x, p.y, label[p.kind], 45, color])
                self.particles.emit_burst(p.x, p.y, color,
                                          count=14, speed=3, life=22, size=4)

        # Update popups
        for p in self._popups:
            p[1] -= 1.5
            p[3] -= 1
        self._popups = [p for p in self._popups if p[3] > 0]

        if self._shake_frames > 0:
            self._shake_frames -= 1

    def _apply_vision_controls(self):
        if self.vision is None:
            return
        actions = self.vision.get_actions()
        self.last_vision_debug = self.vision.get_debug_state()
        if not actions:
            return
        lane = actions.get("lane")
        if lane is not None:
            self.player.set_lane(lane)
        if actions.get("jump"):
            self.player.jump()
        duck = actions.get("duck")
        if duck is not None:
            self.player.set_ducking(duck)

    def _use_shield(self) -> bool:
        if "shield" in self.active_powerups:
            del self.active_powerups["shield"]
            self.player.has_shield = False
            self._popups.append([self.player.x, self.player.y - 60,
                                 "SHIELD BREAK!", 40, (80, 180, 255)])
            self.particles.emit_burst(
                self.player.x, self.player.y - 30,
                (80, 200, 255), count=16, speed=3.5, life=20)
            return True
        return False

    def _activate_powerup(self, kind: str):
        self.active_powerups[kind] = POWERUP_DURATION
        if kind == "shield":
            self.player.has_shield = True

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _draw(self):
        shake_x, shake_y = 0, 0
        if self._shake_frames > 0:
            shake_x = random.randint(-self._shake_intensity, self._shake_intensity)
            shake_y = random.randint(-self._shake_intensity, self._shake_intensity)

        if shake_x != 0 or shake_y != 0:
            self.screen.fill((0, 0, 0))
            rs = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            self._draw_to_surface(rs)
            self.screen.blit(rs, (shake_x, shake_y))
        else:
            self._draw_to_surface(self.screen)

    def _draw_to_surface(self, surface):
        if self.state == self.START:
            self._draw_start_screen(surface)
        elif self.state == self.RUNNING:
            self._draw_game(surface)
        elif self.state == self.PAUSED:
            self._draw_game(surface)
            self._draw_pause_overlay(surface)
        elif self.state == self.GAME_OVER:
            self._draw_game(surface)
            self._draw_game_over_overlay(surface)

    def _pause_button_rect(self) -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH - 54, 44, 42, 28)

    # ------------------------------------------------------------------
    # City street background
    # ------------------------------------------------------------------
    def _draw_background(self, surface):
        # --- Full-width flat road covering the screen ---
        # Road margins (thin sidewalk strips on each side)
        SIDE_W = 18  # thin sidewalk strips

        # Sky band at the very top
        sky_h = 80
        for y in range(sky_h):
            t = y / sky_h
            r = int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * t)
            g = int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * t)
            b = int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * t)
            pygame.draw.line(surface, (r, g, b), (0, y), (SCREEN_WIDTH, y))

        # Clouds
        self._draw_cloud(surface, 60, 18, 38)
        self._draw_cloud(surface, 200, 10, 28)
        self._draw_cloud(surface, 350, 28, 32)
        self._draw_cloud(surface, 130, 45, 22)

        # Distant skyline silhouette
        skyline_color = (170, 190, 210)
        skyline_y = sky_h - 20
        points = [(0, skyline_y + 20)]
        x = 0
        while x < SCREEN_WIDTH:
            bw = random.Random(x * 7).randint(15, 35)
            bh = random.Random(x * 13).randint(8, 40)
            points.append((x, skyline_y + 20 - bh))
            points.append((x + bw, skyline_y + 20 - bh))
            x += bw + random.Random(x * 3).randint(2, 8)
        points.append((SCREEN_WIDTH, skyline_y + 20))
        points.append((SCREEN_WIDTH, skyline_y + 30))
        points.append((0, skyline_y + 30))
        pygame.draw.polygon(surface, skyline_color, points)

        # --- Road surface (full width, same thickness top to bottom) ---
        road_top = sky_h
        road_rect = pygame.Rect(SIDE_W, road_top,
                                SCREEN_WIDTH - SIDE_W * 2,
                                SCREEN_HEIGHT - road_top)
        # Slight gradient for road (darker at top, lighter near player)
        for y_pos in range(road_top, SCREEN_HEIGHT):
            t = (y_pos - road_top) / max(1, SCREEN_HEIGHT - road_top)
            gray = int(90 + 30 * t)
            pygame.draw.line(surface, (gray, gray, gray + 5),
                             (SIDE_W, y_pos), (SCREEN_WIDTH - SIDE_W, y_pos))

        # --- Sidewalk strips on edges ---
        pygame.draw.rect(surface, SIDEWALK,
                         pygame.Rect(0, road_top, SIDE_W, SCREEN_HEIGHT - road_top))
        pygame.draw.rect(surface, SIDEWALK,
                         pygame.Rect(SCREEN_WIDTH - SIDE_W, road_top,
                                     SIDE_W, SCREEN_HEIGHT - road_top))
        # Curb lines (bright edge between sidewalk and road)
        pygame.draw.line(surface, CURB,
                         (SIDE_W, road_top), (SIDE_W, SCREEN_HEIGHT), 2)
        pygame.draw.line(surface, CURB,
                         (SCREEN_WIDTH - SIDE_W, road_top),
                         (SCREEN_WIDTH - SIDE_W, SCREEN_HEIGHT), 2)

        # --- Lane dividers (straight white dashed lines) ---
        for i in range(LANE_COUNT - 1):
            lane_x = (LANE_X[i] + LANE_X[i + 1]) // 2
            for dy in range(int(-40 + self.road_line_offset),
                            SCREEN_HEIGHT + 40, 40):
                if road_top < dy < SCREEN_HEIGHT:
                    dash_len = 18
                    pygame.draw.line(surface, LANE_LINE,
                                     (lane_x, dy),
                                     (lane_x, min(dy + dash_len, SCREEN_HEIGHT)), 3)

        # --- Small building hints on sidewalk strips ---
        # Left side - tiny colored rectangles peeking from edge
        for by in range(road_top, SCREEN_HEIGHT, 60):
            bc = random.Random(by * 7).choice(BUILDING_COLORS)
            bh = random.Random(by * 13).randint(30, 55)
            pygame.draw.rect(surface, bc, pygame.Rect(0, by, SIDE_W - 2, bh))
            # Tiny window
            pygame.draw.rect(surface, (180, 220, 250),
                             pygame.Rect(3, by + 5, 6, 7))
        # Right side
        for by in range(road_top + 30, SCREEN_HEIGHT, 60):
            bc = random.Random(by * 11).choice(BUILDING_COLORS)
            bh = random.Random(by * 17).randint(30, 55)
            pygame.draw.rect(surface, bc,
                             pygame.Rect(SCREEN_WIDTH - SIDE_W + 2, by,
                                         SIDE_W - 2, bh))
            pygame.draw.rect(surface, (180, 220, 250),
                             pygame.Rect(SCREEN_WIDTH - SIDE_W + 5,
                                         by + 5, 6, 7))

    def _draw_cloud(self, surface, x, y, size):
        """Simple cartoon cloud."""
        c = (255, 255, 255)
        ca = (240, 245, 255)
        pygame.draw.ellipse(surface, ca,
                            pygame.Rect(x - size // 2, y - size // 4,
                                        size, size // 2))
        pygame.draw.ellipse(surface, c,
                            pygame.Rect(x - size // 3, y - size // 3,
                                        size * 2 // 3, size // 2))
        pygame.draw.ellipse(surface, c,
                            pygame.Rect(x, y - size // 4,
                                        size // 2, size // 3))

    def _draw_buildings(self, surface, buildings, side):
        """Draw buildings along one side of the road."""
        for b in buildings:
            y = b["y"]
            h = b["h"]

            # Calculate x position based on perspective
            t = max(0, min(1, (y - VP_Y) / (SCREEN_HEIGHT - VP_Y)))
            t_end = max(0, min(1, (y + h - VP_Y) / (SCREEN_HEIGHT - VP_Y)))

            if side == "left":
                road_lx = VP_X - 20 + int((ROAD_LEFT - VP_X + 20) * t)
                sw_w = max(2, int(22 * t))
                bx_right = road_lx - sw_w
                bx_left = max(0, bx_right - int(60 * t))
            else:
                road_rx = VP_X + 20 + int((ROAD_RIGHT - VP_X - 20) * t)
                sw_w = max(2, int(22 * t))
                bx_left = road_rx + sw_w
                bx_right = min(SCREEN_WIDTH, bx_left + int(60 * t))

            bw = bx_right - bx_left
            if bw < 8 or y + h < VP_Y:
                continue

            # Building body
            color = b["color"]
            darker = tuple(max(0, c - 30) for c in color)
            lighter = tuple(min(255, c + 40) for c in color)

            b_rect = pygame.Rect(bx_left, y, bw, h)
            pygame.draw.rect(surface, color, b_rect)
            # Side shading
            if side == "left":
                pygame.draw.rect(surface, lighter,
                                 pygame.Rect(bx_left, y, min(6, bw // 3), h))
            else:
                pygame.draw.rect(surface, darker,
                                 pygame.Rect(bx_right - min(6, bw // 3), y,
                                             min(6, bw // 3), h))

            # Windows
            if bw > 15 and h > 25:
                win_color = (180, 220, 250)
                win_shine = (220, 240, 255)
                ww = max(5, bw // 4)
                wh = max(5, min(12, h // 5))
                for wi in range(min(b["window_count"], bw // (ww + 4))):
                    wx = bx_left + 4 + wi * (ww + 3)
                    wy = y + 8
                    if wx + ww < bx_right - 2:
                        pygame.draw.rect(surface, win_color,
                                         pygame.Rect(wx, wy, ww, wh),
                                         border_radius=1)
                        pygame.draw.rect(surface, win_shine,
                                         pygame.Rect(wx + 1, wy + 1, ww // 2, wh // 2))
                        pygame.draw.rect(surface, darker,
                                         pygame.Rect(wx, wy, ww, wh), 1)

            # Awning
            if bw > 20 and h > 30:
                aw_color = b["awning"]
                aw_h = max(4, h // 8)
                aw_rect = pygame.Rect(bx_left - 2, y + h - aw_h - 2,
                                      bw + 4, aw_h)
                pygame.draw.rect(surface, aw_color, aw_rect, border_radius=2)
                # Stripes on awning
                stripe = tuple(min(255, c + 60) for c in aw_color)
                for sx in range(aw_rect.left, aw_rect.right, max(6, bw // 4)):
                    pygame.draw.line(surface, stripe,
                                     (sx, aw_rect.top), (sx, aw_rect.bottom), 2)

            # Sign board
            if b["has_sign"] and bw > 18:
                sign_font = self.font_tiny
                sign_surf = sign_font.render(b["sign_text"], True, (255, 255, 255))
                sw_actual = min(sign_surf.get_width() + 6, bw - 4)
                sh = sign_surf.get_height() + 4
                sign_rect = pygame.Rect(bx_left + (bw - sw_actual) // 2,
                                        y + h // 3, sw_actual, sh)
                if sign_rect.width > 10:
                    pygame.draw.rect(surface, darker, sign_rect, border_radius=2)
                    surface.blit(sign_surf,
                                 (sign_rect.x + 3, sign_rect.y + 2))

            # Building outline
            pygame.draw.rect(surface, darker, b_rect, 1)

    def _draw_street_details(self, surface):
        """Trees, bushes, and street objects along sidewalks."""
        # Trees at set Y positions
        tree_positions = [250, 400, 580]
        for ty in tree_positions:
            t = max(0, min(1, (ty - VP_Y) / (SCREEN_HEIGHT - VP_Y)))
            road_lx = VP_X - 20 + int((ROAD_LEFT - VP_X + 20) * t)
            road_rx = VP_X + 20 + int((ROAD_RIGHT - VP_X - 20) * t)
            sw_w = max(2, int(22 * t))
            tree_size = max(5, int(18 * t))

            # Left tree
            tx_l = road_lx - sw_w // 2
            # Trunk
            pygame.draw.rect(surface, (140, 100, 60),
                             pygame.Rect(tx_l - 2, ty - tree_size, 4, tree_size))
            # Canopy
            canopy_colors = [(80, 180, 80), (60, 160, 60), (100, 200, 100)]
            for i, cc in enumerate(canopy_colors):
                cr = tree_size - i * 3
                if cr > 2:
                    pygame.draw.circle(surface, cc,
                                       (tx_l, ty - tree_size - cr // 2 + i * 2), cr)

            # Right tree
            tx_r = road_rx + sw_w // 2
            pygame.draw.rect(surface, (140, 100, 60),
                             pygame.Rect(tx_r - 2, ty - tree_size, 4, tree_size))
            for i, cc in enumerate(canopy_colors):
                cr = tree_size - i * 3
                if cr > 2:
                    pygame.draw.circle(surface, cc,
                                       (tx_r, ty - tree_size - cr // 2 + i * 2), cr)

        # Small bushes at various positions
        bush_ys = [310, 500, 650]
        for by in bush_ys:
            t = max(0, min(1, (by - VP_Y) / (SCREEN_HEIGHT - VP_Y)))
            road_lx = VP_X - 20 + int((ROAD_LEFT - VP_X + 20) * t)
            road_rx = VP_X + 20 + int((ROAD_RIGHT - VP_X - 20) * t)
            sw_w = max(2, int(22 * t))
            bs = max(3, int(10 * t))

            # Left bush
            bx_l = road_lx - sw_w // 2
            pygame.draw.ellipse(surface, (70, 160, 70),
                                pygame.Rect(bx_l - bs, by - bs // 2,
                                            bs * 2, bs))
            pygame.draw.ellipse(surface, (90, 190, 90),
                                pygame.Rect(bx_l - bs + 2, by - bs // 2 + 1,
                                            bs * 2 - 4, bs - 3))

            # Right bush
            bx_r = road_rx + sw_w // 2
            pygame.draw.ellipse(surface, (70, 160, 70),
                                pygame.Rect(bx_r - bs, by - bs // 2,
                                            bs * 2, bs))

    # ------------------------------------------------------------------
    def _draw_game(self, surface):
        self._draw_background(surface)

        for c in self.coins:
            c.draw(surface)
        for p in self.powerups:
            p.draw(surface)
        for obs in self.obstacles:
            obs.draw(surface)
        self.player.draw(surface)
        self.particles.draw(surface)

        # Popups
        for px, py, txt, remaining, color in self._popups:
            alpha = min(255, remaining * 8)
            popup_surf = self.font_small.render(txt, True, color)
            popup_surf.set_alpha(alpha)
            # Shadow
            shadow_surf = self.font_small.render(txt, True, (0, 0, 0))
            shadow_surf.set_alpha(max(0, alpha // 2))
            surface.blit(shadow_surf, (int(px) - shadow_surf.get_width() // 2 + 1,
                                       int(py) + 1))
            surface.blit(popup_surf, (int(px) - popup_surf.get_width() // 2,
                                      int(py)))

        self._draw_hud(surface)

    def _draw_hud(self, surface):
        """Clean modern HUD with semi-transparent panels."""
        # Score panel
        panel = pygame.Surface((190, 72), pygame.SRCALPHA)
        pygame.draw.rect(panel, (0, 0, 0, 90), (0, 0, 190, 72), border_radius=12)
        pygame.draw.rect(panel, (255, 255, 255, 40), (0, 0, 190, 72), 2, border_radius=12)
        surface.blit(panel, (6, 6))

        # Score
        score_s = self.font_medium.render(f"Distance: {self.score}", True, (0, 0, 0))
        score_m = self.font_medium.render(f"Distance: {self.score}", True, (255, 255, 255))
        surface.blit(score_s, (16, 13))
        surface.blit(score_m, (14, 11))

        # Coin icon + count
        pygame.draw.circle(surface, (250, 200, 50), (24, 55), 10)
        pygame.draw.circle(surface, (255, 230, 100), (24, 55), 7)
        pygame.draw.circle(surface, (230, 180, 40), (24, 55), 10, 2)
        coin_txt = self.font_coin.render(f"x {self.coin_count}", True, (255, 240, 100))
        surface.blit(coin_txt, (38, 44))

        # Speed
        spd_panel = pygame.Surface((95, 24), pygame.SRCALPHA)
        pygame.draw.rect(spd_panel, (0, 0, 0, 80), (0, 0, 95, 24), border_radius=6)
        surface.blit(spd_panel, (SCREEN_WIDTH - 103, 8))
        spd = self.font_tiny.render(f"Speed: {self.obstacle_speed:.1f}",
                                     True, (255, 255, 255))
        surface.blit(spd, (SCREEN_WIDTH - spd.get_width() - 14, 11))

        # Pause button
        pr = self._pause_button_rect()
        pygame.draw.rect(surface, (0, 0, 0, 120), pr, border_radius=8)
        pygame.draw.rect(surface, (255, 255, 255, 80), pr, 2, border_radius=8)
        lbl_text = "PLAY" if self.state == self.PAUSED else "II"
        lbl = self.font_tiny.render(lbl_text, True, (255, 255, 255))
        surface.blit(lbl, (pr.centerx - lbl.get_width() // 2,
                           pr.centery - lbl.get_height() // 2))

        # Vision debug
        if self.vision is not None:
            dbg = self.last_vision_debug or {}
            status = dbg.get("status", "?")
            lane = dbg.get("lane")
            jump = dbg.get("jump")
            duck = dbg.get("duck")
            lane_txt = "-" if lane is None else str(lane)
            jump_txt = "Y" if jump else "N"
            duck_txt = "Y" if duck else "N"
            cv_txt = f"CV {status} L:{lane_txt} J:{jump_txt} D:{duck_txt}"
            cv_bg = pygame.Surface((len(cv_txt) * 8 + 16, 22), pygame.SRCALPHA)
            pygame.draw.rect(cv_bg, (0, 0, 0, 80), cv_bg.get_rect(), border_radius=4)
            surface.blit(cv_bg, (8, 84))
            cv_surf = self.font_tiny.render(cv_txt, True, (200, 230, 255))
            surface.blit(cv_surf, (14, 86))

        # Power-up indicators
        y_off = 38
        for kind, remaining in self.active_powerups.items():
            color = POWERUP_COLORS[kind]
            label = {"shield": "Shield", "magnet": "Magnet",
                     "x2": "2x Score", "speed": "Speed Boost"}[kind]
            bar_w = 65
            bar_fill = int(bar_w * remaining / POWERUP_DURATION)

            pu_bg = pygame.Surface((bar_w + 22, 30), pygame.SRCALPHA)
            pygame.draw.rect(pu_bg, (0, 0, 0, 80), (0, 0, bar_w + 22, 30),
                             border_radius=6)
            surface.blit(pu_bg, (SCREEN_WIDTH - bar_w - 30, y_off - 3))

            lbl = self.font_tiny.render(label, True, color)
            surface.blit(lbl, (SCREEN_WIDTH - bar_w - 24, y_off))

            bar_x = SCREEN_WIDTH - bar_w - 24
            bar_y = y_off + 19
            pygame.draw.rect(surface, (60, 60, 60),
                             pygame.Rect(bar_x, bar_y, bar_w, 6), border_radius=3)
            if bar_fill > 0:
                pygame.draw.rect(surface, color,
                                 pygame.Rect(bar_x, bar_y, bar_fill, 6),
                                 border_radius=3)

            y_off += 34

        # Controls hint
        esc = self.font_tiny.render("ESC to Exit | V for Camera",
                                     True, (255, 255, 255, 150))
        esc_bg = pygame.Surface((esc.get_width() + 12, 22), pygame.SRCALPHA)
        pygame.draw.rect(esc_bg, (0, 0, 0, 60), esc_bg.get_rect(), border_radius=4)
        surface.blit(esc_bg, (6, SCREEN_HEIGHT - 26))
        surface.blit(esc, (12, SCREEN_HEIGHT - 24))

        # Camera preview
        if self.show_vision_preview and self.vision is not None and cv2 is not None:
            frame = self.vision.last_frame
            if frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w = rgb.shape[:2]
                surf = pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB")
                pw = 160
                ph = int(pw * h / w)
                surf = pygame.transform.smoothscale(surf, (pw, ph))
                bx = SCREEN_WIDTH - pw - 12
                by = SCREEN_HEIGHT - ph - 12
                border = pygame.Rect(bx - 2, by - 2, pw + 4, ph + 4)
                pygame.draw.rect(surface, (255, 255, 255), border, 2, border_radius=4)
                surface.blit(surf, (bx, by))

    # ------------------------------------------------------------------
    def _draw_pause_overlay(self, surface):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surface.blit(overlay, (0, 0))

        pw, ph = 280, 120
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, (255, 255, 255, 220), (0, 0, pw, ph),
                         border_radius=16)
        pygame.draw.rect(panel, (80, 160, 220), (0, 0, pw, ph),
                         3, border_radius=16)
        surface.blit(panel, (SCREEN_WIDTH // 2 - pw // 2, 190))

        paused = self.font_large.render("PAUSED", True, (60, 60, 60))
        surface.blit(paused,
                     (SCREEN_WIDTH // 2 - paused.get_width() // 2, 208))
        hint = self.font_small.render("Press P to resume",
                                       True, (120, 120, 120))
        surface.blit(hint,
                     (SCREEN_WIDTH // 2 - hint.get_width() // 2, 266))

    # ------------------------------------------------------------------
    def _draw_start_screen(self, surface):
        # Sky gradient
        for y in range(SCREEN_HEIGHT):
            t = y / SCREEN_HEIGHT
            r = int(135 + (80 - 135) * t * 0.3)
            g = int(206 + (160 - 206) * t * 0.3)
            b = int(250 + (200 - 250) * t * 0.3)
            pygame.draw.line(surface, (r, g, b), (0, y), (SCREEN_WIDTH, y))

        tick = pygame.time.get_ticks()

        # Clouds
        cloud_offset = (tick // 30) % SCREEN_WIDTH
        for cx_base, cy, sz in [(100, 60, 50), (300, 40, 40), (180, 90, 35)]:
            cx = (cx_base + cloud_offset) % (SCREEN_WIDTH + 80) - 40
            self._draw_cloud(surface, cx, cy, sz)

        # Decorative city silhouette at bottom
        for x in range(0, SCREEN_WIDTH, 25):
            bh = random.Random(x * 7).randint(40, 120)
            bc = random.Random(x * 3).choice(BUILDING_COLORS)
            bc_dim = tuple(max(0, c - 60) for c in bc)
            pygame.draw.rect(surface, bc_dim,
                             pygame.Rect(x, SCREEN_HEIGHT - bh, 22, bh))
            # Windows
            for wy in range(SCREEN_HEIGHT - bh + 6, SCREEN_HEIGHT - 10, 15):
                for wx in range(x + 3, x + 19, 8):
                    wc = (255, 240, 180) if random.Random(wx + wy).random() > 0.3 else (100, 120, 150)
                    pygame.draw.rect(surface, wc,
                                     pygame.Rect(wx, wy, 5, 7))

        # Road at bottom
        pygame.draw.rect(surface, (90, 90, 100),
                         pygame.Rect(0, SCREEN_HEIGHT - 30, SCREEN_WIDTH, 30))
        # Lane lines
        for x in range(0, SCREEN_WIDTH, 30):
            pygame.draw.rect(surface, (240, 240, 240),
                             pygame.Rect(x, SCREEN_HEIGHT - 16, 15, 3))

        # --- Title ---
        title_text = "CITY DASH"

        # Shadow layers
        ts = self.font_title.render(title_text, True, (40, 40, 80))
        surface.blit(ts, (SCREEN_WIDTH // 2 - ts.get_width() // 2 + 3, 83))

        # Main title — bright blue
        glow = int(200 + 55 * math.sin(tick * 0.004))
        title = self.font_title.render(title_text, True, (50, 130, min(255, glow)))
        surface.blit(title,
                     (SCREEN_WIDTH // 2 - title.get_width() // 2, 80))

        # Subtitle
        sub = self.font_small.render("Endless City Runner", True, (80, 100, 140))
        surface.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 140))

        # Divider line
        pygame.draw.line(surface, (100, 150, 220),
                         (SCREEN_WIDTH // 2 - 100, 170),
                         (SCREEN_WIDTH // 2 + 100, 170), 2)

        # Instructions
        instructions = [
            ("LEFT / RIGHT", "Switch lanes"),
            ("UP", "Jump over boxes"),
            ("DOWN (hold)", "Duck under signs"),
            ("V", "Toggle camera preview"),
            ("", ""),
            ("Collect coins & power-ups!", ""),
        ]
        y = 195
        for label, desc in instructions:
            if label and desc:
                lbl = self.font_small.render(label, True, (50, 130, 220))
                dsc = self.font_small.render(f"  {desc}", True, (80, 90, 110))
                tw = lbl.get_width() + dsc.get_width()
                surface.blit(lbl, (SCREEN_WIDTH // 2 - tw // 2, y))
                surface.blit(dsc, (SCREEN_WIDTH // 2 - tw // 2 + lbl.get_width(), y))
            elif label:
                lbl = self.font_small.render(label, True, (220, 160, 40))
                surface.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2, y))
            y += 30

        # Power-up legend
        y += 8
        legend = self.font_small.render("Power-ups:", True, (80, 100, 130))
        surface.blit(legend, (SCREEN_WIDTH // 2 - legend.get_width() // 2, y))
        y += 26
        pinfo = [
            ("S", "Shield - block 1 hit", POWERUP_COLORS["shield"]),
            ("M", "Magnet - attract coins", POWERUP_COLORS["magnet"]),
            ("2x", "Double score", POWERUP_COLORS["x2"]),
            (">>", "Speed Boost", POWERUP_COLORS["speed"]),
        ]
        for icon, desc, color in pinfo:
            # Icon circle
            pygame.draw.circle(surface, color,
                               (SCREEN_WIDTH // 2 - 98, y + 11), 11)
            pygame.draw.circle(surface, (255, 255, 255),
                               (SCREEN_WIDTH // 2 - 98, y + 11), 11, 2)
            itxt = self.font_tiny.render(icon, True, (255, 255, 255))
            surface.blit(itxt, (SCREEN_WIDTH // 2 - 98 - itxt.get_width() // 2,
                                y + 11 - itxt.get_height() // 2))
            dtxt = self.font_tiny.render(desc, True, (80, 90, 110))
            surface.blit(dtxt, (SCREEN_WIDTH // 2 - 78, y + 4))
            y += 26

        # Blinking prompt
        blink = (tick // 500) % 2 == 0
        pc = (50, 130, 220) if blink else (120, 170, 230)
        prompt = self.font_medium.render("Press ENTER to Start", True, pc)
        surface.blit(prompt,
                     (SCREEN_WIDTH // 2 - prompt.get_width() // 2,
                      SCREEN_HEIGHT - 100))

        esc = self.font_tiny.render("ESC to Exit", True, (140, 140, 160))
        surface.blit(esc, (SCREEN_WIDTH // 2 - esc.get_width() // 2,
                           SCREEN_HEIGHT - 55))

    # ------------------------------------------------------------------
    def _draw_game_over_overlay(self, surface):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        surface.blit(overlay, (0, 0))

        self.particles.update()
        self.particles.draw(surface)

        pw, ph = 300, 270
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, (255, 255, 255, 230), (0, 0, pw, ph),
                         border_radius=16)
        pygame.draw.rect(panel, (220, 70, 60), (0, 0, pw, ph),
                         3, border_radius=16)
        px = SCREEN_WIDTH // 2 - pw // 2
        py = 170
        surface.blit(panel, (px, py))

        # Title
        go = self.font_large.render("GAME OVER!", True, (220, 60, 50))
        surface.blit(go, (SCREEN_WIDTH // 2 - go.get_width() // 2, py + 18))

        pygame.draw.line(surface, (220, 70, 60),
                         (SCREEN_WIDTH // 2 - 80, py + 75),
                         (SCREEN_WIDTH // 2 + 80, py + 75), 2)

        # Stats
        sc = self.font_medium.render(f"Distance: {self.score}", True, (60, 60, 60))
        surface.blit(sc, (SCREEN_WIDTH // 2 - sc.get_width() // 2, py + 95))

        cc = self.font_medium.render(f"Coins: {self.coin_count}", True, (200, 160, 40))
        surface.blit(cc, (SCREEN_WIDTH // 2 - cc.get_width() // 2, py + 135))

        # Buttons
        tick = pygame.time.get_ticks()
        blink = (tick // 600) % 2 == 0
        rc = (50, 130, 220) if blink else (100, 160, 230)
        r = self.font_small.render("Press R to Retry", True, rc)
        surface.blit(r, (SCREEN_WIDTH // 2 - r.get_width() // 2, py + 195))

        e = self.font_small.render("Press ESC to Exit", True, (140, 140, 140))
        surface.blit(e, (SCREEN_WIDTH // 2 - e.get_width() // 2, py + 225))
