"""Перечисления, описывающие состояния сущностей игры."""

from __future__ import annotations

from enum import Enum


class ZoneType(str, Enum):
    BASE = "base"
    PLAIN = "plain"
    HIGHLAND = "highland"
    CRATER = "crater"


class RoverStatus(str, Enum):
    IDLE = "idle"
    EN_ROUTE = "en_route"
    BROKEN = "broken"


class OrderStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    EXPIRED = "expired"


class EventKind(str, Enum):
    DISPATCH = "dispatch"
    DELIVERY_SUCCESS = "delivery_success"
    DELIVERY_FAILURE = "delivery_failure"
    ORDER_EXPIRED = "order_expired"
    RECHARGE = "recharge"
    DAY_ADVANCED = "day_advanced"
    GAME_OVER = "game_over"
