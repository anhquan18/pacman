"""迷路の形と、道のつながり。pygame には依存しない。"""
from collections import deque

from parameter import DIRECTIONS, game_max_col, game_max_row


def create_game_map(): #0  1  2  3  4  5  6  7  8  9  10 11 12 13 14 15 16 17 18 19 20
    game_map =      [  [1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1],  # 0
                       [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],  # 1
                       [1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1],  # 2
                       [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],  # 3
                       [1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1],  # 4
                       [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1],  # 5
                       [1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1],  # 6
                       [0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0],  # 7
                       [1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1],  # 8
                       [0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0],  # 9
                       [1, 1, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1],  # 10
                       [0, 0, 1, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0],  # 11
                       [1, 1, 1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1, 1, 1],  # 12
                       [1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 1],  # 13
                       [1, 0, 1, 1, 1, 0, 0, 0, 1, 0, 1, 0, 1, 0, 0, 0, 1, 1, 1, 0, 1],  # 14
                       [1, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1],  # 15
                       [1, 0, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 0, 1],  # 16
                       [1, 0, 0, 0, 0, 0, 1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 1],  # 17
                       [1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1],  # 18
                       [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],  # 19
                       [1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1] ] # 20
    return game_map


GRID = create_game_map()
DOOR = (10, 8)
HOUSE = frozenset((x, y) for x in (9, 10, 11) for y in (9, 10))
HOUSE_EXIT = (10, 7)
HOUSE_CENTER = (10, 9)
PACMAN_START = (10, 16)
FRUIT_TILE = (10, 12)
POWER_DOTS = frozenset([(1, 2), (19, 2), (1, 16), (19, 16)])
CORNERS = {'chaser': (19, 1), 'ambusher': (1, 1), 'flanker': (19, 19), 'drifter': (1, 19)}


def wrap(tile):
    return tile[0] % game_max_col, tile[1] % game_max_row


def move(tile, direction):
    return wrap((tile[0] + direction[0], tile[1] + direction[1]))


def is_wall(tile):
    return GRID[tile[1]][tile[0]] == 1


def _build(ghost):
    private = set() if ghost else HOUSE | {DOOR}
    table = {}
    for y in range(game_max_row):
        for x in range(game_max_col):
            if is_wall((x, y)) or (x, y) in private:
                continue
            around = [move((x, y), d) for d in DIRECTIONS]
            table[(x, y)] = tuple(t for t in around if not is_wall(t) and t not in private)
    return table


# 毎回壁を調べずに済むよう、つながりは最初に1度だけ作る
_OPEN = _build(ghost=False)
_OPEN_GHOST = _build(ghost=True)


def neighbors(tile, ghost=False):
    return (_OPEN_GHOST if ghost else _OPEN).get(tile, ())


def distances(start):
    """start から各マスまでの道のり（幅優先探索）。"""
    dist = {start: 0}
    queue = deque([start])
    while queue:
        tile = queue.popleft()
        for n in _OPEN.get(tile, ()):
            if n not in dist:
                dist[n] = dist[tile] + 1
                queue.append(n)
    return dist


ALL_TILES = tuple(sorted(distances(PACMAN_START)))
TUNNEL = frozenset(t for t in ALL_TILES
                   if t[1] in (0, game_max_row - 1) or
                   (t[1] == 9 and (t[0] <= 2 or t[0] >= game_max_col - 3)))


def start_dots():
    return set(ALL_TILES) - {PACMAN_START, FRUIT_TILE}


def delta(a, b):
    """a から b への近い方の差。反対側へ抜けるトンネルも考える。"""
    dx = (b[0] - a[0] + game_max_col / 2.0) % game_max_col - game_max_col / 2.0
    dy = (b[1] - a[1] + game_max_row / 2.0) % game_max_row - game_max_row / 2.0
    return dx, dy
