import random
import time
from collections import deque
from typing import Dict, Tuple

class Cell:
    """Одна клетка игрового поля"""
    def __init__(self, is_wall: bool, is_mine: bool = False):
        self.is_wall = is_wall # является ли клетка стеной
        self.is_mine = is_mine # является ли клетка миной
        self.is_opened = False # открыта ли клетка
        self.is_flagged = False # помечена ли клетка флажком
        self.adjacent_mines = 0 # количество мин в соседних 8 клетках

    def __repr__(self):
        if self.is_wall:
            return "W"
        if self.is_mine:
            return "M"
        return "."


class GameModel:
    """Модель, хранящая все поле игры и исполняющая всю логику игры"""
    def __init__(self, initial_width=10, initial_height=10, # размеры начальной прямоугольной области
                 mine_prob=0.1, # вероятность появления мины в клетке, не являющейся стеной;
                 wall_prob=0.02, # вероятность появления стены
                 wall_cluster_factor=0.3): # коэффициент увеличения вероятности стены
        self.grid: Dict[Tuple[int, int], Cell] = {} # словарь, хранящий все поле
        self.cells_opened = 0 # счетчик открытых клеток
        self.flags_placed = 0 # счетчик поставленных флажков
        self.start_time = time.time()
        self.final_time = 0.0
        self.game_over = False # флаг, закончена ли игра
        self.mine_prob = mine_prob
        self.wall_prob = wall_prob
        self.wall_cluster_factor = wall_cluster_factor
        self._generate_rectangle(0, 0, initial_width, initial_height)

        # Переменные, необходимые для остановки времени во время паузы
        self.paused = False
        self.pause_start = 0.0
        self.saved_elapsed = 0.0

    """
    Функции pause, resume, get_elapsed_seconds используются,
    чтобы остановить время в паузе
    """
    def pause(self):
        if not self.paused and not self.game_over:
            self.paused = True
            self.saved_elapsed = time.time() - self.start_time

    def resume(self):
        if self.paused:
            self.paused = False
            self.start_time = time.time() - self.saved_elapsed

    def get_elapsed_seconds(self):
        if self.game_over:
            return self.final_time
        if self.paused:
            return self.saved_elapsed
        return time.time() - self.start_time

    def _generate_rectangle(self, start_x, start_y, width, height):
        """Генерация начального поля"""
        for y in range(start_y, start_y + height):
            for x in range(start_x, start_x + width):
                if (x, y) not in self.grid:
                    # Генерация одной клетки
                    is_wall = random.random() < self._wall_prob_at(x, y)
                    is_mine = (not is_wall) and (random.random() < self.mine_prob)
                    self.grid[(x, y)] = Cell(is_wall, is_mine)

    def _get_neighbors(self, x, y):
        """Возвращает список координат 8 соседей"""
        return [(x + dx, y + dy)
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
                if not (dx == 0 and dy == 0)]

    def _get_orthogonal_neighbors(self, x, y):
        """Возвращает только 4 соседей: по вертикали и по горизонтали"""
        return [(x + dx, y + dy)
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))]

    def _wall_prob_at(self, x, y):
        """Возвращает вероятность стать стеной для клетки (x,y) с учётом соседей"""
        wall_neighbors = 0
        for nx, ny in self._get_neighbors(x, y):
            cell = self.grid.get((nx, ny))
            if cell and cell.is_wall:
                wall_neighbors += 1

        # Вероятность клетки стать стеной
        prob = self.wall_prob + self.wall_cluster_factor * wall_neighbors
        return min(prob, 1.0)

    def _generate_around(self, x, y):
        """Создаёт отсутствующие клетки вокруг (x, y)"""
        for nx, ny in self._get_neighbors(x, y):
            if (nx, ny) not in self.grid:
                # Генерация одной клетки
                is_wall = random.random() < self._wall_prob_at(nx, ny) # Генерация стены
                is_mine = (not is_wall) and (random.random() < self.mine_prob) # Генерация стены
                self.grid[(nx, ny)] = Cell(is_wall, is_mine)

    def _count_adjacent_mines(self, x, y):
        """Считает мины среди существующих соседей"""
        count = 0
        for nx, ny in self._get_neighbors(x, y):
            cell = self.grid.get((nx, ny))
            if cell and cell.is_mine:
                count += 1
        return count

    def _open_single_cell(self, x, y):
        """
        Открывает одну клетку
        True - игра продолжается
        False - игра заканчивается
        """
        if self.game_over:
            return False

        cell = self.grid.get((x, y))
        if cell is None or cell.is_opened or cell.is_wall:
            return True

        self._generate_around(x, y) # Генерация новых клеток
        cell.is_opened = True # Открытие клетки

        if cell.is_mine:
            self.game_over = True
            self.final_time = time.time() - self.start_time
            return False
        else:
            cell.adjacent_mines = self._count_adjacent_mines(x, y)
            self.cells_opened += 1
            return True

    def _can_walk_diagonally(self, from_x, from_y, to_x, to_y):
        """Проверяет, не заблокирован ли диагональный переход между стенами"""
        dx = to_x - from_x
        dy = to_y - from_y

        cell1 = self.grid.get((from_x + dx, from_y))
        cell2 = self.grid.get((from_x, from_y + dy))

        if (cell1 and cell1.is_wall) and (cell2 and cell2.is_wall):
            return False
        return True

    def _flood_open(self, start_x, start_y):
        """Итеративное открытие пустой области (BFS)"""
        queue = deque()
        queue.append((start_x, start_y))

        while queue:
            cx, cy = queue.popleft()
            for nx, ny in self._get_neighbors(cx, cy):
                cell = self.grid.get((nx, ny))
                # Пропускаем клетку, если она является не закрытого типа
                if cell is None or cell.is_opened or cell.is_wall or cell.is_flagged:
                    continue

                # Проверяем диагональный переход
                if nx != cx and ny != cy:
                    if not self._can_walk_diagonally(cx, cy, nx, ny):
                        continue

                # Открытие клетки
                success = self._open_single_cell(nx, ny)
                if not success:
                    return

                # Проверка соседа на количество мин вокруг
                opened_cell = self.grid[(nx, ny)]
                if opened_cell.adjacent_mines == 0:
                    queue.append((nx, ny))

    def open_cell(self, x, y):
        """
        Основной метод для открытия клетки, вызываемый в main.py
        Возвращает True, если игра продолжается, False при проигрыше
        """
        if self.game_over:
            return False
        cell = self.grid.get((x, y))

        # Клетки не существует или стена, или открыта
        if cell is None or cell.is_wall or cell.is_opened:
            return True

        # Клетка помечена флажком
        if cell.is_flagged:
            return True

        # Открытие клетки
        success = self._open_single_cell(x, y)
        if not success:
            return False

        # Если вокруг клетки нет мин,
        # запуск множественного открытия безопасных полей
        if cell.adjacent_mines == 0:
            self._flood_open(x, y)
        return True

    def toggle_flag(self, x, y):
        """
        Переключает флаг,
        Возвращает 'set', 'removed' или None, если действие не выполнено
        """
        if self.game_over:
            return None
        cell = self.grid.get((x, y))
        if cell is None or cell.is_wall or cell.is_opened:
            return None
        if cell.is_flagged:
            cell.is_flagged = False
            self.flags_placed -= 1
            return 'removed'
        else:
            cell.is_flagged = True
            self.flags_placed += 1
            return 'set'
