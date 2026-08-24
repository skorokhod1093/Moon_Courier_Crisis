"""Собственные исключения симулятора лунной доставки."""

from __future__ import annotations


class MoonDeliveryError(Exception):
    """Базовое исключение для всех игровых ошибок."""


class RoverUnavailableError(MoonDeliveryError):
    """Ровер нельзя использовать: не найден, занят, сломан."""


class OrderUnavailableError(MoonDeliveryError):
    """Заказ нельзя выбрать: не найден, уже доставлен/просрочен/провален."""


class OverCapacityError(MoonDeliveryError):
    """Вес груза превышает грузоподъёмность ровера."""

    def __init__(self, rover_id: str, capacity_kg: float, weight_kg: float) -> None:
        self.rover_id = rover_id
        self.capacity_kg = capacity_kg
        self.weight_kg = weight_kg
        super().__init__(
            f"Ровер {rover_id} не может везти {weight_kg:.1f} кг "
            f"(грузоподъёмность {capacity_kg:.1f} кг)"
        )


class InsufficientBatteryError(MoonDeliveryError):
    """Заряда батареи не хватает на путешествие туда и обратно."""

    def __init__(self, rover_id: str, battery_pct: float, required_pct: float) -> None:
        self.rover_id = rover_id
        self.battery_pct = battery_pct
        self.required_pct = required_pct
        super().__init__(
            f"Ровер {rover_id}: батарея {battery_pct:.0f}% недостаточна, "
            f"требуется {required_pct:.0f}%"
        )


class StorageError(MoonDeliveryError):
    """Ошибка слоя хранения данных."""
