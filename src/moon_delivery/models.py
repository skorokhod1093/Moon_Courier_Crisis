"""Dataclass-сущности и DTO игры."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .enums import EventKind, OrderStatus, RoverStatus


@dataclass
class Rover:
    """Изменяемая сущность: ровер доставки."""

    rover_id: str
    name: str
    capacity_kg: float
    battery_pct: float = 100.0
    max_battery_pct: float = 100.0
    status: RoverStatus = RoverStatus.IDLE
    position: tuple[int, int] = (2, 2)

    def is_available(self) -> bool:
        return self.status == RoverStatus.IDLE


@dataclass
class Order:
    """Изменяемая сущность: заказ на доставку пайков."""

    order_id: str
    coord: tuple[int, int]
    weight_kg: float
    reward: int
    urgency_days: int
    status: OrderStatus = OrderStatus.PENDING

    def is_actionable(self) -> bool:
        return self.status == OrderStatus.PENDING


@dataclass(frozen=True)
class DeliveryRecord:
    """Неизменяемый DTO с результатом одной доставки."""

    delivery_id: str
    order_id: str
    rover_id: str
    day: int
    success: bool
    payout: int
    battery_spent: float
    note: str


@dataclass(frozen=True)
class GameEvent:
    """Неизменяемый DTO для журнала событий."""

    kind: EventKind
    day: int
    message: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


@dataclass
class GameState:
    """Агрегат изменяемого общего состояния партии."""

    day: int = 1
    money: int = 0
    base_rating: int = 100
    max_days: int = 15
