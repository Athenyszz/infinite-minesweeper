import os
import pygame

# ---------- Константы ----------
CELL_SIZE = 40              # базовый размер клетки при zoom = 1.0
SPRITE_SIZE = 16            # размер спрайта в пикселях на листе
TILE_BASE_SIZE = 16         # для совместимости с масштабированием

# Цвета при отсутствии спрайтов
WALL_COLOR = (100, 100, 100)
CLOSED_COLOR = (50, 150, 50)
OPENED_COLOR = (200, 200, 200)
FLAG_COLOR = (200, 50, 50)
MINE_COLOR = (255, 0, 0)
NUMBER_COLORS = {
    1: (0, 0, 255), 2: (0, 128, 0), 3: (255, 0, 0),
    4: (0, 0, 128), 5: (128, 0, 0), 6: (0, 128, 128),
    7: (0, 0, 0), 8: (128, 128, 128),
}


# ---Загрузка спрайт-листа ---
_spritesheet = None

def _get_spritesheet():
    global _spritesheet
    if _spritesheet is not None:
        return _spritesheet
    try:
        path = 'assets/images/Minesweeper_Tiles.png'
        _spritesheet = pygame.image.load(path).convert_alpha()
    except Exception as e:
        _spritesheet = False
    return _spritesheet


# Индексы (col, row) для каждого типа
SPRITE_HIDDEN_VARIANTS = [(2, 0),
                          (3, 0),
                          (4, 0)]
SPRITE_EMPTY_VARIANTS = [
    (5, 0),
    (6, 0),
    (7, 0)
]
SPRITE_FLAG    = (1, 0)
SPRITE_MINE   = (0, 0)
SPRITE_WALL_VARIANTS = [
    (0, 2),
    (1, 2),
    (2, 2),
    (3, 2)
]

SPRITE_NUMBERS = {
    1: (0, 1),
    2: (1, 1),
    3: (2, 1),
    4: (3, 1),
    5: (4, 1),
    6: (5, 1),
    7: (6, 1),
    8: (7, 1),
}


# --- Вспомогательные функции ---
def get_sprite(col, row):
    sheet = _get_spritesheet()
    if not sheet:
        return None
    x = col * SPRITE_SIZE
    y = row * SPRITE_SIZE
    sprite = pygame.Surface((SPRITE_SIZE, SPRITE_SIZE), pygame.SRCALPHA)
    sprite.blit(sheet, (0, 0), (x, y, SPRITE_SIZE, SPRITE_SIZE))
    return sprite

def get_variant(x, y, variants):
    """
    Выбирает индекс варианта спрайта
    """
    if len(variants) <= 1:
        return 0

    h = (x * 17 + y * 31) % len(variants)
    return h

# Кеш для масштабированных спрайтов
sprite_cache = {}

