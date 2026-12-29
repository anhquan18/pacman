import random

import pytest

import map as maze
from parameter import (DASH_COST, DIRECTIONS, GAUGE_MAX, LEFT, MAX_MULTIPLIER, RIGHT,
                       STEP, UP, LevelParams)
from stage import World


@pytest.fixture
def world():
    """ゴーストを巣に留め、すぐ操作できる状態のステージ1。"""
    w = World(seed=1)
    w.state = 'play'
    for g in w.ghosts:
        g.mode, g.tile, g.progress, g.wait = 'house', (10, 10), 0.0, 1e9
    return w


def put(entity, tile, direction, progress=0.0):
    entity.tile, entity.dir, entity.progress = tile, direction, progress
    if hasattr(entity, 'want'):
        entity.want = direction


def hunt(ghost, tile, direction=LEFT, stun=0.0):
    put(ghost, tile, direction)
    ghost.mode, ghost.stun, ghost.fright, ghost.path = 'hunt', stun, False, []


def run(w, seconds):
    names = []
    for _ in range(int(round(seconds / STEP))):
        w.step(STEP)
        names += [e[0] for e in w.pop_events()]
    return names


def test_early_press_turns_at_the_next_corner(world):
    put(world.pacman, (8, 3), LEFT)
    world.turn(UP)                       # (7,3) (6,3) の上は壁、(5,3) の上は道
    run(world, 0.75)
    assert world.pacman.tile[0] == 5 and world.pacman.dir == UP


def test_slightly_late_press_still_turns(world):
    put(world.pacman, (5, 3), LEFT, progress=0.2)
    world.turn(UP)
    world.step(STEP)
    assert world.pacman.dir == UP and world.pacman.tile == (5, 3)


def test_reverse_is_immediate(world):
    put(world.pacman, (5, 3), LEFT, progress=0.5)
    world.turn(RIGHT)
    world.step(STEP)
    assert world.pacman.dir == RIGHT


def test_random_play_never_enters_walls():
    for seed in range(4):
        w, rng = World(seed=seed), random.Random(seed)
        for i in range(60 * 60):
            if i % 5 == 0:
                w.turn(rng.choice(DIRECTIONS))
            if i % 90 == 0:
                w.gauge = GAUGE_MAX
                w.dash()
            w.lives = 3
            w.step(STEP)
            assert w.pacman.tile in maze.distances(maze.PACMAN_START)
            if w.pacman.progress > 0:
                assert maze.move(w.pacman.tile, w.pacman.dir) in maze.neighbors(w.pacman.tile)
            for g in w.ghosts:
                assert not maze.is_wall(g.tile)
                assert 0 <= g.progress < 1


def test_dash_and_reverse_inside_the_tunnel(world):
    put(world.pacman, (1, 9), LEFT)
    world.gauge = GAUGE_MAX
    assert world.dash()
    for i in range(40):
        world.turn(LEFT if i % 7 else RIGHT)
        world.step(STEP)
        assert world.pacman.tile in maze.neighbors(world.pacman.tile) or \
            not maze.is_wall(world.pacman.tile)
        assert world.pacman.tile[1] == 9


def test_combo_raises_multiplier_then_breaks(world):
    put(world.pacman, (1, 19), RIGHT)
    names = run(world, 2.4)
    assert world.combo >= 15 and world.multiplier == 2 and 'combo_up' in names
    world.dots.clear()
    world.dots.add((1, 1))
    names = run(world, 2.0)
    assert world.combo == 0 and world.multiplier == 1 and 'combo_break' in names


def test_ghost_chain_doubles_and_perfect_bonus(world):
    world.start_power()
    for i, g in enumerate(world.ghosts):
        hunt(g, world.pacman.tile)
        g.fright = True
    before = world.score
    world.collide()
    names = [e for e in world.pop_events()]
    assert [e[1]['points'] for e in names if e[0] == 'ghost'] == [200, 400, 800, 1600]
    assert 'perfect' in [e[0] for e in names]
    assert world.score - before >= 3000
    assert all(g.mode == 'eyes' for g in world.ghosts)


def test_eyes_ignore_next_power_dot_and_reach_home(world):
    g = world.ghosts[0]
    hunt(g, (1, 1))
    g.mode = 'eyes'
    world.start_power()
    assert not g.fright
    modes = set()
    for _ in range(240):
        world.step(STEP)
        modes.add(g.mode)
    assert 'leave' in modes and not g.fright


