import pygame
import sys
import psutil
import os
from model import GameModel
from view import draw_grid, CELL_SIZE
from highscore import HighScoreManager

pygame.init()

WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60

screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Бесконечный сапер")
clock = pygame.time.Clock()

# --- Настройки звука ---
volume = 0.3
all_sounds = []

# Загрузка звука
def load_sound(filename):
    try:
        path = 'assets/sounds'
        snd = pygame.mixer.Sound(os.path.join(path, filename))
        snd.set_volume(volume)
        all_sounds.append(snd)
        return snd
    except (pygame.error, FileNotFoundError) as e:
        print(f'Failed to load sound: {e}')

# Проигрывание звука
def safe_play(sound):
    if sound is not None:
        sound.play()

sound_open = load_sound('open.mp3')
sound_flag = load_sound('flag.mp3')
sound_unflag = load_sound('unflag.mp3')
sound_explode = load_sound('explode.mp3')

# Установка громкости
def set_global_volume(vol):
    global volume
    volume = vol
    for snd in all_sounds:
        if snd is not None:
            snd.set_volume(vol)

# --- Камера ---
zoom = 1.0
MIN_ZOOM = 0.5
MAX_ZOOM = 3.0
ZOOM_STEP = 0.1
camera_offset_x = WINDOW_WIDTH // 2 - 5 * CELL_SIZE
camera_offset_y = WINDOW_HEIGHT // 2 - 5 * CELL_SIZE

# --- Модель игры и рекорды ---
game = None
highscores_easy = HighScoreManager("highscores_easy.json")
highscores_medium = HighScoreManager("highscores_medium.json")
highscores_hard = HighScoreManager("highscores_hard.json")

# --- Состояния ---
STATE_MAIN_MENU = "main_menu"
STATE_DIFFICULTY_SELECT = "difficulty_select"
STATE_CUSTOM_SETTINGS = "custom_settings"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_GAME_OVER = "game_over"
STATE_ENTER_NAME = "enter_name"
STATE_HIGH_SCORES = "high_scores"
game_state = STATE_MAIN_MENU
previous_state = STATE_MAIN_MENU

# --- Параметры текущей игры ---
current_mine_prob = 0.15
current_wall_prob = 0.05
current_wall_cluster_factor = 0.3
current_difficulty = "medium"   # "easy", "medium", "hard", "custom"

# --- Для пользовательских ползунков ---
custom_mine_prob = 0.15
custom_wall_prob = 0.05
custom_wall_cluster_factor = 0.3

# Ограничения для пользовательских ползунков
CUSTOM_MINE_MIN   = 0.1
CUSTOM_MINE_MAX   = 0.3
CUSTOM_WALL_MIN   = 0.0
CUSTOM_WALL_MAX   = 0.3
CUSTOM_CLUSTER_MIN = 0.0
CUSTOM_CLUSTER_MAX = 0.8

# --- Переменные интерфейса ---
show_fps = True # Отображение FPS и MEM
dragging = False # Движение камеры
last_mouse_x = last_mouse_y = 0
press_start_x = press_start_y = 0
DRAG_THRESHOLD = 1
input_name = ""
input_active = False
current_hs_manager = None      # В какую таблицу записывать рекорд

# Переменная для отображения нужной сложности в таблице рекордов
hs_current_difficulty = "hard"

# Шрифты
font_big = pygame.font.SysFont(None, 60)
font_medium = pygame.font.SysFont(None, 40)
font_small = pygame.font.SysFont(None, 30)

# --- Вспомогательные функции для UI ---
def draw_button(screen, rect, text, hover, font):
    color = (100, 100, 100) if hover else (60, 60, 60)
    pygame.draw.rect(screen, color, rect, border_radius=8)
    pygame.draw.rect(screen, (255, 255, 255), rect, 2, border_radius=8)
    text_surf = font.render(text, True, (255, 255, 255))
    text_rect = text_surf.get_rect(center=rect.center)
    screen.blit(text_surf, text_rect)

def draw_slider(screen, rect, value, active, color=(200,200,200)):
    pygame.draw.rect(screen, (80, 80, 80), rect, border_radius=5)
    fill_rect = pygame.Rect(rect.x, rect.y, int(rect.width * value), rect.height)
    pygame.draw.rect(screen, color, fill_rect, border_radius=5)
    pygame.draw.rect(screen, (255, 255, 255), rect, 2, border_radius=5)
    cx = rect.x + int(rect.width * value)
    cy = rect.centery
    pygame.draw.circle(screen, (255, 255, 255) if active else (200,200,200), (cx, cy), 10)

