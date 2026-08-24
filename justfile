set shell := ["bash", "-cu"]

# Показать список доступных команд
default:
    @just --list

# Установить зависимости через uv
init:
    uv sync

# Запустить игру (текстовый интерфейс)
run:
    uv run python -m moon_delivery

# Запустить игру с графическим интерфейсом (pygame)
run-gui:
    uv run --extra gui python -m moon_delivery --gui

# Проверить код линтером ruff
lint:
    uv run ruff check .

# Отформатировать код форматтером ruff
format:
    uv run ruff format .

# Проверка форматирования и линтинга без изменения файлов (для CI)
check:
    uv run ruff check .
    uv run ruff format --check .

# Удалить локальную базу данных партии
clean:
    rm -f moon_delivery.db
