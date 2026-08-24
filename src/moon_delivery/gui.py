"""Графический интерфейс на pygame поверх игрового движка.

Движок, команды и хранилище переиспользуются без изменений — GUI лишь
рисует карту/панели и превращает клики мыши в вызовы GameEngine.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

import pygame

from .engine import GameEngine
from .enums import RoverStatus, ZoneType
from .exceptions import MoonDeliveryError
from .map_data import GRID_SIZE, ZONE_GRID
from .models import Order
from .storage import GameStorage

DB_PATH = "moon_delivery.db"

CELL = 84
MAP_SIZE = CELL * GRID_SIZE
PANEL_W = 380
WIDTH = MAP_SIZE + PANEL_W
HEIGHT = 660
FPS = 30

ZONE_COLORS: dict[ZoneType, tuple[int, int, int]] = {
    ZoneType.BASE: (70, 130, 190),
    ZoneType.PLAIN: (158, 158, 158),
    ZoneType.HIGHLAND: (128, 106, 92),
    ZoneType.CRATER: (96, 62, 62),
}
CRATER_SHADE = (0, 0, 0, 60)
GRID_LINE = (40, 40, 46)
BG = (8, 8, 16)
PANEL_BG = (22, 22, 32)
ROW_BG = (32, 32, 44)
ROW_SELECTED = (58, 58, 90)
TEXT = (232, 232, 238)
MUTED = (150, 150, 162)
ACCENT = (250, 200, 60)
GOOD = (110, 205, 130)
BAD = (225, 95, 95)
WARN = (235, 165, 70)

ROVER_STATUS_COLOR = {
    RoverStatus.IDLE: GOOD,
    RoverStatus.EN_ROUTE: WARN,
    RoverStatus.BROKEN: BAD,
}


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: str


@dataclass
class ClickRow:
    rect: pygame.Rect
    entity_id: str


def _crater_layout(coord: tuple[int, int]) -> list[tuple[int, int, int]]:
    """Детерминированный набор кратеров для клетки (по её координате)."""
    rng = random.Random(hash(coord) & 0xFFFFFFFF)
    count = rng.randint(1, 3)
    craters = []
    for _ in range(count):
        cx = rng.randint(14, CELL - 14)
        cy = rng.randint(14, CELL - 14)
        radius = rng.randint(6, 16)
        craters.append((cx, cy, radius))
    return craters


class MoonDeliveryGUI:
    """Оконное приложение: отрисовка + обработка ввода."""

    def __init__(self, engine: GameEngine) -> None:
        self.engine = engine
        pygame.init()
        pygame.display.set_caption("Лунная доставка")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 20)
        self.font_small = pygame.font.Font(None, 16)
        self.font_big = pygame.font.Font(None, 30)

        self.selected_rover: str | None = None
        self.selected_order: str | None = None
        self.log: list[tuple[str, tuple[int, int, int]]] = []
        self.rover_rows: list[ClickRow] = []
        self.order_rows: list[ClickRow] = []
        self.buttons: list[Button] = []
        self.running = True

    # -- вспомогательное -----------------------------------------------------
    def _push_log(self, message: str, color: tuple[int, int, int] = TEXT) -> None:
        self.log.append((message, color))
        self.log = self.log[-6:]

    def _cell_rect(self, row: int, col: int) -> pygame.Rect:
        return pygame.Rect(col * CELL, row * CELL, CELL, CELL)

    # -- отрисовка карты ----------------------------------------------------
    def _draw_map(self) -> None:
        pending_by_coord: dict[tuple[int, int], Order] = {
            o.coord: o for o in self.engine.pending_orders()
        }
        for row in range(GRID_SIZE):
            for col in range(GRID_SIZE):
                coord = (row, col)
                zone = ZONE_GRID[row][col]
                rect = self._cell_rect(row, col)
                pygame.draw.rect(self.screen, ZONE_COLORS[zone], rect)
                for cx, cy, radius in _crater_layout(coord):
                    shade_surf = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
                    pygame.draw.circle(shade_surf, CRATER_SHADE, (cx, cy), radius)
                    self.screen.blit(shade_surf, rect.topleft)
                pygame.draw.rect(self.screen, GRID_LINE, rect, width=1)

                if zone == ZoneType.BASE:
                    label = self.font_small.render("БАЗА", True, (255, 255, 255))
                    self.screen.blit(label, label.get_rect(center=rect.center))

                order = pending_by_coord.get(coord)
                if order is not None:
                    self._draw_order_marker(rect, order)

    def _draw_order_marker(self, rect: pygame.Rect, order: Order) -> None:
        selected = order.order_id == self.selected_order
        color = ACCENT if selected else (255, 235, 150)
        cx, cy = rect.center
        size = 16 if selected else 12
        points = [(cx, cy - size), (cx + size, cy), (cx, cy + size), (cx - size, cy)]
        pygame.draw.polygon(self.screen, color, points)
        pygame.draw.polygon(self.screen, (60, 45, 0), points, width=2)
        weight_label = self.font_small.render(f"{order.weight_kg:.0f}кг", True, (30, 20, 0))
        self.screen.blit(weight_label, weight_label.get_rect(center=(cx, cy + size + 10)))
        if order.urgency_days <= 1:
            warn = self.font_small.render("!", True, BAD)
            self.screen.blit(warn, (rect.left + 4, rect.top + 2))

    # -- отрисовка боковой панели ----------------------------------------------
    def _draw_panel(self) -> None:
        panel_rect = pygame.Rect(MAP_SIZE, 0, PANEL_W, HEIGHT)
        pygame.draw.rect(self.screen, PANEL_BG, panel_rect)

        y = 14
        state = self.engine.state
        title = self.font_big.render("ЛУННАЯ ДОСТАВКА", True, ACCENT)
        self.screen.blit(title, (MAP_SIZE + 16, y))
        y += 36

        status_lines = [
            f"День {state.day}/{state.max_days}",
            f"Деньги: {state.money} кредитов",
            f"Рейтинг базы: {state.base_rating}",
        ]
        for line in status_lines:
            self.screen.blit(self.font.render(line, True, TEXT), (MAP_SIZE + 16, y))
            y += 22
        y += 8

        y = self._draw_rover_list(y)
        y += 10
        y = self._draw_order_list(y)
        y += 10
        y = self._draw_buttons(y)
        y += 6
        self._draw_log(y)

    def _draw_rover_list(self, y: int) -> int:
        header = self.font.render("Роверы (клик — выбрать):", True, MUTED)
        self.screen.blit(header, (MAP_SIZE + 16, y))
        y += 20
        self.rover_rows = []
        for rover in self.engine.rovers():
            rect = pygame.Rect(MAP_SIZE + 12, y, PANEL_W - 24, 26)
            selected = rover.rover_id == self.selected_rover
            row_color = ROW_SELECTED if selected else ROW_BG
            pygame.draw.rect(self.screen, row_color, rect, border_radius=4)

            dot_color = ROVER_STATUS_COLOR[rover.status]
            pygame.draw.circle(self.screen, dot_color, (rect.left + 12, rect.centery), 5)

            label = (
                f"{rover.rover_id} {rover.name[:9]:<9} "
                f"{rover.capacity_kg:>4.0f}кг  {rover.battery_pct:>3.0f}%"
            )
            text = self.font_small.render(label, True, TEXT)
            self.screen.blit(text, (rect.left + 24, rect.centery - 7))

            self.rover_rows.append(ClickRow(rect, rover.rover_id))
            y += 28
        return y

    def _draw_order_list(self, y: int) -> int:
        header = self.font.render("Заказы (клик — выбрать):", True, MUTED)
        self.screen.blit(header, (MAP_SIZE + 16, y))
        y += 20
        self.order_rows = []
        pending = self.engine.pending_orders()
        if not pending:
            empty = self.font_small.render("нет активных заказов", True, MUTED)
            self.screen.blit(empty, (MAP_SIZE + 20, y))
            return y + 24

        for order in pending:
            rect = pygame.Rect(MAP_SIZE + 12, y, PANEL_W - 24, 26)
            selected = order.order_id == self.selected_order
            row_color = ROW_SELECTED if selected else ROW_BG
            pygame.draw.rect(self.screen, row_color, rect, border_radius=4)

            urgency_color = BAD if order.urgency_days <= 1 else TEXT
            label = (
                f"{order.order_id} {str(order.coord):<7} {order.weight_kg:>5.1f}кг  +{order.reward}"
            )
            text = self.font_small.render(label, True, urgency_color)
            self.screen.blit(text, (rect.left + 8, rect.centery - 7))

            self.order_rows.append(ClickRow(rect, order.order_id))
            y += 28
        return y

    def _draw_buttons(self, y: int) -> int:
        self.buttons = []
        button_defs = [
            ("Отправить ровер", "dispatch"),
            ("Зарядить ровер", "recharge"),
            ("Следующий день", "next_day"),
        ]
        for label, action in button_defs:
            rect = pygame.Rect(MAP_SIZE + 16, y, PANEL_W - 32, 32)
            self.buttons.append(Button(rect, label, action))
            enabled = self._is_action_enabled(action)
            color = ACCENT if enabled else (66, 66, 76)
            pygame.draw.rect(self.screen, color, rect, border_radius=6)
            text_color = (25, 20, 0) if enabled else MUTED
            text = self.font.render(label, True, text_color)
            self.screen.blit(text, text.get_rect(center=rect.center))
            y += 38
        return y

    def _is_action_enabled(self, action: str) -> bool:
        if action == "dispatch":
            return self.selected_rover is not None and self.selected_order is not None
        if action == "recharge":
            return self.selected_rover is not None
        return True

    def _draw_log(self, y: int) -> None:
        self.screen.blit(self.font.render("Журнал:", True, MUTED), (MAP_SIZE + 16, y))
        y += 20
        for message, color in self.log:
            wrapped = self._wrap_text(message, PANEL_W - 32)
            for line in wrapped:
                text = self.font_small.render(line, True, color)
                self.screen.blit(text, (MAP_SIZE + 16, y))
                y += 16

    def _wrap_text(self, text: str, max_width: int) -> list[str]:
        words = text.split(" ")
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if self.font_small.size(candidate)[0] > max_width and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        return lines

    def _draw_game_over(self) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        self.screen.blit(overlay, (0, 0))

        state = self.engine.state
        failed = state.base_rating <= 0
        title = "МИССИЯ ПРОВАЛЕНА" if failed else "МИССИЯ ЗАВЕРШЕНА"
        title_color = BAD if failed else GOOD
        title_surf = self.font_big.render(title, True, title_color)
        self.screen.blit(title_surf, title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))

        score_text = f"Итог: {state.money} кредитов, рейтинг {state.base_rating}"
        score_surf = self.font.render(score_text, True, TEXT)
        self.screen.blit(score_surf, score_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        hint_surf = self.font_small.render("Закройте окно, чтобы выйти", True, MUTED)
        self.screen.blit(hint_surf, hint_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

    # -- обработка ввода --------------------------------------------------------
    def _handle_click(self, pos: tuple[int, int]) -> None:
        for row in self.rover_rows:
            if row.rect.collidepoint(pos):
                self.selected_rover = row.entity_id
                return
        for row in self.order_rows:
            if row.rect.collidepoint(pos):
                self.selected_order = row.entity_id
                return
        for button in self.buttons:
            if button.rect.collidepoint(pos):
                self._run_action(button.action)
                return

    def _run_action(self, action: str) -> None:
        try:
            if action == "dispatch" and self.selected_rover and self.selected_order:
                result = self.engine.dispatch(self.selected_rover, self.selected_order)
                self._push_log(result.message, GOOD if "доставил" in result.message else BAD)
                self.selected_order = None
            elif action == "recharge" and self.selected_rover:
                result = self.engine.recharge(self.selected_rover)
                self._push_log(result.message, GOOD)
            elif action == "next_day":
                result = self.engine.advance_day()
                self._push_log(result.message, WARN)
                self.selected_rover = None
                self.selected_order = None
        except MoonDeliveryError as exc:
            self._push_log(f"Ошибка: {exc}", BAD)

    # -- основной цикл ------------------------------------------------------------
    def run(self, max_frames: int | None = None) -> None:
        frame = 0
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                    and not self.engine.is_game_over()
                ):
                    self._handle_click(event.pos)

            self.screen.fill(BG)
            self._draw_map()
            self._draw_panel()
            if self.engine.is_game_over():
                self._draw_game_over()

            pygame.display.flip()
            self.clock.tick(FPS)

            frame += 1
            if max_frames is not None and frame >= max_frames:
                self.running = False

        pygame.quit()


def run() -> None:
    with GameStorage(DB_PATH) as storage:
        engine = GameEngine(storage)
        gui = MoonDeliveryGUI(engine)
        try:
            gui.run()
        finally:
            if pygame.get_init():
                pygame.quit()


if __name__ == "__main__":
    run()