def get_cell_sprite(cell, x, y, cell_size):
    """
    Возвращает Surface нужного размера для клетки с координатами (x, y)
    cell_size = CELL_SIZE * zoom.
    """
    # Определяем базовый ключ типа
    if cell.is_wall:
        key_type = 'wall'
        variants = SPRITE_WALL_VARIANTS
    elif cell.is_flagged:
        key_type = 'flag'
        variants = [SPRITE_FLAG]
    elif not cell.is_opened:
        key_type = 'hidden'
        variants = SPRITE_HIDDEN_VARIANTS
    elif cell.is_mine:
        key_type = 'mine'
        variants = [SPRITE_MINE]
    elif cell.adjacent_mines == 0:
        key_type = 'empty'
        variants = SPRITE_EMPTY_VARIANTS
    else:
        if cell.adjacent_mines not in SPRITE_NUMBERS:
            return None
        # Получаем вариант фона (пустая открытая клетка)
        var_empty = get_variant(x, y, SPRITE_EMPTY_VARIANTS)
        cache_key = (f'num_{cell.adjacent_mines}_{var_empty}', int(cell_size))
        if cache_key in sprite_cache:
            return sprite_cache[cache_key]

        # Загружаем фоновый спрайт
        col_empty, row_empty = SPRITE_EMPTY_VARIANTS[var_empty]
        base_empty = get_sprite(col_empty, row_empty)
        if base_empty is None:
            return None

        # Загружаем спрайт цифры
        col_num, row_num = SPRITE_NUMBERS[cell.adjacent_mines]
        base_num = get_sprite(col_num, row_num)
        if base_num is None:
            return None

        # Создаём композитную поверхность
        size = int(cell_size)
        composed = pygame.Surface((size, size), pygame.SRCALPHA)

        # Масштабируем
        scaled_empty = pygame.transform.smoothscale(base_empty, (size, size))
        scaled_num = pygame.transform.smoothscale(base_num, (size, size))

        # Рисуем фон, затем цифру
        composed.blit(scaled_empty, (0, 0))
        composed.blit(scaled_num, (0, 0))

        sprite_cache[cache_key] = composed
        return composed

    # Для остальных типов (стена, флаг, скрытая, мина, пустая)
    var_index = get_variant(x, y, variants)
    cache_key = (key_type, var_index, int(cell_size))

    if cache_key in sprite_cache:
        return sprite_cache[cache_key]

    col, row = variants[var_index]
    base = get_sprite(col, row)
    if base is None:
        sprite_cache[cache_key] = None
        return None

    size = int(cell_size)
    if size != SPRITE_SIZE:
        scaled = pygame.transform.smoothscale(base, (size, size))
    else:
        scaled = base

    sprite_cache[cache_key] = scaled
    return scaled

# --- Отрисовка поля ---
def draw_grid(screen, grid, camera_offset_x, camera_offset_y, zoom, game_over=False):
    screen_width, screen_height = screen.get_size()
    cell_size = CELL_SIZE * zoom
    if cell_size < 1:
        return

    inv_cell_size = 1.0 / cell_size
    world_min_x = int((0 - camera_offset_x) * inv_cell_size) - 1
    world_max_x = int((screen_width - camera_offset_x) * inv_cell_size) + 1
    world_min_y = int((0 - camera_offset_y) * inv_cell_size) - 1
    world_max_y = int((screen_height - camera_offset_y) * inv_cell_size) + 1

    # Шрифт для чисел (если нет спрайта)
    font = pygame.font.SysFont(None, int(cell_size * 0.8))

    for x in range(world_min_x, world_max_x + 1):
        for y in range(world_min_y, world_max_y + 1):
            cell = grid.get((x, y))
            if cell is None:
                continue

            screen_x = x * cell_size + camera_offset_x
            screen_y = y * cell_size + camera_offset_y

            if (screen_x + cell_size < 0 or screen_x > screen_width or
                screen_y + cell_size < 0 or screen_y > screen_height):
                continue

            # Получаем спрайт (с учётом координат для вариаций)
            sprite = get_cell_sprite(cell, x, y, cell_size)

            rect = pygame.Rect(screen_x, screen_y, cell_size, cell_size)
            if sprite is not None:
                screen.blit(sprite, (screen_x, screen_y))
                # Рамка
                if cell_size > 10:
                    pygame.draw.rect(screen, (0, 0, 0), rect, 1)
            else:
                # Запасная отрисовка цветом (если спрайт не загрузился)
                if cell.is_wall:
                    color = WALL_COLOR
                elif cell.is_flagged:
                    color = FLAG_COLOR
                elif not cell.is_opened:
                    color = CLOSED_COLOR
                else:
                    color = OPENED_COLOR
                pygame.draw.rect(screen, color, rect)
                pygame.draw.rect(screen, (0, 0, 0), rect, 1)

                # Число для открытых клеток без спрайта
                if cell.is_opened and not cell.is_mine and cell.adjacent_mines > 0:
                    text = font.render(str(cell.adjacent_mines), True,
                                       NUMBER_COLORS.get(cell.adjacent_mines, (0, 0, 0)))
                    text_rect = text.get_rect(center=(screen_x + cell_size // 2,
                                                      screen_y + cell_size // 2))
                    screen.blit(text, text_rect)

