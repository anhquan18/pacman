"""A* 探索。ゴースト全員がこれで道を決める。"""
import heapq

from parameter import game_max_col, game_max_row


def heuristic(a, b):
    """トンネルで端がつながっているので、近い方の回り方で数える。
    実際の道のりを超えないため、A* の答えは必ず最短になる。"""
    dx = abs(a[0] - b[0])
    dy = abs(a[1] - b[1])
    return min(dx, game_max_col - dx) + min(dy, game_max_row - dy)


def astar(start, goal, neighbors, cost=None, banned=None):
    """start から goal までのマスの列を返す（両端を含む）。道が無ければ []。

    cost(tile)  そのマスに入る費用（1 以上）。大きくすると避けて通る。
    banned      最初の1歩で入ってはいけないマス（ゴーストは引き返せない）。
    """
    if start == goal:
        return [start]
    came_from = {start: None}
    g_score = {start: 0}
    # 同点なら goal に近い方（h が小さい方）を先に調べる
    h = heuristic(start, goal)
    open_set = [(h, h, start)]
    closed = set()
    while open_set:
        _, _, tile = heapq.heappop(open_set)
        if tile == goal:
            path = []
            while tile is not None:
                path.append(tile)
                tile = came_from[tile]
            path.reverse()
            return path
        if tile in closed:
            continue
        closed.add(tile)
        for n in neighbors(tile):
            if n in closed or (tile == start and n == banned):
                continue
            g = g_score[tile] + (cost(n) if cost else 1)
            if g < g_score.get(n, float('inf')):
                g_score[n] = g
                came_from[n] = tile
                h = heuristic(n, goal)
                heapq.heappush(open_set, (g + h, h, n))
    return []
