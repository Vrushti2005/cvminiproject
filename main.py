"""
main.py — Entry point for the Dash Runner game.

Run:
    pip install pygame-ce   (or pip install pygame)
    python main.py
"""

import pygame
from game_manager import GameManager
from player import SCREEN_WIDTH, SCREEN_HEIGHT


def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Dash Runner — Endless Runner Game")

    game = GameManager(screen)
    game.run()


if __name__ == "__main__":
    main()
