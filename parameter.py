"""ゲーム全体で使う数値。速さの単位はすべて「マス/秒」。"""

# 迷路と画面
game_max_row = 21
game_max_col = 21
wall_size = 40
maze_px = wall_size * game_max_col
panel_px = 320
win_width = maze_px + panel_px
win_height = maze_px
FPS = 60
STEP = 1.0 / FPS

# 方向
UP, DOWN, LEFT, RIGHT = (0, -1), (0, 1), (-1, 0), (1, 0)
DIRECTIONS = (UP, LEFT, DOWN, RIGHT)

# 色
white = (255, 255, 255)
black = (0, 0, 0)
yellow = (255, 226, 60)
ghost_colors = {
    'chaser': (255, 64, 84),
    'ambusher': (255, 140, 226),
    'flanker': (60, 232, 255),
    'drifter': (255, 168, 62),
}

# ルール
START_LIVES = 3
EXTRA_LIFE_SCORES = (10000, 50000)
DOT_SCORE = 10
POWER_SCORE = 50
GHOST_SCORES = (200, 400, 800, 1600)
NEAR_MISS_SCORE = 100
COMBO_WINDOW = 1.7          # この秒数ドットを食べないとコンボが切れる
COMBO_STEP = 12             # 何個ごとに倍率が上がるか
MAX_MULTIPLIER = 5
LAST_SPURT_DOTS = 30
GAUGE_MAX = 100.0
DASH_COST = 50.0
DASH_TIME = 0.45
DASH_SPEED = 2.1            # 通常の何倍か
STUN_TIME = 1.6             # ダッシュですり抜けられたゴーストが止まる秒数
HIT_DISTANCE = 0.6
NEAR_DISTANCE = 1.25
NEAR_EXIT = 1.9
FRUIT_AT_DOTS = (65, 145)
FRUIT_TIME = 9.0
FRUITS = (('cherry', 100), ('strawberry', 300), ('orange', 500), ('apple', 700),
          ('melon', 1000), ('star', 2000))

READY_TIME = 2.2
DYING_TIME = 1.7
CLEAR_TIME = 2.8

# ステージごとの配色（壁, 差し色, 背景）
THEMES = (
    ((58, 104, 255), (92, 220, 255), (6, 7, 22)),
    ((255, 66, 160), (255, 176, 96), (20, 5, 20)),
    ((24, 214, 150), (190, 255, 120), (3, 17, 17)),
    ((255, 128, 40), (255, 222, 90), (22, 9, 4)),
    ((160, 92, 255), (110, 230, 255), (13, 5, 26)),
    ((150, 176, 220), (255, 224, 120), (9, 12, 20)),
)


def theme(level):
    return THEMES[(level - 1) % len(THEMES)]


def fruit(level):
    return FRUITS[min(level, len(FRUITS)) - 1]


class LevelParams(object):
    """ステージ番号から難しさを決める。8 で頭打ち。"""

    def __init__(self, level):
        k = min(level - 1, 7) / 7.0
        self.pacman_speed = 7.4 + 1.0 * k
        self.ghost_speed = 6.0 + 2.2 * k
        self.fright_speed = 4.0 + 0.8 * k
        self.eyes_speed = 15.0
        self.tunnel_rate = 0.6
        self.fright_time = 7.5 - 4.5 * k
        self.mistake = 0.35 * (1 - k) ** 2    # 分かれ道で判断を間違える割合
        self.scatter_time = 6.0 - 3.5 * k
        self.chase_time = 14.0 + 12.0 * k
        self.release = (0.0, 2.5 - 1.5 * k, 6.0 - 4.0 * k, 10.0 - 7.0 * k)
        self.rage_bonus = 0.6                  # 残りわずかになった時の追跡役の加速
