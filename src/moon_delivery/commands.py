"""Операции игры, описанные через абстрактный класс Command.

Каждое игровое действие (отправка ровера, зарядка, смена дня) — это
отдельный класс, реализующий единый протокол ``Command.execute``.
"""

from __future__ import annotations

import random
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from . import map_data
from .enums import EventKind, OrderStatus, RoverStatus
from .exceptions import (
    InsufficientBatteryError,
    OrderUnavailableError,
    OverCapacityError,
    RoverUnavailableError,
)
from .map_data import ZONE_PROFILES, ZoneProfile, tile_distance, zone_at
from .models import DeliveryRecord, GameEvent, GameState, Order, Rover


@dataclass(frozen=True)
class CommandResult:
    """DTO с результатом выполнения любой команды."""

    message: str
    event: GameEvent


class GameContext:
    """Изменяемое состояние партии, с которым работают команды."""

    def __init__(self, state: GameState, rovers: list[Rover], orders: list[Order]) -> None:
        self.state = state
        self.rovers: dict[str, Rover] = {r.rover_id: r for r in rovers}
        self.orders: dict[str, Order] = {o.order_id: o for o in orders}
        self.deliveries: list[DeliveryRecord] = []


class Command(ABC):
    """Абстрактная операция над игровым контекстом."""

    @abstractmethod
    def execute(self, context: GameContext) -> CommandResult:
        """Выполнить операцию и вернуть её результат."""
        raise NotImplementedError


def _round_trip_battery_cost(distance: int, profile: ZoneProfile) -> float:
    """Расход батареи туда и обратно (клетки * стоимость * 2)."""
    return distance * profile.battery_cost_per_tile * 2


class DispatchCommand(Command):
    """Отправить ровер за заказом и сразу же разрешить рейс."""

    def __init__(self, rover_id: str, order_id: str, rng: random.Random) -> None:
        self.rover_id = rover_id
        self.order_id = order_id
        self._rng = rng

    def execute(self, context: GameContext) -> CommandResult:
        rover = context.rovers.get(self.rover_id)
        order = context.orders.get(self.order_id)

        if rover is None:
            raise RoverUnavailableError(f"Ровер {self.rover_id} не найден.")
        if not rover.is_available():
            raise RoverUnavailableError(
                f"Ровер {rover.name} сейчас недоступен (статус: {rover.status.value})."
            )
        if order is None or not order.is_actionable():
            raise OrderUnavailableError(f"Заказ {self.order_id} недоступен.")

        # Тяжёлый груз в принципе не даём поднять — влияние веса на доставку.
        if order.weight_kg > rover.capacity_kg:
            raise OverCapacityError(rover.rover_id, rover.capacity_kg, order.weight_kg)

        zone = zone_at(order.coord)
        profile = ZONE_PROFILES[zone]
        distance = tile_distance(map_data.BASE_COORD, order.coord)
        required_pct = _round_trip_battery_cost(distance, profile)

        if rover.battery_pct < required_pct:
            raise InsufficientBatteryError(rover.rover_id, rover.battery_pct, required_pct)

        rover.battery_pct = round(rover.battery_pct - required_pct, 1)
        rover.status = RoverStatus.EN_ROUTE

        # Риск зоны: один бросок за каждую клетку пути туда.
        incident = any(self._rng.random() < profile.risk_per_tile for _ in range(distance))

        delivery_id = str(uuid.uuid4())[:8]
        if incident:
            return self._resolve_failure(context, rover, order, required_pct, profile, delivery_id)
        return self._resolve_success(context, rover, order, required_pct, delivery_id)

    @staticmethod
    def _resolve_success(
        context: GameContext,
        rover: Rover,
        order: Order,
        required_pct: float,
        delivery_id: str,
    ) -> CommandResult:
        payout = order.reward
        context.state.money += payout
        order.status = OrderStatus.DELIVERED
        rover.status = RoverStatus.IDLE

        note = (
            f"Ровер {rover.name} доставил заказ {order.order_id} "
            f"({order.weight_kg:.1f} кг) и заработал {payout} кредитов."
        )
        record = DeliveryRecord(
            delivery_id,
            order.order_id,
            rover.rover_id,
            context.state.day,
            True,
            payout,
            required_pct,
            note,
        )
        context.deliveries.append(record)
        event = GameEvent(EventKind.DELIVERY_SUCCESS, context.state.day, note)
        return CommandResult(note, event)

    @staticmethod
    def _resolve_failure(
        context: GameContext,
        rover: Rover,
        order: Order,
        required_pct: float,
        profile: ZoneProfile,
        delivery_id: str,
    ) -> CommandResult:
        order.status = OrderStatus.FAILED
        rover.status = RoverStatus.BROKEN
        context.state.base_rating = max(0, context.state.base_rating - 5)

        note = (
            f"Инцидент в зоне «{profile.label}»: ровер {rover.name} повреждён, "
            f"груз заказа {order.order_id} потерян."
        )
        record = DeliveryRecord(
            delivery_id,
            order.order_id,
            rover.rover_id,
            context.state.day,
            False,
            0,
            required_pct,
            note,
        )
        context.deliveries.append(record)
        event = GameEvent(EventKind.DELIVERY_FAILURE, context.state.day, note)
        return CommandResult(note, event)


class RechargeCommand(Command):
    """Зарядить (и, если нужно, отремонтировать) ровер на базе."""

    def __init__(self, rover_id: str, amount_pct: float = 40.0) -> None:
        self.rover_id = rover_id
        self.amount_pct = amount_pct

    def execute(self, context: GameContext) -> CommandResult:
        rover = context.rovers.get(self.rover_id)
        if rover is None:
            raise RoverUnavailableError(f"Ровер {self.rover_id} не найден.")
        if rover.status == RoverStatus.EN_ROUTE:
            raise RoverUnavailableError(f"Ровер {rover.name} сейчас в пути.")

        if rover.status == RoverStatus.BROKEN:
            rover.status = RoverStatus.IDLE  # ремонт совмещён с зарядкой на базе

        rover.battery_pct = min(rover.max_battery_pct, rover.battery_pct + self.amount_pct)
        note = f"Ровер {rover.name} заряжен до {rover.battery_pct:.0f}%."
        event = GameEvent(EventKind.RECHARGE, context.state.day, note)
        return CommandResult(note, event)


class AdvanceDayCommand(Command):
    """Завершить текущий день: просрочить старые заказы, подзарядить парк."""

    def execute(self, context: GameContext) -> CommandResult:
        expired_ids: list[str] = []
        for order in context.orders.values():
            if order.status != OrderStatus.PENDING:
                continue
            order.urgency_days -= 1
            if order.urgency_days <= 0:
                order.status = OrderStatus.EXPIRED
                context.state.base_rating = max(0, context.state.base_rating - 3)
                expired_ids.append(order.order_id)

        for rover in context.rovers.values():
            if rover.status == RoverStatus.IDLE:
                rover.battery_pct = min(rover.max_battery_pct, rover.battery_pct + 15.0)

        context.state.day += 1
        note = f"Наступил день {context.state.day}."
        if expired_ids:
            note += f" Просрочены заказы: {', '.join(expired_ids)}."
        event = GameEvent(EventKind.DAY_ADVANCED, context.state.day, note)
        return CommandResult(note, event)
