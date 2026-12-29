import json
import os

import pygame
import pytest

import highscore
import map as maze
from game_start import App
from parameter import GAUGE_MAX, STEP


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


@pytest.fixture
def app(tmpdir):
    a = App(score_file=str(tmpdir.join('scores.json')), seed=1)
    yield a
    a.close()


def frames(app, n, dt=STEP):
    for _ in range(n):
        assert app.frame(dt, [])


def start(app):
    app.frame(STEP, [key(pygame.K_RETURN)])
    app.world.state = 'play'


def test_title_play_pause_and_back(app):
    frames(app, 3)
    assert app.mode == 'title'
    start(app)
    assert app.mode == 'play'
    frames(app, 30)
    app.frame(STEP, [key(pygame.K_p)])
    before = app.world.time
    frames(app, 30)
    assert app.mode == 'pause' and app.world.time == before
    app.frame(STEP, [key(pygame.K_p)])
    frames(app, 5)
    assert app.mode == 'play' and app.world.time > before


def test_escape_on_title_quits(app):
    assert app.frame(STEP, [key(pygame.K_ESCAPE)]) is False


def test_losing_focus_pauses(app):
    start(app)
    app.frame(STEP, [pygame.event.Event(pygame.WINDOWFOCUSLOST)])
    assert app.mode == 'pause'


def test_every_situation_can_be_drawn(app):
    """全場面・全演出を描いて、落ちないことを確かめる。"""
    start(app)
    w = app.world
    app.show_paths = True
    frames(app, 200)
    for g in w.ghosts:
        g.mode, g.tile, g.progress = 'hunt', w.pacman.tile, 0.0
    w.state = 'play'
    w.gauge = GAUGE_MAX
    app.frame(STEP, [key(pygame.K_SPACE)])
    frames(app, 20)
    w.state = 'play'
    w.start_power()
    for g in w.ghosts:
        g.mode, g.tile, g.progress, g.stun, g.fright = 'hunt', w.pacman.tile, 0.0, 0.0, True
    frames(app, 60)
    w.fruit_timer = 5
    w.combo, w.combo_timer = 100, 50
    w.add_score(10000)
    frames(app, 20)
    for tile in ((0, 9), (20, 9), (5, 0), (15, 20)):
        w.pacman.tile, w.pacman.progress = tile, 0.0
        app.frame(STEP, [])
    w.state = 'play'
    w.dots = {w.pacman.nearest}
    frames(app, 260)
    assert w.level == 2


def test_game_over_saves_score_and_can_retry(app):
    start(app)
    app.world.score, app.world.lives = 4321, 1
    app.world._die()
    frames(app, 150)
    assert app.mode == 'gameover'
    assert json.load(open(app.scores.path))['scores'][0]['score'] == 4321
    frames(app, 60)
    app.frame(STEP, [key(pygame.K_RETURN)])
    assert app.mode == 'play' and app.world.score == 0


def test_long_stall_does_not_skip_the_game_forward(app):
    start(app)
    before = app.world.time
    app.frame(5.0, [])
    assert app.world.time - before <= 0.11


def test_sound_and_path_keys(app):
    start(app)
    app.frame(STEP, [key(pygame.K_a), key(pygame.K_m)])
    assert app.show_paths and app.audio.mode == 'effects'


@pytest.mark.parametrize('text', ['', '{', '[]', '{"scores": 3}', '{"scores": [{"score": "x"}, 1]}'])
def test_broken_score_file_is_ignored(tmpdir, text):
    f = tmpdir.join('s.json')
    f.write(text)
    s = highscore.Scores(str(f))
    assert s.best == 0
    assert s.add(50, 1) == 1 and s.best == 50
    assert highscore.Scores(str(f)).best == 50


def test_unwritable_score_place_is_not_fatal(tmpdir):
    blocker = tmpdir.join('file')
    blocker.write('x')
    s = highscore.Scores(os.path.join(str(blocker), 'scores.json'))
    assert s.add(10, 1) == 1


def test_scores_keep_top_five(tmpdir):
    s = highscore.Scores(str(tmpdir.join('s.json')))
    ranks = [s.add(v, 1) for v in (10, 50, 30, 40, 20, 5)]
    assert ranks == [1, 1, 2, 2, 4, None]
    assert [e['score'] for e in s.entries] == [50, 40, 30, 20, 10]


def test_power_maze_is_prepared_before_play(app):
    """初めてパワーエサを取った瞬間に絵を作り始めて止まる、を防ぐ。"""
    start(app)
    app.frame(STEP, [])
    prepared = set(app.view.mazes)
    app.world.start_power()
    app.frame(STEP, [])
    assert len(prepared) == 2 and set(app.view.mazes) == prepared
