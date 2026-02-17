"""
game_manager.py - Temple Runner (Theme: Ancient Ruins Adventure).

Player runs upward through an ancient temple, avoiding traps and collecting treasures.
Obstacles, coins, and power-ups scroll downward.
Three vertical lanes. ESC to exit.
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

# Temple corridor / visual
ROAD_LEFT = SCREEN_WIDTH // 4 - 45
ROAD_RIGHT = 3 * SCREEN_WIDTH // 4 + 45
ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT

# Colours (Ancient Temple Theme)
COLOR_BG = (20, 15, 10)  # Dark stone
COLOR_ROAD = (140, 110, 70)  # Temple stone
COLOR_ROAD_EDGE = (220, 180, 100)  # Gold trim
COLOR_LANE_LINE = (100, 80, 60)  # Dark stone line
COLOR_GRASS_L = (50, 40, 30)  # Dark ruins
COLOR_GRASS_R = (55, 45, 35)  # Dark ruins

# Spawning (Faster & More Aggressive)
INITIAL_SPAWN_INTERVAL = 70
MIN_SPAWN_INTERVAL = 20
INITIAL_OBSTACLE_SPEED = 6.5
SPEED_INCREMENT = 0.5
DIFFICULTY_INTERVAL = 400

# Coin spawning (More frequent)
COIN_SPAWN_INTERVAL = 35
COIN_GROUP_CHANCE = 0.35

# Power-up spawning
POWERUP_SPAWN_INTERVAL = 600      # ~10 seconds between power-up spawn attempts
POWERUP_SPAWN_CHANCE = 0.7        # 70% chance each attempt

FONT_NAME = None


class GameManager:
    """Top-level game controller."""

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

        self.vision = None
        self.show_vision_preview = False
        self.last_vision_debug: dict[str, object] = {"status": "disabled"}
        if VisionController is not None:
            try:
                self.vision = VisionController()
                self.last_vision_debug = {"status": "init"}
            except Exception as exc:
                print(f"Vision controls disabled: {exc}")

        self._reset()

    # ------------------------------------------------------------------
    def run(self):
        while True:
            self.clock.tick(FPS)
            self._handle_events()
            if self.state == self.RUNNING:
                self._update()
            self._draw()
            pygame.display.flip()

    # ------------------------------------------------------------------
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

        # Active power-up timers: {"shield": remaining, "magnet": remaining, "x2": remaining}
        self.active_powerups: dict[str, int] = {}

        # Floating popups: [x, y, text, remaining_frames, color]
        self._popups: list[list] = []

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

            # ESC to exit from any state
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

        # Score (distance-based), doubled if x2 active
        if self.frames % 3 == 0:
            pts = 2 if "x2" in self.active_powerups else 1
            self.score += pts

        # Difficulty ramp
        tier = self.score // DIFFICULTY_INTERVAL
        if tier > self.last_difficulty_tier:
            self.last_difficulty_tier = tier
            self.obstacle_speed += SPEED_INCREMENT
            self.spawn_interval = max(MIN_SPAWN_INTERVAL,
                                      self.spawn_interval - 4)

        # Road line scroll
        self.road_line_offset = (self.road_line_offset + self.obstacle_speed) % 40

        # --- Tick power-up timers ---
        expired = []
        for kind in list(self.active_powerups):
            self.active_powerups[kind] -= 1
            if self.active_powerups[kind] <= 0:
                expired.append(kind)
        for kind in expired:
            del self.active_powerups[kind]
            if kind == "shield":
                self.player.has_shield = False

        # --- Spawn obstacles ---
        self.spawn_timer += 1
        if self.spawn_timer >= self.spawn_interval:
            self.spawn_timer = 0
            last_lane = self.obstacles[-1].lane if self.obstacles else -1
            lane = random.choice([l for l in range(LANE_COUNT) if l != last_lane]) \
                   if last_lane != -1 else random.randint(0, LANE_COUNT - 1)
            self.obstacles.append(Obstacle(speed=self.obstacle_speed, lane=lane))

        # --- Spawn coins ---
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

        # --- Spawn power-ups ---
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

        # --- Update entities ---
        self._apply_vision_controls()
        self.player.update()
        for obs in self.obstacles:
            obs.update()
        for c in self.coins:
            c.update()
        for p in self.powerups:
            p.update()

        # Remove inactive
        self.obstacles = [o for o in self.obstacles if o.active]
        self.coins = [c for c in self.coins if c.active]
        self.powerups = [p for p in self.powerups if p.active]

        # --- Magnet effect: attract coins from adjacent lanes ---
        if "magnet" in self.active_powerups:
            for c in self.coins:
                if not c.collected:
                    # Move coin X toward player X
                    diff = self.player.x - c.x
                    c.x += diff * 0.12  # smooth pull

        # --- Collision: obstacles ---
        player_rect = self.player.rect
        for obs in self.obstacles:
            if player_rect.colliderect(obs.rect):
                if obs.kind == "barrier" and not self.player.is_jumping:
                    if self._use_shield():
                        obs.active = False  # destroy the obstacle
                    else:
                        self.state = self.GAME_OVER
                        return
                elif obs.kind == "overhead" and not self.player.is_ducking:
                    if self._use_shield():
                        obs.active = False
                    else:
                        self.state = self.GAME_OVER
                        return

        # --- Collision: coins ---
        for c in self.coins:
            if not c.collected and player_rect.colliderect(c.rect):
                c.collected = True
                c.active = False
                self.coin_count += 1
                bonus = COIN_SCORE * (2 if "x2" in self.active_powerups else 1)
                self.score += bonus
                self._popups.append([c.x, c.y, f"+{bonus}", 30, (255, 230, 80)])

        # --- Collision: power-ups ---
        for p in self.powerups:
            if not p.collected and player_rect.colliderect(p.rect):
                p.collected = True
                p.active = False
                self._activate_powerup(p.kind)
                label = {"shield": "SHIELD!", "magnet": "MAGNET!", "x2": "2x SCORE!"}
                color = POWERUP_COLORS[p.kind]
                self._popups.append([p.x, p.y, label[p.kind], 45, color])

        # --- Update popups ---
        for p in self._popups:
            p[1] -= 1.5
            p[3] -= 1
        self._popups = [p for p in self._popups if p[3] > 0]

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

    # ------------------------------------------------------------------
    def _use_shield(self) -> bool:
        """Consume the shield power-up if active. Returns True if shield was used."""
        if "shield" in self.active_powerups:
            del self.active_powerups["shield"]
            self.player.has_shield = False
            self._popups.append([self.player.x, self.player.y - 60,
                                 "SHIELD BREAK!", 40, (100, 180, 255)])
            return True
        return False

    def _activate_powerup(self, kind: str):
        """Activate a power-up (or refresh its timer)."""
        self.active_powerups[kind] = POWERUP_DURATION
        if kind == "shield":
            self.player.has_shield = True

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _draw(self):
        if self.state == self.START:
            self._draw_start_screen()
        elif self.state == self.RUNNING:
            self._draw_game()
        elif self.state == self.PAUSED:
            self._draw_game()
            self._draw_pause_overlay()
        elif self.state == self.GAME_OVER:
            self._draw_game()
            self._draw_game_over_overlay()

    def _pause_button_rect(self) -> pygame.Rect:
        width = 42
        height = 28
        x = SCREEN_WIDTH - width - 12
        y = 44
        return pygame.Rect(x, y, width, height)

    def _draw_background(self):
        self.screen.fill(COLOR_BG)

        # Temple ruins walls on sides
        pygame.draw.rect(self.screen, COLOR_GRASS_L,
                         pygame.Rect(0, 0, ROAD_LEFT, SCREEN_HEIGHT))
        pygame.draw.rect(self.screen, COLOR_GRASS_R,
                         pygame.Rect(ROAD_RIGHT, 0,
                                     SCREEN_WIDTH - ROAD_RIGHT, SCREEN_HEIGHT))
        
        # Decorative wall patterns (stone blocks)
        wall_color = (70, 55, 40)
        for x in range(0, ROAD_LEFT, 20):
            for y in range(0, SCREEN_HEIGHT, 30):
                if (x // 20 + y // 30) % 2 == 0:
                    pygame.draw.rect(self.screen, wall_color,
                                   pygame.Rect(x, y, 15, 20))
        for x in range(ROAD_RIGHT, SCREEN_WIDTH, 20):
            for y in range(0, SCREEN_HEIGHT, 30):
                if ((x - ROAD_RIGHT) // 20 + y // 30) % 2 == 0:
                    pygame.draw.rect(self.screen, wall_color,
                                   pygame.Rect(x, y, 15, 20))

        # Temple corridor floor
        pygame.draw.rect(self.screen, COLOR_ROAD,
                         pygame.Rect(ROAD_LEFT, 0, ROAD_WIDTH, SCREEN_HEIGHT))

        # Golden edge trim borders (ornamental)
        pygame.draw.line(self.screen, COLOR_ROAD_EDGE,
                         (ROAD_LEFT, 0), (ROAD_LEFT, SCREEN_HEIGHT), 4)
        pygame.draw.line(self.screen, COLOR_ROAD_EDGE,
                         (ROAD_RIGHT, 0), (ROAD_RIGHT, SCREEN_HEIGHT), 4)

        # Stone tile pattern in the corridor
        for i in range(LANE_COUNT - 1):
            lx = (LANE_X[i] + LANE_X[i + 1]) // 2
            for dy in range(int(-40 + self.road_line_offset),
                            SCREEN_HEIGHT + 40, 40):
                pygame.draw.line(self.screen, COLOR_LANE_LINE,
                                 (lx, dy), (lx, dy + 20), 2)

    def _draw_game(self):
        self._draw_background()

        # Coins
        for c in self.coins:
            c.draw(self.screen)

        # Power-ups
        for p in self.powerups:
            p.draw(self.screen)

        # Obstacles
        for obs in self.obstacles:
            obs.draw(self.screen)

        # Player
        self.player.draw(self.screen)

        # Popups
        for px, py, txt, remaining, color in self._popups:
            alpha = min(255, remaining * 8)
            popup_surf = self.font_small.render(txt, True, color)
            popup_surf.set_alpha(alpha)
            self.screen.blit(popup_surf, (int(px) - popup_surf.get_width() // 2,
                                          int(py)))

        # --- HUD ---
        # Title/Score header with theme
        score_shadow = self.font_medium.render(f"Distance: {self.score}", True, (0, 0, 0))
        score_surf = self.font_medium.render(f"Distance: {self.score}", True, (220, 200, 100))
        self.screen.blit(score_shadow, (12, 12))
        self.screen.blit(score_surf, (10, 10))

        # Treasures collected (better icon)
        coin_txt = self.font_coin.render(f"x {self.coin_count}", True, (220, 180, 60))
        pygame.draw.circle(self.screen, (255, 220, 80), (22, 57), 11)
        pygame.draw.circle(self.screen, (255, 240, 120), (22, 57), 8)
        pygame.draw.line(self.screen, (220, 180, 60), (18, 57), (26, 57), 2)  # Shine
        self.screen.blit(coin_txt, (36, 45))

        # Speed indicator
        spd = self.font_tiny.render(f"Speed: {self.obstacle_speed:.1f}", True,
                                     (200, 150, 100))
        self.screen.blit(spd, (SCREEN_WIDTH - spd.get_width() - 10, 10))

        # Pause button
        pause_rect = self._pause_button_rect()
        pygame.draw.rect(self.screen, (50, 40, 30), pause_rect, border_radius=6)
        pygame.draw.rect(self.screen, (200, 170, 90), pause_rect, 2, border_radius=6)
        if self.state == self.PAUSED:
            label = self.font_tiny.render("PLAY", True, (220, 200, 130))
        else:
            label = self.font_tiny.render("PAUSE", True, (220, 200, 130))
        self.screen.blit(label, (pause_rect.centerx - label.get_width() // 2,
                                 pause_rect.centery - label.get_height() // 2))

        # Vision debug (status + actions)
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
            cv_surf = self.font_tiny.render(cv_txt, True, (190, 200, 210))
            self.screen.blit(cv_surf, (10, 80))

        # Active power-up indicators (right side)
        y_offset = 35
        for kind, remaining in self.active_powerups.items():
            color = POWERUP_COLORS[kind]
            label = {"shield": "Shield", "magnet": "Magnet", "x2": "2x Score"}[kind]
            secs_left = remaining // FPS
            bar_width = 60
            bar_fill = int(bar_width * remaining / POWERUP_DURATION)

            # Label
            lbl = self.font_tiny.render(f"{label}", True, color)
            self.screen.blit(lbl, (SCREEN_WIDTH - bar_width - 18, y_offset))

            # Timer bar
            bar_x = SCREEN_WIDTH - bar_width - 18
            bar_y = y_offset + 18
            pygame.draw.rect(self.screen, (60, 60, 60),
                             pygame.Rect(bar_x, bar_y, bar_width, 6), border_radius=3)
            pygame.draw.rect(self.screen, color,
                             pygame.Rect(bar_x, bar_y, bar_fill, 6), border_radius=3)

            y_offset += 30

        # ESC hint (bottom-left)
        esc = self.font_tiny.render("ESC to Exit", True, (120, 120, 120))
        self.screen.blit(esc, (8, SCREEN_HEIGHT - 24))

        # Optional camera preview (toggle with V)
        if self.show_vision_preview and self.vision is not None and cv2 is not None:
            frame = self.vision.last_frame
            if frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w = rgb.shape[:2]
                surf = pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB")
                preview_w = 160
                preview_h = int(preview_w * h / w)
                surf = pygame.transform.smoothscale(surf, (preview_w, preview_h))
                x = SCREEN_WIDTH - preview_w - 10
                y = SCREEN_HEIGHT - preview_h - 10
                self.screen.blit(surf, (x, y))

    def _draw_pause_overlay(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))

        paused = self.font_large.render("PAUSED", True, (230, 200, 120))
        self.screen.blit(paused,
                         (SCREEN_WIDTH // 2 - paused.get_width() // 2, 200))
        hint = self.font_small.render("Press P or click PAUSE to resume", True,
                                      (190, 170, 120))
        self.screen.blit(hint,
                         (SCREEN_WIDTH // 2 - hint.get_width() // 2, 260))

    def _draw_start_screen(self):
        self.screen.fill((25, 20, 15))  # Dark stone background

        # Animated temple tile pattern
        t = pygame.time.get_ticks()
        for x in range(0, SCREEN_WIDTH, 30):
            for y in range(0, SCREEN_HEIGHT, 40):
                if (x // 30 + y // 40 + t // 500) % 3 != 0:
                    pygame.draw.rect(self.screen, (50, 40, 30),
                                   pygame.Rect(x, y, 25, 35))

        # Title - TEMPLE RUNNER
        title = self.font_large.render("TEMPLE RUNNER", True, (255, 200, 80))
        tr = title.get_rect(center=(SCREEN_WIDTH // 2, 120))
        self.screen.blit(title, tr)
        # Shadow
        title_shadow = self.font_large.render("TEMPLE RUNNER", True, (80, 60, 40))
        self.screen.blit(title_shadow, (tr.x + 2, tr.y + 2))

        # Subtitle
        sub = self.font_small.render("Ancient Ruins Adventure", True, (200, 160, 100))
        self.screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 170))

        # Decorative gold line
        pygame.draw.line(self.screen, (220, 180, 100),
                         (SCREEN_WIDTH // 2 - 120, 200),
                         (SCREEN_WIDTH // 2 + 120, 200), 3)

        # Instructions
        instructions = [
            ("LEFT / RIGHT", "Switch lanes"),
            ("UP", "Jump over barriers"),
            ("DOWN (hold)", "Duck under obstacles"),
            ("V", "Toggle camera preview"),
            ("", ""),
            ("Collect coins & power-ups!", ""),
        ]
        y = 240
        for label, desc in instructions:
            if label and desc:
                lbl = self.font_small.render(label, True, (0, 200, 255))
                dsc = self.font_small.render(f"  {desc}", True, (180, 200, 220))
                total_w = lbl.get_width() + dsc.get_width()
                self.screen.blit(lbl, (SCREEN_WIDTH // 2 - total_w // 2, y))
                self.screen.blit(dsc, (SCREEN_WIDTH // 2 - total_w // 2 + lbl.get_width(), y))
            elif label:
                lbl = self.font_small.render(label, True, (255, 220, 100))
                self.screen.blit(lbl, (SCREEN_WIDTH // 2 - lbl.get_width() // 2, y))
            y += 32

        # Power-up legend
        y += 10
        legend_title = self.font_small.render("Power-ups:", True, (200, 200, 220))
        self.screen.blit(legend_title, (SCREEN_WIDTH // 2 - legend_title.get_width() // 2, y))
        y += 28
        powerup_info = [
            ("S", "Shield - block 1 hit", POWERUP_COLORS["shield"]),
            ("M", "Magnet - collect all coins", POWERUP_COLORS["magnet"]),
            ("2x", "Double score bonus", POWERUP_COLORS["x2"]),
            ("v", "Speed Boost for 8 sec", POWERUP_COLORS["speed"]),
        ]
        for icon, desc, color in powerup_info:
            # Icon box
            pygame.draw.rect(self.screen, color,
                             pygame.Rect(SCREEN_WIDTH // 2 - 110, y + 2, 22, 22),
                             border_radius=4)
            itxt = self.font_tiny.render(icon, True, (255, 255, 255))
            self.screen.blit(itxt, (SCREEN_WIDTH // 2 - 110 +
                                    (22 - itxt.get_width()) // 2, y + 4))
            dtxt = self.font_tiny.render(desc, True, (170, 180, 200))
            self.screen.blit(dtxt, (SCREEN_WIDTH // 2 - 80, y + 4))
            y += 26

        # Blinking prompt
        blink = (t // 500) % 2 == 0
        prompt_color = (255, 255, 100) if blink else (180, 180, 60)
        prompt = self.font_medium.render("Press ENTER to Start", True, prompt_color)
        self.screen.blit(prompt,
                         (SCREEN_WIDTH // 2 - prompt.get_width() // 2,
                          SCREEN_HEIGHT - 110))

        # ESC hint
        esc = self.font_tiny.render("ESC to Exit", True, (100, 100, 100))
        self.screen.blit(esc, (SCREEN_WIDTH // 2 - esc.get_width() // 2,
                               SCREEN_HEIGHT - 60))

    def _draw_game_over_overlay(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))

        # Game Over
        go = self.font_large.render("CAVE COLLAPSED!", True, (255, 80, 60))
        self.screen.blit(go, (SCREEN_WIDTH // 2 - go.get_width() // 2, 180))
        go_shadow = self.font_large.render("CAVE COLLAPSED!", True, (100, 30, 20))
        self.screen.blit(go_shadow, (SCREEN_WIDTH // 2 - go_shadow.get_width() // 2 + 2, 182))

        # Distance traveled
        sc = self.font_medium.render(f"Distance: {self.score}", True, (220, 180, 100))
        self.screen.blit(sc, (SCREEN_WIDTH // 2 - sc.get_width() // 2, 280))

        # Treasures collected
        cc = self.font_medium.render(f"Treasures: {self.coin_count}", True, (220, 180, 60))
        self.screen.blit(cc, (SCREEN_WIDTH // 2 - cc.get_width() // 2, 325))

        # Restart / Exit
        r = self.font_small.render("Press R to Retry", True, (180, 160, 120))
        self.screen.blit(r, (SCREEN_WIDTH // 2 - r.get_width() // 2, 400))

        e = self.font_small.render("Press ESC to Exit", True, (140, 120, 80))
        self.screen.blit(e, (SCREEN_WIDTH // 2 - e.get_width() // 2, 435))