# Сброс игры
def reset_game(mine_prob=None, wall_prob=None, wall_cluster_factor=None):
    global game, zoom, camera_offset_x, camera_offset_y, game_state, input_name, current_hs_manager
    if mine_prob is None: mine_prob = current_mine_prob
    if wall_prob is None: wall_prob = current_wall_prob
    if wall_cluster_factor is None: wall_cluster_factor = current_wall_cluster_factor
    game = GameModel(mine_prob=mine_prob, wall_prob=wall_prob,
                     wall_cluster_factor=wall_cluster_factor)
    zoom = 1.0
    camera_offset_x = WINDOW_WIDTH // 2 - 5 * CELL_SIZE
    camera_offset_y = WINDOW_HEIGHT // 2 - 5 * CELL_SIZE
    game_state = STATE_PLAYING
    input_name = ""
    current_hs_manager = None

# --- Кнопки главного меню ---
menu_start_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 200, 270, 50)
menu_scores_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 280, 270, 50)
menu_exit_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 360, 270, 50)
volume_slider_rect = pygame.Rect(WINDOW_WIDTH - 210, WINDOW_HEIGHT - 40, 180, 20)

# --- Кнопки паузы ---
pause_resume_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, 250, 200, 50)
pause_menu_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, 320, 200, 50)

# --- Кнопки выбора сложности ---
diff_easy_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 200, 270, 50)
diff_medium_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 280, 270, 50)
diff_hard_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 360, 270, 50)
diff_custom_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 440, 270, 50)
diff_back_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 520, 270, 50)

# --- Ползунки пользовательских настроек ---
custom_mine_slider_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, 200, 300, 20)
custom_wall_slider_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, 270, 300, 20)
custom_cluster_slider_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, 340, 300, 20)
custom_start_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, 420, 200, 50)
custom_back_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, 480, 200, 50)

