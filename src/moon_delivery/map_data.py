"""Статическое описание карты Луны: сетка зон и их характеристики."""

from __future__ import annotations

from dataclasses import dataclass

from .enums import ZoneType

GRID_SIZE = 5
BASE_COORD: tuple[int, int] = (2, 2)


@dataclass(frozen=True)
class ZoneProfile:
    """Игровые параметры, привязанные к типу зоны."""

    symbol: str
    label: str
    battery_cost_per_tile: float
    risk_per_tile: float  # вероятность (0..1) инцидента на каждой клетке пути


ZONE_PROFILES: dict[ZoneType, ZoneProfile] = {
    ZoneType.BASE: ZoneProfile("Б", "База", 0.0, 0.0),
    ZoneType.PLAIN: ZoneProfile("П", "Равнина", 4.0, 0.02),
    ZoneType.HIGHLAND: ZoneProfile("В", "Плоскогорье", 6.0, 0.05),
    ZoneType.CRATER: ZoneProfile("К", "Кратер", 9.0, 0.12),
}


def build_zone_grid() -> list[list[ZoneType]]:
    """5x5 карта: чем дальше от базы, тем выше риск и расход батареи."""
    grid: list[list[ZoneType]] = []
    for row in range(GRID_SIZE):
        line: list[ZoneType] = []
        for col in range(GRID_SIZE):
            if (row, col) == BASE_COORD:
                line.append(ZoneType.BASE)
                continue
            distance = max(abs(row - BASE_COORD[0]), abs(col - BASE_COORD[1]))
            if distance == 1:
                line.append(ZoneType.PLAIN)
            elif distance == 2 and (row + col) % 2 == 0:
                line.append(ZoneType.CRATER)
            else:
                line.append(ZoneType.HIGHLAND)
        grid.append(line)
    return grid


ZONE_GRID: list[list[ZoneType]] = build_zone_grid()


def zone_at(coord: tuple[int, int]) -> ZoneType:
    row, col = coord
    return ZONE_GRID[row][col]


def tile_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    """Чебышёвское расстояние — ровер умеет двигаться по диагонали."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))
