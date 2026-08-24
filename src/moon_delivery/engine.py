"""Игровой движок: связывает команды, состояние и хранилище."""

from __future__ import annotations

import random
import uuid

from .commands import (
    AdvanceDayCommand,
    Command,
    CommandResult,
    DispatchCommand,
    GameContext,
    RechargeCommand,
)
from .enums import OrderStatus
from .map_data import BASE_COORD, GRID_SIZE, ZONE_PROFILES, tile_distance, zone_at
from .models import GameState, Order, Rover
from .storage import GameStorage

# (id, имя, грузоподъёмность в кг)
STARTING_ROVERS: list[tuple[str, str, float]] = [
    ("R1", "Улитка", 40.0),
    ("R2", "Пионер", 25.0),
    ("R3", "Тяжеловоз", 70.0),
]

MAX_ROVER_CAPACITY = max(cap for _, _, cap in STARTING_ROVERS)


class GameEngine:
    """Хранит состояние партии и прогоняет команды через хранилище."""

    def __init__(self, storage: GameStorage, seed: int | None = None) -> None:
        self._storage = storage
        self._rng = random.Random(seed)

        self.state: GameState = storage.load_state() or GameState()
        rovers = storage.load_rovers()
        orders = storage.load_orders()

        if not rovers:
            rovers = [
                Rover(rover_id=rid, name=name, capacity_kg=cap)
                for rid, name, cap in STARTING_ROVERS
            ]

        self.context = GameContext(self.state, rovers, orders)

        if not orders:
            for _ in range(3):
                self._spawn_order()

        self._persist_all()

    # -- генерация заказов --------------------------------------------------
    def _spawn_order(self) -> Order:
        while True:
            coord = (self._rng.randrange(GRID_SIZE), self._rng.randrange(GRID_SIZE))
            if coord != BASE_COORD:
                break

        zone = zone_at(coord)
        profile = ZONE_PROFILES[zone]
        distance = tile_distance(BASE_COORD, coord)

        # ~15% заказов — «тяжёлый конвой», который не поднимет ни один ровер.
        # Это гарантирует сценарий заведомо невозможной доставки.
        if self._rng.random() < 0.15:
            weight = round(self._rng.uniform(MAX_ROVER_CAPACITY + 5, MAX_ROVER_CAPACITY + 25), 1)
        else:
            weight = round(self._rng.uniform(5, 55), 1)

        urgency = self._rng.randint(2, 5)
        base_reward = int(weight * 4 + distance * 15)
        risk_bonus = int(base_reward * profile.risk_per_tile * distance)
        reward = base_reward + risk_bonus

        order = Order(
            order_id=f"O{str(uuid.uuid4())[:4].upper()}",
            coord=coord,
            weight_kg=weight,
            reward=reward,
            urgency_days=urgency,
        )
        self.context.orders[order.order_id] = order
        return order

    def maybe_spawn_orders(self) -> list[Order]:
        spawned: list[Order] = []
        if self._rng.random() < 0.6:
            spawned.append(self._spawn_order())
        return spawned

    # -- геттеры для интерфейса ----------------------------------------------
    def pending_orders(self) -> list[Order]:
        return [o for o in self.context.orders.values() if o.status == OrderStatus.PENDING]

    def rovers(self) -> list[Rover]:
        return list(self.context.rovers.values())

    def is_game_over(self) -> bool:
        return self.state.base_rating <= 0 or self.state.day > self.state.max_days

    # -- действия игрока -------------------------------------------------------
    def dispatch(self, rover_id: str, order_id: str) -> CommandResult:
        return self._run(DispatchCommand(rover_id, order_id, self._rng))

    def recharge(self, rover_id: str) -> CommandResult:
        return self._run(RechargeCommand(rover_id))

    def advance_day(self) -> CommandResult:
        result = self._run(AdvanceDayCommand())
        self.maybe_spawn_orders()
        self._persist_all()
        return result

    def _run(self, command: Command) -> CommandResult:
        deliveries_before = len(self.context.deliveries)
        result = command.execute(self.context)
        self._storage.save_event(result.event)
        if len(self.context.deliveries) > deliveries_before:
            self._storage.save_delivery(self.context.deliveries[-1])
        self._persist_all()
        return result

    # -- сохранение всего состояния --------------------------------------------
    def _persist_all(self) -> None:
        for rover in self.context.rovers.values():
            self._storage.save_rover(rover)
        for order in self.context.orders.values():
            self._storage.save_order(order)
        self._storage.save_state(self.state)