# --- Кнопки Game Over ---
game_over_restart_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 280, 270, 50)
game_over_scores_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 350, 270, 50)
game_over_menu_rect = pygame.Rect(WINDOW_WIDTH//2 - 135, 420, 270, 50)

# --- Кнопки переключения сложности в таблице рекордов ---
hs_easy_btn = pygame.Rect(200, 80, 120, 40)
hs_medium_btn = pygame.Rect(340, 80, 120, 40)
hs_hard_btn = pygame.Rect(480, 80, 120, 40)

# Флаги перетаскивания ползунков
dragging_volume = False
dragging_mine_prob = False
dragging_wall_prob = False
dragging_cluster = False

running = True
while running:
    mouse_pos = pygame.mouse.get_pos()
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # Глобальное переключение FPS
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F10:
            show_fps = not show_fps

        # --- Главное меню ---
        if game_state == STATE_MAIN_MENU:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if menu_start_rect.collidepoint(mouse_pos):
                    game_state = STATE_DIFFICULTY_SELECT
                elif menu_scores_rect.collidepoint(mouse_pos):
                    previous_state = STATE_MAIN_MENU
                    hs_current_difficulty = "hard"
                    game_state = STATE_HIGH_SCORES
                elif menu_exit_rect.collidepoint(mouse_pos):
                    running = False
                if volume_slider_rect.collidepoint(mouse_pos):
                    dragging_volume = True
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging_volume = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging_volume:
                    rel_x = mouse_pos[0] - volume_slider_rect.x
                    vol = max(0.0, min(1.0, rel_x / volume_slider_rect.width))
                    set_global_volume(vol)

        # --- Выбор сложности ---
        elif game_state == STATE_DIFFICULTY_SELECT:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if diff_easy_rect.collidepoint(mouse_pos):
                    current_difficulty = "easy"
                    current_mine_prob, current_wall_prob, current_wall_cluster_factor = 0.1, 0.03, 0.2
                    reset_game()
                elif diff_medium_rect.collidepoint(mouse_pos):
                    current_difficulty = "medium"
                    current_mine_prob, current_wall_prob, current_wall_cluster_factor = 0.15, 0.05, 0.2
                    reset_game()
                elif diff_hard_rect.collidepoint(mouse_pos):
                    current_difficulty = "hard"
                    current_mine_prob, current_wall_prob, current_wall_cluster_factor = 0.18, 0.08, 0.25
                    reset_game()
                elif diff_custom_rect.collidepoint(mouse_pos):
                    current_difficulty = "custom"
                    custom_mine_prob = current_mine_prob
                    custom_wall_prob = current_wall_prob
                    custom_wall_cluster_factor = current_wall_cluster_factor
                    game_state = STATE_CUSTOM_SETTINGS
                elif diff_back_rect.collidepoint(mouse_pos):
                    game_state = STATE_MAIN_MENU

        # --- Пользовательские настройки ---
        elif game_state == STATE_CUSTOM_SETTINGS:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if custom_mine_slider_rect.collidepoint(mouse_pos):
                    dragging_mine_prob = True
                elif custom_wall_slider_rect.collidepoint(mouse_pos):
                    dragging_wall_prob = True
                elif custom_cluster_slider_rect.collidepoint(mouse_pos):
                    dragging_cluster = True
                elif custom_start_rect.collidepoint(mouse_pos):
                    current_mine_prob = custom_mine_prob
                    current_wall_prob = custom_wall_prob
                    current_wall_cluster_factor = custom_wall_cluster_factor
                    current_difficulty = "custom"
                    reset_game()
                elif custom_back_rect.collidepoint(mouse_pos):
                    game_state = STATE_DIFFICULTY_SELECT
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging_mine_prob = dragging_wall_prob = dragging_cluster = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging_mine_prob:
                    rel = max(0.0, min(1.0, (mouse_pos[0] - custom_mine_slider_rect.x) / custom_mine_slider_rect.width))
                    custom_mine_prob = CUSTOM_MINE_MIN + rel * (CUSTOM_MINE_MAX - CUSTOM_MINE_MIN)
                elif dragging_wall_prob:
                    rel = max(0.0, min(1.0, (mouse_pos[0] - custom_wall_slider_rect.x) / custom_wall_slider_rect.width))
                    custom_wall_prob = CUSTOM_WALL_MIN + rel * (CUSTOM_WALL_MAX - CUSTOM_WALL_MIN)
                elif dragging_cluster:
                    rel = max(0.0, min(1.0, (mouse_pos[0] - custom_cluster_slider_rect.x) / custom_cluster_slider_rect.width))
                    custom_wall_cluster_factor = CUSTOM_CLUSTER_MIN + rel * (CUSTOM_CLUSTER_MAX - CUSTOM_CLUSTER_MIN)

        # ---Игра ---
        elif game_state == STATE_PLAYING:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                game.pause()
                game_state = STATE_PAUSED
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    dragging = True
                    last_mouse_x, last_mouse_y = event.pos
                    press_start_x, press_start_y = event.pos
                elif event.button == 3:  # правая кнопка
                    mouse_x, mouse_y = pygame.mouse.get_pos()
                    cell_size = CELL_SIZE * zoom
                    grid_x = int((mouse_x - camera_offset_x) // cell_size)
                    grid_y = int((mouse_y - camera_offset_y) // cell_size)
                    result = game.toggle_flag(grid_x, grid_y)
                    if result == 'set':
                        safe_play(sound_flag)
                    elif result == 'removed':
                        safe_play(sound_unflag)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    dx = event.pos[0] - press_start_x
                    dy = event.pos[1] - press_start_y
                    distance = (dx ** 2 + dy ** 2) ** 0.5
                    if distance < DRAG_THRESHOLD:
                        mouse_x, mouse_y = event.pos
                        cell_size = CELL_SIZE * zoom
                        grid_x = int((mouse_x - camera_offset_x) // cell_size)
                        grid_y = int((mouse_y - camera_offset_y) // cell_size)
                        cell_before = game.grid.get((grid_x, grid_y))
                        cell_was_opened = cell_before.is_opened if cell_before else True
                        result = game.open_cell(grid_x, grid_y)
                        if not result:
                            safe_play(sound_explode)
                            if current_difficulty == "custom":
                                game_state = STATE_GAME_OVER
                            else:
                                if current_difficulty == "easy":
                                    hs_manager = highscores_easy
                                elif current_difficulty == "medium":
                                    hs_manager = highscores_medium
                                else:
                                    hs_manager = highscores_hard

                                if hs_manager.is_high_score(game.cells_opened):
                                    current_hs_manager = hs_manager
                                    game_state = STATE_ENTER_NAME
                                    input_name = ""
                                    input_active = True
                                else:
                                    current_hs_manager = None
                                    game_state = STATE_GAME_OVER
                        else:
                            cell_after = game.grid.get((grid_x, grid_y))
                            if cell_after and cell_after.is_opened and not cell_after.is_mine and not cell_was_opened:
                                safe_play(sound_open)
                    dragging = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging:
                    mouse_x, mouse_y = event.pos
                    dx = mouse_x - last_mouse_x
                    dy = mouse_y - last_mouse_y
                    camera_offset_x += dx
                    camera_offset_y += dy
                    last_mouse_x, last_mouse_y = mouse_x, mouse_y
            elif event.type == pygame.MOUSEWHEEL:
                if event.y > 0:
                    new_zoom = zoom + ZOOM_STEP
                else:
                    new_zoom = zoom - ZOOM_STEP
                new_zoom = max(MIN_ZOOM, min(MAX_ZOOM, new_zoom))
                mouse_x, mouse_y = pygame.mouse.get_pos()
                camera_offset_x = mouse_x - (mouse_x - camera_offset_x) * (new_zoom / zoom)
                camera_offset_y = mouse_y - (mouse_y - camera_offset_y) * (new_zoom / zoom)
                zoom = new_zoom

        # --- Пауза ---
        elif game_state == STATE_PAUSED:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                game.resume()
                game_state = STATE_PLAYING
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Кнопка "Продолжить"
                if pause_resume_rect.collidepoint(mouse_pos):
                    game.resume()
                    game_state = STATE_PLAYING
                # Кнопка "Главное меню"
                elif pause_menu_rect.collidepoint(mouse_pos):
                    game_state = STATE_MAIN_MENU
                # Громкость
                if volume_slider_rect.collidepoint(mouse_pos):
                    dragging_volume = True
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging_volume = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging_volume:
                    rel_x = mouse_pos[0] - volume_slider_rect.x
                    vol = max(0.0, min(1.0, rel_x / volume_slider_rect.width))
                    set_global_volume(vol)

        # --- Game Over ---
        elif game_state == STATE_GAME_OVER:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game_over_restart_rect.collidepoint(mouse_pos):
                    reset_game()
                elif game_over_scores_rect.collidepoint(mouse_pos):
                    previous_state = STATE_GAME_OVER
                    # Открываем таблицу соответствующей сложности
                    if current_difficulty == "easy":
                        hs_current_difficulty = "easy"
                    elif current_difficulty == "medium":
                        hs_current_difficulty = "medium"
                    else:
                        hs_current_difficulty = "hard"
                    game_state = STATE_HIGH_SCORES
                elif game_over_menu_rect.collidepoint(mouse_pos):
                    game_state = STATE_MAIN_MENU

        # --- Ввод имени, рекорд ---
        elif game_state == STATE_ENTER_NAME:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    if input_name.strip() == "":
                        input_name = "Аноним"
                    if current_hs_manager:
                        current_hs_manager.add_score(input_name.strip(), game.cells_opened)
                    game_state = STATE_GAME_OVER
                elif event.key == pygame.K_BACKSPACE:
                    input_name = input_name[:-1]
                else:
                    if event.unicode.isprintable() and len(input_name) < 20:
                        input_name += event.unicode

        # --- Таблица рекордов ---
        elif game_state == STATE_HIGH_SCORES:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Кнопки сложности
                if hs_easy_btn.collidepoint(mouse_pos):
                    hs_current_difficulty = "easy"
                elif hs_medium_btn.collidepoint(mouse_pos):
                    hs_current_difficulty = "medium"
                elif hs_hard_btn.collidepoint(mouse_pos):
                    hs_current_difficulty = "hard"
                back_rect = pygame.Rect(WINDOW_WIDTH//2 - 50, WINDOW_HEIGHT - 80, 100, 40)
                if back_rect.collidepoint(mouse_pos):
                    game_state = previous_state

    # --- Отрисовка GUI ---
    screen.fill((30, 30, 30))

    if game_state == STATE_MAIN_MENU:
        title = font_big.render("Бесконечный сапер", True, (255, 255, 0))
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 80))
        draw_button(screen, menu_start_rect, "Начать игру", menu_start_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, menu_scores_rect, "Таблица рекордов", menu_scores_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, menu_exit_rect, "Выйти", menu_exit_rect.collidepoint(mouse_pos), font_medium)
        vol_text = font_small.render(f"Громкость: {int(volume*100)}%", True, (255,255,255))
        screen.blit(vol_text, (volume_slider_rect.x, volume_slider_rect.y - 25))
        draw_slider(screen, volume_slider_rect, volume, dragging_volume)

    elif game_state == STATE_DIFFICULTY_SELECT:
        title = font_big.render("Выберите сложность", True, (255, 255, 0))
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 80))
        draw_button(screen, diff_easy_rect, "Легкий", diff_easy_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, diff_medium_rect, "Средний", diff_medium_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, diff_hard_rect, "Тяжелый", diff_hard_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, diff_custom_rect, "Пользовательский", diff_custom_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, diff_back_rect, "Назад", diff_back_rect.collidepoint(mouse_pos), font_medium)

    elif game_state == STATE_CUSTOM_SETTINGS:
        title = font_big.render("Пользовательские настройки", True, (255, 255, 0))
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 50))
        mine_label = font_small.render(f"Мины: {int(custom_mine_prob*100)}%", True, (255,255,255))
        screen.blit(mine_label, (custom_mine_slider_rect.x, custom_mine_slider_rect.y - 25))
        norm_mine = (custom_mine_prob - CUSTOM_MINE_MIN) / (CUSTOM_MINE_MAX - CUSTOM_MINE_MIN)
        draw_slider(screen, custom_mine_slider_rect, norm_mine, dragging_mine_prob, (255, 100, 100))
        norm_wall = (custom_wall_prob - CUSTOM_WALL_MIN) / (CUSTOM_WALL_MAX - CUSTOM_WALL_MIN)
        draw_slider(screen, custom_wall_slider_rect, norm_wall, dragging_wall_prob, (150, 150, 150))
        norm_cluster = (custom_wall_cluster_factor - CUSTOM_CLUSTER_MIN) / (CUSTOM_CLUSTER_MAX - CUSTOM_CLUSTER_MIN)
        draw_slider(screen, custom_cluster_slider_rect, norm_cluster, dragging_cluster, (100, 100, 255))
        wall_label = font_small.render(f"Стены: {int(custom_wall_prob*100)}%", True, (255,255,255))
        screen.blit(wall_label, (custom_wall_slider_rect.x, custom_wall_slider_rect.y - 25))
        cluster_label = font_small.render(f"Кластер: {int(custom_wall_cluster_factor*100)}%", True, (255,255,255))
        screen.blit(cluster_label, (custom_cluster_slider_rect.x, custom_cluster_slider_rect.y - 25))
        draw_button(screen, custom_start_rect, "Начать игру", custom_start_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, custom_back_rect, "Назад", custom_back_rect.collidepoint(mouse_pos), font_medium)

    elif game_state in (STATE_PLAYING, STATE_GAME_OVER, STATE_ENTER_NAME):
        draw_grid(screen, game.grid, camera_offset_x, camera_offset_y, zoom,
                  game_over=(game_state != STATE_PLAYING))
        # Статистика
        elapsed = game.get_elapsed_seconds()
        mins, secs = int(elapsed // 60), int(elapsed % 60)
        time_str = f"Время: {mins:02d}:{secs:02d}"
        cells_text = font_small.render(f"Клеток открыто: {game.cells_opened}", True, (255,255,255))
        flags_text = font_small.render(f"Флажков поставлено: {game.flags_placed}", True, (255,255,255))
        time_text = font_small.render(time_str, True, (255,255,255))
        screen.blit(cells_text, (10, 10))
        screen.blit(flags_text, (10, 35))
        screen.blit(time_text, (10, 60))

        # Затемнение и интерфейс для GAME_OVER / ENTER_NAME
        if game_state in (STATE_GAME_OVER, STATE_ENTER_NAME):
            overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
            overlay.set_alpha(160)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))

            if game_state == STATE_GAME_OVER:
                go_text = font_big.render("GAME OVER", True, (255, 50, 50))
                go_rect = go_text.get_rect(center=(WINDOW_WIDTH // 2, 100))
                screen.blit(go_text, go_rect)
                draw_button(screen, game_over_restart_rect, "Начать заново", game_over_restart_rect.collidepoint(mouse_pos), font_medium)
                draw_button(screen, game_over_scores_rect, "Таблица рекордов", game_over_scores_rect.collidepoint(mouse_pos), font_medium)
                draw_button(screen, game_over_menu_rect, "Главное меню", game_over_menu_rect.collidepoint(mouse_pos), font_medium)

            elif game_state == STATE_ENTER_NAME:
                prompt = font_medium.render("Новый рекорд! Введите имя:", True, (255, 255, 0))
                screen.blit(prompt, (WINDOW_WIDTH // 2 - prompt.get_width() // 2, 200))
                input_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, 260, 200, 40)
                pygame.draw.rect(screen, (255, 255, 255), input_rect, 2)
                name_surf = font_small.render(input_name, True, (255, 255, 255))
                screen.blit(name_surf, (input_rect.x + 5, input_rect.y + 5))
                if len(input_name) < 20:
                    cursor_x = input_rect.x + 5 + name_surf.get_width() + 2
                    pygame.draw.line(screen, (255, 255, 255),
                                     (cursor_x, input_rect.y + 5),
                                     (cursor_x, input_rect.y + 35), 2)

    elif game_state == STATE_PAUSED:
        draw_grid(screen, game.grid, camera_offset_x, camera_offset_y, zoom, game_over=False)
        # Затемнение
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        overlay.set_alpha(160)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        # Заголовок
        pause_text = font_big.render("Пауза", True, (255, 255, 0))
        screen.blit(pause_text, (WINDOW_WIDTH//2 - pause_text.get_width()//2, 150))
        # Кнопки
        draw_button(screen, pause_resume_rect, "Продолжить", pause_resume_rect.collidepoint(mouse_pos), font_medium)
        draw_button(screen, pause_menu_rect, "Главное меню", pause_menu_rect.collidepoint(mouse_pos), font_medium)
        # Ползунок громкости
        vol_text = font_small.render(f"Громкость: {int(volume*100)}%", True, (255,255,255))
        screen.blit(vol_text, (volume_slider_rect.x, volume_slider_rect.y - 25))
        draw_slider(screen, volume_slider_rect, volume, dragging_volume)

    elif game_state == STATE_HIGH_SCORES:
        screen.fill((20, 20, 50))
        # Заголовок в зависимости от сложности
        diff_names = {"easy": "Легкая", "medium": "Средняя", "hard": "Тяжелая"}
        title = font_big.render(f"Рекорды — {diff_names[hs_current_difficulty]}", True, (255, 255, 0))
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 20))

        # Кнопки переключения сложности
        draw_button(screen, hs_easy_btn, "Легкая", hs_current_difficulty == "easy" or hs_easy_btn.collidepoint(mouse_pos), font_small)
        draw_button(screen, hs_medium_btn, "Средняя", hs_current_difficulty == "medium" or hs_medium_btn.collidepoint(mouse_pos), font_small)
        draw_button(screen, hs_hard_btn, "Тяжелая", hs_current_difficulty == "hard" or hs_hard_btn.collidepoint(mouse_pos), font_small)

        # Выбираем нужный менеджер
        if hs_current_difficulty == "easy":
            hs = highscores_easy
        elif hs_current_difficulty == "medium":
            hs = highscores_medium
        else:
            hs = highscores_hard

        y = 140
        for i, entry in enumerate(hs.scores):
            line = f"{i+1}. {entry['name']} — {entry['score']}"
            text_surf = font_small.render(line, True, (255, 255, 255))
            screen.blit(text_surf, (100, y))
            y += 35
        if not hs.scores:
            empty = font_small.render("Рекордов пока нет", True, (150, 150, 150))
            screen.blit(empty, (100, y))

        # Кнопка "Назад"
        back_rect = pygame.Rect(WINDOW_WIDTH//2 - 50, WINDOW_HEIGHT - 80, 100, 40)
        draw_button(screen, back_rect, "Назад", back_rect.collidepoint(mouse_pos), font_small)

    # --- FPS и память ---
    if show_fps:
        fps = clock.get_fps()
        process = psutil.Process(os.getpid())
        mem_mb = process.memory_info().rss / (1024 * 1024)
        fps_text = font_small.render(f"FPS: {fps:.1f}  |  Mem: {mem_mb:.1f} MB", True, (255, 255, 0))
        screen.blit(fps_text, (10, WINDOW_HEIGHT - 30))

    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
sys.exit()