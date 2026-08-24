"""Текстовое представление карты и состояния игры."""

from __future__ import annotations

from .enums import OrderStatus
from .map_data import GRID_SIZE, ZONE_GRID, ZONE_PROFILES
from .models import GameState, Order, Rover


def render_map(orders: list[Order]) -> str:
    order_coords = {o.coord for o in orders if o.status == OrderStatus.PENDING}

    header = "    " + " ".join(f"{c:>2}" for c in range(GRID_SIZE))
    lines = [header]
    for row in range(GRID_SIZE):
        cells = []
        for col in range(GRID_SIZE):
            coord = (row, col)
            if coord in order_coords:
                cells.append(" *")
            else:
                cells.append(f" {ZONE_PROFILES[ZONE_GRID[row][col]].symbol}")
        lines.append(f"{row:>3} " + " ".join(cells))
    legend = "Легенда: Б-база  П-равнина  В-плоскогорье  К-кратер  *-есть заказ"
    return "\n".join(lines) + "\n" + legend


def render_orders(orders: list[Order]) -> str:
    pending = [o for o in orders if o.status == OrderStatus.PENDING]
    if not pending:
        return "Нет активных заказов."
    rows = ["ID       Коорд.   Вес(кг)  Награда  Срочность(дн)"]
    for o in pending:
        rows.append(
            f"{o.order_id:<8} {str(o.coord):<8} {o.weight_kg:>7.1f} "
            f"{o.reward:>8} {o.urgency_days:>13}"
        )
    return "\n".join(rows)


def render_rovers(rovers: list[Rover]) -> str:
    rows = ["ID   Имя         Грузопод.   Батарея  Статус"]
    for r in rovers:
        rows.append(
            f"{r.rover_id:<4} {r.name:<11} {r.capacity_kg:>8.1f}кг "
            f"{r.battery_pct:>7.0f}%  {r.status.value}"
        )
    return "\n".join(rows)


def render_status(state: GameState) -> str:
    return (
        f"День {state.day}/{state.max_days} | Деньги: {state.money} кредитов | "
        f"Рейтинг базы: {state.base_rating}"
    )
