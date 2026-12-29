"""パックマン アレンジ版。起動: python3 game_start.py"""
import time

import pygame
from pygame.locals import (K_DOWN, K_ESCAPE, K_F11, K_KP_ENTER, K_LEFT, K_LSHIFT, K_RETURN, K_RIGHT,
                           K_RSHIFT, K_SPACE, K_UP, KEYDOWN, QUIT, K_a, K_m, K_p, K_q, K_r)

import view
from effects import Effects
from highscore import Scores
from parameter import DOWN, LEFT, RIGHT, STEP, UP, ghost_colors, theme, white, yellow
from sound import Audio
from stage import World

ARROWS = {K_UP: UP, K_DOWN: DOWN, K_LEFT: LEFT, K_RIGHT: RIGHT}
ENTER = (K_RETURN, K_KP_ENTER)
MAX_LAG = 0.1               # 処理落ちしても、1コマで進むのは最大この秒数
MINT = (110, 255, 190)
PINK = (255, 110, 220)


class App(object):
    def __init__(self, score_file=None, seed=None):
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption('PAC-MAN ARRANGE EDITION')
        self.fullscreen = False
        self.view = view.View(view.open_window())
        self.audio = Audio()
        self.scores = Scores(score_file)
        self.fx = Effects()
        self.seed = seed
        self.world = None
        self.mode = 'title'         # title / play / pause / gameover
        self.show_paths = False
        self.clock = 0.0
        self.lag = 0.0
        self.drift = 0.0            # 丸めた時間と実際の時間の差
        self.ignore_focus = 0.0     # 全画面の切り替え直後はフォーカス喪失を無視する
        self.freeze = 0.0           # 食べた瞬間に世界を止める残り秒数
        self.warn = 0.0
        self.rank = None
        self.since_over = 0.0

    # ---- 進行 ----
    def run(self):
        now = due = time.perf_counter()
        dt = STEP
        while self.frame(dt, pygame.event.get()):
            pygame.display.flip()
            due = max(due + STEP, time.perf_counter() - STEP)   # 遅れても早回しで取り返さない
            time.sleep(max(0.0, due - time.perf_counter()))
            before, now = now, time.perf_counter()
            dt = now - before
        self.close()

    def close(self):
        self.audio.close()
        pygame.quit()

    def frame(self, dt, events):
        """1コマ分。終了するなら False。"""
        for event in events:
            if event.type == QUIT:
                self._record()
                return False
            if event.type == pygame.WINDOWFOCUSLOST:
                if self.mode == 'play' and self.ignore_focus <= 0:
                    self.mode = 'pause'
            elif event.type == KEYDOWN and not self._key(event.key):
                return False
        dt = self._steady(min(dt, MAX_LAG))
        self.clock += dt
        self.ignore_focus -= dt
        if self.mode == 'play':
            self._advance(dt)
        elif self.mode == 'gameover':
            self.since_over += dt
            self.fx.update(dt)
        elif self.mode == 'pause':
            self.fx.shake = 0.0
        if self.mode in ('title', 'gameover'):
            self.view.prepare_some(1)
        self.audio.update(self._song(), dt, quiet=self.mode == 'pause')
        self._draw(dt)
        return True

    def _steady(self, dt):
        """60fps 前後の細かな揺れをならす。ならした分は貯めておき、まとめて返す。"""
        if abs(dt - STEP) < 0.004:
            self.drift += dt - STEP
            dt = STEP
        if abs(self.drift) >= STEP:
            back = STEP if self.drift > 0 else -STEP
            self.drift -= back
            dt += back
        return dt

    def _record(self):
        """遊んでいる途中でやめても得点を残す。"""
        if self.world and self.mode in ('play', 'pause'):
            self.rank = self.scores.add(self.world.score, self.world.level)

    def _start(self):
        self.world = World(self.seed)
        self.fx.clear()
        self.mode, self.lag, self.freeze, self.rank = 'play', 0.0, 0.0, None

    def _key(self, key):
        if key == K_m:
            self.audio.cycle_mode()
        elif key == K_F11:
            self.fullscreen = not self.fullscreen
            self.ignore_focus = 1.0
            self.view.set_screen(view.open_window(self.fullscreen))
        elif self.mode == 'title':
            if key == K_ESCAPE:
                return False
            if key in ENTER or key == K_SPACE:
                self.audio.play('menu')
                self._start()
        elif self.mode == 'play':
            if key in ARROWS:
                self.world.turn(ARROWS[key])
            elif key in (K_SPACE, K_LSHIFT, K_RSHIFT):
                self.world.dash()
            elif key == K_a:
                self.show_paths = not self.show_paths
            elif key in (K_p, K_ESCAPE):
                self.mode = 'pause'
        elif self.mode == 'pause':
            if key in ARROWS:
                self.world.turn(ARROWS[key])
            elif key in (K_r, K_q):
                self._record()
                self.audio.stop_jingle()
                if key == K_r:
                    self._start()
                else:
                    self.mode = 'title'
            elif key in ENTER or key in (K_p, K_ESCAPE):
                self.mode = 'play'
        elif self.mode == 'gameover' and self.since_over > 0.8:     # 連打での読み飛ばしを防ぐ
            if key in ENTER or key == K_r:
                self.audio.stop_jingle()
                self._start()
            elif key in (K_q, K_ESCAPE):
                self.audio.stop_jingle()
                self.mode = 'title'
        return True

    def _advance(self, dt):
        world = self.world
        if self.freeze > 0:
            self.freeze -= dt
        else:
            self.lag += dt
            while self.lag >= STEP - 1e-6 and self.freeze <= 0:
                self.lag -= STEP
                world.step(STEP)
                for name, data in world.pop_events():
                    self._react(name, data)
        if world.dash_timer > 0:
            x, y = view.center(world.pacman.pos)
            self.fx.trail.append([int(x), int(y), 0.3, 0.3])
        if world.state == 'clear':
            self.view.prepare_some(world.level + 1)
        if world.state == 'play' and any(g.fright for g in world.ghosts) and world.power_timer < 2.0:
            self.warn -= dt
            if self.warn <= 0:
                self.warn = 0.25
                self.audio.play('power_warn')
        self.fx.update(dt)

    def _song(self):
        if self.mode == 'title':
            return 'title'
        if self.mode == 'gameover':
            return 'title' if self.since_over > 5.0 else None
        # 開始・ミス・クリアの間は曲を止め、専用の短い曲や効果音を聞かせる
        return self.world.scene() if self.world.state == 'play' else None

    # ---- 出来事 → 音と演出 ----
    def _react(self, name, data):
        fx, audio, world = self.fx, self.audio, self.world
        x, y = view.center(data['pos']) if 'pos' in data else (0, 0)
        accent = theme(world.level)[1]
        if name == 'dot':
            audio.play_dot(world.multiplier)
            fx.burst(x, y, accent, 1 + world.multiplier, 90, 0.35, 2)
        elif name == 'ghost':
            color = ghost_colors[data['role']]
            audio.play('ghost%d' % min(data['chain'], 4))
            fx.burst(x, y, color, 40, 380, 0.8, 6)
            fx.burst(x, y, white, 14, 240, 0.5, 4)
            fx.ring(x, y, color, 90 + 30 * data['chain'])
            fx.popup(x, y, str(data['points']), white, 26 + 6 * data['chain'], 1.1)
            fx.shock(4 + 3 * data['chain'])
            self.freeze = 0.10 + 0.05 * data['chain']
        elif name == 'perfect':
            audio.play('perfect')
            fx.announce('PERFECT +3000', yellow, 1.8)
            fx.shock(18)
        elif name == 'power':
            audio.play('power')
            fx.ring(x, y, white, 300, 0.6)
            fx.burst(x, y, white, 30, 320)
            fx.shock(8)
        elif name in ('combo_up', 'fever'):
            audio.play(name)
            if name == 'fever':
                fx.announce('FEVER!!', PINK, 1.5)
                fx.ring(x, y, PINK, 260, 0.6)
                fx.shock(6)
            else:
                fx.popup(x, y - 24, 'COMBO x%d' % data['multiplier'], accent, 26)
        elif name == 'near':
            audio.play('near')
            fx.popup(x, y - 26, 'NEAR MISS +%d' % data['points'], PINK, 24)
            fx.burst(x, y, PINK, 14, 260)
            self.freeze = 0.05
        elif name == 'pierce':
            audio.play('pierce')
            fx.popup(x, y - 26, 'THROUGH! +%d' % data['points'], view.GAUGE_COLOR, 28)
            fx.burst(x, y, view.GAUGE_COLOR, 34, 420)
            fx.ring(x, y, view.GAUGE_COLOR, 110)
            fx.shock(7)
            self.freeze = 0.08
        elif name == 'fruit':
            audio.play('fruit')
            fx.popup(x, y, '+%d' % data['points'], yellow, 32, 1.2)
            fx.burst(x, y, (255, 190, 90), 28)
        elif name == 'last_spurt':
            audio.play('last_spurt')
            fx.announce('LAST SPURT!', (255, 170, 60))
        elif name == 'extra_life':
            audio.play('extra_life')
            fx.announce('1UP!', MINT)
        elif name == 'die':
            audio.play('die')
            fx.burst(x, y, yellow, 60, 340, 1.1, 5)
            fx.shock(16)
            self.freeze = 0.35
        elif name == 'clear':
            fx.announce('STAGE %d CLEAR!' % data['level'], yellow, 2.6)
            audio.play('clear')
        elif name == 'ready':
            fx.clear()
            self.view.prepare(world.level)
            audio.play('ready')
        elif name == 'gameover':
            self._record()
            self.mode, self.since_over = 'gameover', 0.0
            audio.play('gameover')
        elif name in ('dash', 'dash_ready', 'fruit_appear'):
            audio.play(name)

    def _draw(self, dt):
        v, world, beat = self.view, self.world, self.audio.beat
        if self.mode == 'title':
            v.draw_title(self.scores, self.clock, beat)
            return
        scene = world.scene()
        v.draw_world(world, self.fx, scene, beat, self.clock, self.show_paths, dt)
        v.draw_panel(world, scene, beat, self.scores.best, self.audio.mode, self.show_paths, self.clock)
        if self.mode == 'pause':
            v.draw_pause()
        elif self.mode == 'gameover':
            v.draw_gameover(world, self.rank, self.clock)


if __name__ == '__main__':
    App().run()
