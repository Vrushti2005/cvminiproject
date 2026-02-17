# Dash Runner — 2D Endless Runner Game

A **Subway Surfers-inspired** 2D endless runner built with Python and Pygame.

## Setup

```bash
pip install pygame
python main.py
```

### Optional: Computer Vision Controls

```bash
pip install opencv-python mediapipe
```

Controls use your webcam to detect body movement. Move left/right to switch lanes,
jump to jump, and crouch to duck. Keyboard controls still work as a fallback.

## Controls

| Key | Action |
|-----|--------|
| ← → | Switch lanes |
| ↑ | Jump over barriers |
| ↓ (hold) | Duck under overhead obstacles |
| Enter | Start game |
| R | Restart after game over |

## Project Structure

| File | Purpose |
|------|---------|
| `main.py` | Entry point |
| `player.py` | Player class (lanes, jump, duck) |
| `obstacle.py` | Obstacle class (barrier / overhead) |
| `game_manager.py` | Game loop, states, scoring, rendering |

## Features

- Three-lane switching with smooth animation
- Jump physics (velocity + gravity)
- Duck mechanic for overhead obstacles
- Time-based scoring with increasing difficulty
- Scrolling cityscape background
- Start screen and Game Over screen
