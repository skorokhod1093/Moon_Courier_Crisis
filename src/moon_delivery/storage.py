"""Слой хранения: SQLite за контекстным менеджером.

Использование::

    with GameStorage("moon.db") as storage:
        storage.save_rover(rover)
"""

from __future__ import annotations

import json
import sqlite3
from types import TracebackType

from .enums import OrderStatus, RoverStatus
from .exceptions import StorageError
from .models import DeliveryRecord, GameEvent, GameState, Order, Rover

_SCHEMA = """
CREATE TABLE IF NOT EXISTS rovers (
    rover_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    capacity_kg REAL NOT NULL,
    battery_pct REAL NOT NULL,
    max_battery_pct REAL NOT NULL,
    status TEXT NOT NULL,
    position TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    coord TEXT NOT NULL,
    weight_kg REAL NOT NULL,
    reward INTEGER NOT NULL,
    urgency_days INTEGER NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS deliveries (
    delivery_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    rover_id TEXT NOT NULL,
    day INTEGER NOT NULL,
    success INTEGER NOT NULL,
    payout INTEGER NOT NULL,
    battery_spent REAL NOT NULL,
    note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    day INTEGER NOT NULL,
    message TEXT NOT NULL,
    timestamp TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS game_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    day INTEGER NOT NULL,
    money INTEGER NOT NULL,
    base_rating INTEGER NOT NULL,
    max_days INTEGER NOT NULL
);
"""


class GameStorage:
    """Контекстный менеджер, оборачивающий SQLite-соединение."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def __enter__(self) -> GameStorage:
        try:
            self._conn = sqlite3.connect(self._db_path)
            self._conn.row_factory = sqlite3.Row
            self._conn.executescript(_SCHEMA)
        except sqlite3.Error as exc:
            raise StorageError(f"Не удалось открыть базу {self._db_path}: {exc}") from exc
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        if self._conn is not None:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
            self._conn.close()
            self._conn = None
        return False  # исключения наружу не подавляем

    @property
    def connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise StorageError("Хранилище используется вне блока `with`.")
        return self._conn

    # -- роверы ---------------------------------------------------------
    def save_rover(self, rover: Rover) -> None:
        self.connection.execute(
            """
            INSERT INTO rovers (rover_id, name, capacity_kg, battery_pct,
                                 max_battery_pct, status, position)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rover_id) DO UPDATE SET
                name=excluded.name, capacity_kg=excluded.capacity_kg,
                battery_pct=excluded.battery_pct,
                max_battery_pct=excluded.max_battery_pct,
                status=excluded.status, position=excluded.position
            """,
            (
                rover.rover_id,
                rover.name,
                rover.capacity_kg,
                rover.battery_pct,
                rover.max_battery_pct,
                rover.status.value,
                json.dumps(rover.position),
            ),
        )

    def load_rovers(self) -> list[Rover]:
        rows = self.connection.execute("SELECT * FROM rovers").fetchall()
        return [
            Rover(
                rover_id=row["rover_id"],
                name=row["name"],
                capacity_kg=row["capacity_kg"],
                battery_pct=row["battery_pct"],
                max_battery_pct=row["max_battery_pct"],
                status=RoverStatus(row["status"]),
                position=tuple(json.loads(row["position"])),
            )
            for row in rows
        ]

    # -- заказы -----------------------------------------------------------
    def save_order(self, order: Order) -> None:
        self.connection.execute(
            """
            INSERT INTO orders (order_id, coord, weight_kg, reward, urgency_days, status)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                coord=excluded.coord, weight_kg=excluded.weight_kg,
                reward=excluded.reward, urgency_days=excluded.urgency_days,
                status=excluded.status
            """,
            (
                order.order_id,
                json.dumps(order.coord),
                order.weight_kg,
                order.reward,
                order.urgency_days,
                order.status.value,
            ),
        )

    def load_orders(self) -> list[Order]:
        rows = self.connection.execute("SELECT * FROM orders").fetchall()
        return [
            Order(
                order_id=row["order_id"],
                coord=tuple(json.loads(row["coord"])),
                weight_kg=row["weight_kg"],
                reward=row["reward"],
                urgency_days=row["urgency_days"],
                status=OrderStatus(row["status"]),
            )
            for row in rows
        ]

    # -- доставки и события ------------------------------------------------
    def save_delivery(self, record: DeliveryRecord) -> None:
        self.connection.execute(
            """
            INSERT INTO deliveries (delivery_id, order_id, rover_id, day,
                                     success, payout, battery_spent, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.delivery_id,
                record.order_id,
                record.rover_id,
                record.day,
                int(record.success),
                record.payout,
                record.battery_spent,
                record.note,
            ),
        )

    def save_event(self, event: GameEvent) -> None:
        self.connection.execute(
            "INSERT INTO events (kind, day, message, timestamp) VALUES (?, ?, ?, ?)",
            (event.kind.value, event.day, event.message, event.timestamp),
        )

    # -- состояние партии ----------------------------------------------------
    def save_state(self, state: GameState) -> None:
        self.connection.execute(
            """
            INSERT INTO game_state (id, day, money, base_rating, max_days)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                day=excluded.day, money=excluded.money,
                base_rating=excluded.base_rating, max_days=excluded.max_days
            """,
            (state.day, state.money, state.base_rating, state.max_days),
        )

    def load_state(self) -> GameState | None:
        row = self.connection.execute("SELECT * FROM game_state WHERE id = 1").fetchone()
        if row is None:
            return None
        return GameState(
            day=row["day"],
            money=row["money"],
            base_rating=row["base_rating"],
            max_days=row["max_days"],
        )
