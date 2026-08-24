"""Интерактивный текстовый интерфейс игры."""

from __future__ import annotations

from .engine import GameEngine
from .exceptions import MoonDeliveryError
from .rendering import render_map, render_orders, render_rovers, render_status
from .storage import GameStorage

DB_PATH = "moon_delivery.db"

MENU = """
Действия:
  d  - отправить ровер на заказ (dispatch)
  r  - зарядить ровер на базе (recharge)
  n  - завершить день (next day)
  q  - выйти из игры
"""


def _prompt(text: str) -> str:
    return input(text).strip()


def run() -> None:
    print("=== ЛУННАЯ ДОСТАВКА ===")
    print(
        "Цель: продержаться все дни миссии, заработать как можно больше "
        "кредитов и не уронить рейтинг базы до нуля.\n"
    )

    with GameStorage(DB_PATH) as storage:
        engine = GameEngine(storage)

        while not engine.is_game_over():
            print("\n" + render_status(engine.state))
            print("\nКарта:")
            print(render_map(engine.pending_orders()))
            print("\nЗаказы:")
            print(render_orders(engine.pending_orders()))
            print("\nРоверы:")
            print(render_rovers(engine.rovers()))
            print(MENU)

            choice = _prompt("> ").lower()
            try:
                if choice == "d":
                    rover_id = _prompt("ID ровера: ").upper()
                    order_id = _prompt("ID заказа: ").upper()
                    result = engine.dispatch(rover_id, order_id)
                    print(result.message)
                elif choice == "r":
                    rover_id = _prompt("ID ровера: ").upper()
                    result = engine.recharge(rover_id)
                    print(result.message)
                elif choice == "n":
                    result = engine.advance_day()
                    print(result.message)
                elif choice == "q":
                    print("Игра остановлена игроком.")
                    return
                else:
                    print("Неизвестная команда.")
            except MoonDeliveryError as exc:
                print(f"Ошибка: {exc}")

        _print_summary(engine)


def _print_summary(engine: GameEngine) -> None:
    print("\n=== ИГРА ОКОНЧЕНА ===")
    print(render_status(engine.state))
    if engine.state.base_rating <= 0:
        print("Рейтинг базы упал до нуля — миссия провалена.")
    else:
        print(
            f"Пройдено {engine.state.max_days} дней. Итоговый счёт: {engine.state.money} кредитов."
        )
