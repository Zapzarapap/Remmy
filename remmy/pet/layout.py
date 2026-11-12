"""Feste Plätze im Gehege und Ruheplätze der Rückzugsorte (alles in Szenen-Pixeln)."""

from __future__ import annotations

from dataclasses import dataclass

from .habitats import FLOOR, HABITATS, W

ANIMAL_W = ANIMAL_H = 24


@dataclass
class Layout:
    land: tuple[int, int]               # x-Bereich, in dem das Tier an Land laufen kann (linke Kante)
    water: tuple[int, int] | None       # x-Bereich im Wasser (linke Kante des Tiers)
    shore: int                          # Uferlinie (x), 0 = kein Wasser
    home_x: int
    toy_land_x: int
    toy_water_x: int
    ground_deco: list[int]
    water_deco: list[int]
    hang_x: int


def layout(habitat: str) -> Layout:
    water = HABITATS[habitat][2]
    if water:
        shore = water[0]
        return Layout(land=(2, shore - ANIMAL_W + 2), water=(shore + 2, W - ANIMAL_W - 2), shore=shore,
                      home_x=2, toy_land_x=shore - 14, toy_water_x=shore + 26,
                      ground_deco=[shore - 6, 24, 36], water_deco=[shore + 10, shore + 34],
                      hang_x=40)
    return Layout(land=(2, W - ANIMAL_W - 2), water=None, shore=0, home_x=3, toy_land_x=74,
                  toy_water_x=0, ground_deco=[58, 90, 44], water_deco=[], hang_x=60)


@dataclass
class Rest:
    dx: int            # linke Kante des Tiers relativ zur linken Kante des Rückzugsorts
    dy: int            # Höhe über dem Boden (negativ = höher)
    behind: bool       # Tier hinter dem Gegenstand zeichnen (sitzt „drin“)


# Ruheplätze je Rückzugsort
REST = {
    "kennel": Rest(4, 0, False),
    "dog_basket": Rest(3, -6, True),
    "dog_tipi": Rest(2, 0, False),
    "cat_tree": Rest(-3, -27, False),
    "cat_cave": Rest(1, 0, False),
    "cat_box": Rest(0, -9, True),
    "bird_house": Rest(-3, -34, False),
    "bird_cage": Rest(0, -30, False),
    "bird_nest": Rest(0, -12, True),
    "turtle_cave": Rest(4, 0, False),
    "turtle_log": Rest(5, -12, False),
    "turtle_sun": Rest(0, -3, False),
    "otter_den": Rest(5, 0, False),
    "otter_raft": Rest(4, -6, False),
    "otter_rocks": Rest(3, -12, False),
}

FLOOR_Y = FLOOR
