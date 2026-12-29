"""ゲームのルール。画面も音も持たず、1/60 秒ずつ進んで出来事を events に積む。"""
import math
import random

import map as maze
from character import Ghost, Pacman
from parameter import (CLEAR_TIME, COMBO_STEP, COMBO_WINDOW, DASH_COST, DASH_SPEED, DASH_TIME,
                       DOT_SCORE, DYING_TIME, EXTRA_LIFE_SCORES, FRUIT_AT_DOTS, FRUIT_TIME,
                       GAUGE_MAX, GHOST_SCORES, HIT_DISTANCE, LAST_SPURT_DOTS, MAX_MULTIPLIER,
                       NEAR_DISTANCE, NEAR_EXIT, NEAR_MISS_SCORE, POWER_SCORE, READY_TIME,
                       START_LIVES, STUN_TIME, LevelParams, fruit)

FAR = 99


class World(object):
    """state: ready -> play -> dying / clear -> ... -> gameover"""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.events = []
        self.score = 0
        self.lives = START_LIVES
        self.level = 0
        self.gauge = DASH_COST
        self.time = 0.0
        self.deaths = 0
        self.best_combo = 0
        self.next_level()

    # ---- 準備 ----
    def next_level(self):
        self.level += 1
        self.params = LevelParams(self.level)
        self.dots = maze.start_dots()
        self.eaten = 0
        self.place()

    def place(self):
        self.pacman = Pacman()
        homes = (maze.HOUSE_EXIT, (10, 10), (9, 10), (11, 10))
        roles = ('chaser', 'ambusher', 'flanker', 'drifter')
        self.ghosts = [Ghost(r, h, w) for r, h, w in zip(roles, homes, self.params.release)]
        self.combo = 0
        self.combo_timer = 0.0
        self.power_timer = 0.0
        self.chain = 0
        self.dash_timer = 0.0
        self.fruit_timer = 0.0
        self.phase = 'scatter'
        self.phase_timer = self.params.scatter_time
        self.measure_threat()
        self.state = 'ready'
        self.state_timer = READY_TIME
        self.emit('ready')

    # ---- 操作 ----
    def turn(self, direction):
        self.pacman.want = direction

    def dash(self):
        if self.state != 'play' or self.dash_timer > 0 or self.gauge < DASH_COST:
            return False
        self.gauge -= DASH_COST
        self.dash_timer = DASH_TIME
        self.emit('dash', pos=self.pacman.pos)
        return True

    # ---- 参照 ----
    @property
    def multiplier(self):
        return min(MAX_MULTIPLIER, 1 + self.combo // COMBO_STEP)

    @property
    def last_spurt(self):
        return len(self.dots) <= LAST_SPURT_DOTS

    def scene(self):
        """今の場面。曲と画面の雰囲気はこれで決まる。"""
        if any(g.fright for g in self.ghosts):
            return 'power'
        if self.multiplier == MAX_MULTIPLIER:
            return 'fever'
        if self.last_spurt:
            return 'climax'
        return 'tension' if self.tense else 'normal'

    def emit(self, name, **data):
        self.events.append((name, data))

    def pop_events(self):
        events, self.events = self.events, []
        return events

    # ---- 進行 ----
    def step(self, dt):
        self.time += dt
        if self.state == 'play':
            self._play(dt)
            return
        if self.state == 'gameover':
            return
        self.state_timer -= dt
        if self.state_timer > 0:
            return
        if self.state == 'ready':
            self.state = 'play'
            self.emit('go')
        elif self.state == 'clear':
            self.next_level()
        elif self.state == 'dying':
            self.lives -= 1
            if self.lives > 0:
                self.gauge = max(self.gauge, DASH_COST)
                self.place()
            else:
                self.state = 'gameover'
                self.emit('gameover')

    def _play(self, dt):
        self._timers(dt)
        rate = DASH_SPEED if self.dash_timer > 0 else 1.06 if self.power_timer > 0 else 1.0
        self.dash_timer = max(0.0, self.dash_timer - dt)
        pac = self.pacman
        for tile in pac.step(self.params.pacman_speed * rate * dt) + [pac.nearest]:
            self._eat(tile)
        if not self.dots:
            self.state, self.state_timer = 'clear', CLEAR_TIME
            self.dash_timer = 0.0
            self.emit('clear', level=self.level)
            return
        self.measure_threat()
        for g in self.ghosts:
            g.step(self, dt)
        self.collide()

    def _timers(self, dt):
        if self.combo:
            self.combo_timer -= dt * (0.5 if self.power_timer > 0 else 1.0)
            if self.combo_timer <= 0:
                self.emit('combo_break', combo=self.combo)
                self.combo = 0
        if self.power_timer > 0:
            self.power_timer -= dt
            if self.power_timer <= 0 or not any(g.fright for g in self.ghosts):
                self._end_power()
        else:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self.phase = 'chase' if self.phase == 'scatter' else 'scatter'
                self.phase_timer = (self.params.chase_time if self.phase == 'chase'
                                    else self.params.scatter_time)
        if self.fruit_timer > 0:
            self.fruit_timer -= dt

    # ---- 得点 ----
    def add_score(self, points):
        before = self.score
        self.score += points
        for line in EXTRA_LIFE_SCORES:
            if before < line <= self.score:
                self.lives += 1
                self.emit('extra_life')

    def add_gauge(self, amount):
        was = self.gauge
        self.gauge = min(GAUGE_MAX, self.gauge + amount)
        if was < DASH_COST <= self.gauge:
            self.emit('dash_ready')

    def _eat(self, tile):
        if tile in self.dots:
            self.dots.remove(tile)
            self.eaten += 1
            power = tile in maze.POWER_DOTS
            old = self.multiplier
            self.combo += 1
            self.combo_timer = COMBO_WINDOW
            self.best_combo = max(self.best_combo, self.combo)
            self.add_score((POWER_SCORE if power else DOT_SCORE) * self.multiplier)
            self.add_gauge(1.0)
            self.emit('dot', pos=tile, combo=self.combo)
            if self.multiplier > old:
                self.emit('fever' if self.multiplier == MAX_MULTIPLIER else 'combo_up',
                          pos=tile, multiplier=self.multiplier)
            if power:
                self.start_power()
                self.emit('power', pos=tile)
            if self.eaten in FRUIT_AT_DOTS:
                self.fruit_timer = FRUIT_TIME
                self.emit('fruit_appear', pos=maze.FRUIT_TILE)
            if len(self.dots) == LAST_SPURT_DOTS:
                self.emit('last_spurt')
        if tile == maze.FRUIT_TILE and self.fruit_timer > 0:
            self.fruit_timer = 0.0
            name, points = fruit(self.level)
            self.combo_timer = COMBO_WINDOW
            self.add_score(points)
            self.add_gauge(25)
            self.emit('fruit', pos=tile, points=points, kind=name)

    # ---- ゴーストとの関係 ----
    def start_power(self):
        self.power_timer = self.params.fright_time
        self.chain = 0
        for g in self.ghosts:
            g.scare()

    def _end_power(self):
        self.power_timer = 0.0
        self.chain = 0
        for g in self.ghosts:
            g.fright = False
        self.emit('power_end')

    def distance(self, ghost):
        dx, dy = maze.delta(self.pacman.pos, ghost.pos)
        return math.hypot(dx, dy)

    def collide(self):
        for g in self.ghosts:
            if g.mode not in ('hunt', 'leave'):
                g.near = False
                continue
            d = self.distance(g)
            if g.fright:
                if d < HIT_DISTANCE + 0.15:
                    self._eat_ghost(g)
            elif g.stun > 0:
                if d < HIT_DISTANCE + 0.3:      # 重なったまま動き出して即ミス、を防ぐ
                    g.stun = max(g.stun, 0.3)
            elif d < HIT_DISTANCE:
                if self.dash_timer > 0:
                    self._pierce(g)
                else:
                    self._die()
                    return
            else:
                self.near_check(g, d)

    def _eat_ghost(self, g):
        points = GHOST_SCORES[min(self.chain, 3)]
        self.chain += 1
        self.combo_timer = COMBO_WINDOW
        g.mode, g.fright, g.stun, g.path = 'eyes', False, 0.0, []
        self.add_score(points)
        self.add_gauge(15)
        self.emit('ghost', pos=g.pos, points=points, chain=self.chain, role=g.role)
        if self.chain == 4:
            self.add_score(3000)
            self.emit('perfect', pos=g.pos, points=3000)

    def _pierce(self, g):
        g.stun = STUN_TIME
        g.near, g.last_near = False, self.time
        points = 2 * NEAR_MISS_SCORE * self.multiplier
        self.combo_timer = COMBO_WINDOW
        self.add_score(points)
        self.emit('pierce', pos=g.pos, points=points, role=g.role)

    def near_check(self, g, d):
        """すれすれまで近づいてから離れられたら、すれちがいボーナス。"""
        if d < NEAR_DISTANCE:
            g.near = True
        elif g.near and d > NEAR_EXIT:
            g.near = False
            if self.time - g.last_near > 2.0:
                g.last_near = self.time
                points = NEAR_MISS_SCORE * self.multiplier
                self.combo_timer = COMBO_WINDOW
                self.add_score(points)
                self.add_gauge(20)
                self.emit('near', pos=self.pacman.pos, points=points)

    def _die(self):
        self.deaths += 1
        self.state, self.state_timer = 'dying', DYING_TIME
        self.combo = 0
        self.dash_timer = 0.0
        self.emit('die', pos=self.pacman.pos)

    def measure_threat(self):
        """パックマンからの道のりで、ゴーストの近さを測る。"""
        origin = self.pacman.nearest
        if getattr(self, '_origin', None) != origin:
            self._origin = origin
            self.pac_distance = maze.distances(origin)
        near = sorted(self.pac_distance.get(g.tile, FAR) for g in self.ghosts if g.dangerous)
        near += [FAR, FAR]
        self.threat = near[0]
        margin = 1 if self.lives == 1 else 0        # 最後の1機は早めに緊張させる
        self.tense = near[0] <= 5 + margin or (near[0] <= 7 + margin and near[1] <= 8 + margin)