def test_touching_a_ghost_costs_a_life_and_ends_at_zero(world):
    for left in (2, 1, 0):
        world.state = 'play'
        hunt(world.ghosts[0], world.pacman.tile)
        names = run(world, 0.05)
        assert 'die' in names and world.state == 'dying'
        run(world, 2.0)
        assert world.lives == left
    assert world.state == 'gameover'


def test_near_miss_gives_points_and_gauge_once(world):
    g = world.ghosts[0]
    hunt(g, (9, 15))
    world.gauge = 0
    world.near_check(g, 1.0)
    world.near_check(g, 2.0)
    world.near_check(g, 1.0)
    world.near_check(g, 2.0)
    names = [e[0] for e in world.pop_events()]
    assert names.count('near') == 1 and world.gauge > 0


def test_dash_needs_gauge_and_passes_through_ghosts(world):
    world.gauge = DASH_COST - 1
    assert not world.dash()
    world.gauge = DASH_COST
    assert world.dash() and world.gauge == 0
    hunt(world.ghosts[0], world.pacman.tile)
    names = run(world, 0.05)
    assert 'pierce' in names and world.state == 'play'
    assert world.ghosts[0].stun > 0


def test_clearing_dots_moves_to_next_level(world):
    world.dots.clear()
    world.dots.add((9, 16))
    names = run(world, 0.5)
    assert 'clear' in names and world.state == 'clear'
    run(world, 3.0)
    assert world.level == 2 and len(world.dots) == len(maze.start_dots())


def test_scene_priority(world):
    assert world.scene() == 'normal'
    hunt(world.ghosts[0], (9, 15))
    put(world.pacman, (9, 16), LEFT)
    world.measure_threat()
    assert world.scene() == 'tension'
    world.dots = set(sorted(world.dots)[:30])
    assert world.scene() == 'climax'
    world.combo = 1000
    assert world.multiplier == MAX_MULTIPLIER and world.scene() == 'fever'
    world.start_power()
    assert world.scene() == 'power'


def test_each_ghost_has_its_own_plan(world):
    put(world.pacman, (5, 3), LEFT)
    world.phase = 'chase'
    world.params.mistake = 0
    for g in world.ghosts:
        hunt(g, (15, 19), LEFT)
        g.whim = 1e9                    # 気まぐれ役は「うろつく」に固定
        g.wander = (19, 19)
    world.measure_threat()
    targets = {}
    for g in world.ghosts:
        g.decide(world)
        targets[g.role] = g.path[-1]
    assert targets['chaser'] == (5, 3)
    assert targets['ambusher'] not in ((5, 3), targets['drifter'])
    assert targets['flanker'] == (5, 3)
    chaser, flanker = world.ghosts[0], world.ghosts[2]
    assert set(chaser.path[2:-2]) != set(flanker.path[2:-2])


def test_ghosts_do_not_turn_back_while_hunting():
    w = World(seed=5)
    w.state = 'play'
    last = {}
    for _ in range(60 * 20):
        w.lives, w.state = 3, 'play'
        w.power_timer = 0
        w.dots = maze.start_dots()
        w.step(STEP)
        for g in w.ghosts:
            if g.mode == 'hunt' and not g.fright and g.role in last:
                old = last[g.role]
                if old[2] == w.deaths and not old[3]:
                    assert g.dir != (-old[0][0], -old[0][1])
            if g.mode == 'hunt':
                last[g.role] = (g.dir, g.tile, w.deaths, g.fright)
            else:
                last.pop(g.role, None)


def test_later_levels_are_harder():
    a, b, c = LevelParams(1), LevelParams(4), LevelParams(20)
    assert a.ghost_speed < b.ghost_speed < c.ghost_speed
    assert a.mistake > b.mistake > c.mistake == 0
    assert a.fright_time > c.fright_time > 2
    assert c.ghost_speed < c.pacman_speed


def test_near_miss_is_forgotten_when_power_starts(world):
    g = world.ghosts[0]
    hunt(g, (9, 15))
    world.near_check(g, 1.0)
    world.start_power()
    assert not g.near


def test_clearing_ends_the_dash(world):
    world.gauge = GAUGE_MAX
    world.dash()
    world.dots.clear()
    world.step(STEP)
    assert world.state == 'clear' and world.dash_timer == 0


def test_eaten_ghost_leaves_at_once_even_if_stunned(world):
    g = world.ghosts[0]
    hunt(g, world.pacman.tile, stun=1.5)
    g.fright = True
    world.power_timer = 5
    world.collide()
    assert g.mode == 'eyes' and g.stun == 0
