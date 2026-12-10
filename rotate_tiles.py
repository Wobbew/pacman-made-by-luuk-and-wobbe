# rotate_tiles.py - run once: python3 rotate_tiles.py
import pygame
from pathlib import Path

ASSETS = Path("assets")
SIZE = 32
pygame.init()


def rotate_value(v: int) -> int:
    """Wall bits after a 90 degree clockwise rotation."""
    return ((v << 1) | (v >> 3)) & 15


# base tile value -> number of distinct rotations
BASES = {0xA: 2, 0x4: 4, 0x6: 4, 0xB: 4}

for base, count in BASES.items():
    img = pygame.image.load(str(ASSETS / f"tile_{base:x}.png"))
    value = base
    for _ in range(count):
        pygame.image.save(img, str(ASSETS / f"tile_{value:x}.png"))
        img = pygame.transform.rotate(img, -90)  # -90 = clockwise
        value = rotate_value(value)

# tile_0: no walls (fully transparent)
empty = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
pygame.image.save(empty, str(ASSETS / "tile_0.png"))

# tile_f: all four walls (the four single-wall tiles stacked)
full = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
for v in (1, 2, 4, 8):
    full.blit(pygame.image.load(str(ASSETS / f"tile_{v:x}.png")), (0, 0))
pygame.image.save(full, str(ASSETS / "tile_f.png"))
print("done")