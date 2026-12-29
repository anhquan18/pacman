import random

import map as maze
from astar import astar


def open_tiles():
    return [t for t in maze.distances((10, 16))]


def test_every_dot_is_reachable_and_none_in_ghost_house():
    dots = maze.start_dots()
    reach = maze.distances(maze.PACMAN_START)
    assert len(dots) > 190
    assert all(d in reach for d in dots)
    assert not dots & maze.HOUSE and maze.DOOR not in dots
    assert maze.POWER_DOTS <= dots


def test_path_length_matches_breadth_first_search():
    rng = random.Random(3)
    tiles = open_tiles()
    for _ in range(200):
        a, b = rng.choice(tiles), rng.choice(tiles)
        path = astar(a, b, maze.neighbors)
        assert path[0] == a and path[-1] == b
        assert len(path) - 1 == maze.distances(a)[b]
        assert all(q in maze.neighbors(p) for p, q in zip(path, path[1:]))


def test_path_uses_the_tunnel():
    path = astar((0, 9), (20, 9), maze.neighbors)
    assert path == [(0, 9), (20, 9)]


def test_cost_makes_the_path_go_around():
    direct = astar((1, 1), (5, 1), maze.neighbors)
    around = astar((1, 1), (5, 1), maze.neighbors,
                   cost=lambda t: 50 if t == (3, 1) else 1)
    assert (3, 1) in direct
    assert (3, 1) not in around and around[-1] == (5, 1)


def test_banned_first_step_is_respected():
    path = astar((10, 3), (5, 3), maze.neighbors, banned=(9, 3))
    assert path[1] == (11, 3) and path[-1] == (5, 3)


def test_unreachable_goal_gives_empty_path():
    assert astar((1, 1), (0, 7), maze.neighbors) == []
    assert astar((1, 1), (10, 10), maze.neighbors) == []


def test_only_ghosts_can_use_the_house():
    path = astar((10, 7), (10, 10), lambda t: maze.neighbors(t, ghost=True))
    assert path == [(10, 7), (10, 8), (10, 9), (10, 10)]
