"""パックマンとゴースト。マス目の上を「今いるマス＋次のマスまでの進み具合」で動く。"""
import map as maze
from astar import astar
from parameter import DIRECTIONS, LEFT, UP


def opposite(d):
    return -d[0], -d[1]


class Mover(object):
    def __init__(self, tile, direction):
        self.tile = tile
        self.dir = direction
        self.progress = 0.0

    @property
    def pos(self):
        return (self.tile[0] + self.dir[0] * self.progress,
                self.tile[1] + self.dir[1] * self.progress)

    @property
    def nearest(self):
        return maze.move(self.tile, self.dir) if self.progress >= 0.5 else self.tile

    def turn_back(self):
        if self.progress > 0:
            self.tile = maze.move(self.tile, self.dir)
            self.progress = 1.0 - self.progress
        self.dir = opposite(self.dir)

    def advance(self, distance, choose):
        """distance マス進む。マスの中心に着くたびに choose() で向きを決める。
        choose が False を返したらそこで止まる。通ったマスを返す。"""
        visited = []
        while distance > 1e-9:
            if self.progress == 0 and not choose():
                break
            step = min(distance, 1.0 - self.progress)
            self.progress += step
            distance -= step
            if self.progress > 1.0 - 1e-9:
                self.tile = maze.move(self.tile, self.dir)
                self.progress = 0.0
                visited.append(self.tile)
        return visited


class Pacman(Mover):
    LATE_TURN = 0.35        # 角を少し過ぎてからの入力も受け付ける幅（マス）

    def __init__(self):
        Mover.__init__(self, maze.PACMAN_START, LEFT)
        self.want = LEFT
        self.moving = False
        self.slide = (0.0, 0.0)     # 曲がった時の見た目のずれ。すぐ 0 に戻る

    def _open(self, direction):
        return maze.move(self.tile, direction) in maze.neighbors(self.tile)

    def _choose(self):
        if self._open(self.want):
            self.dir = self.want
        return self._open(self.dir)

    def step(self, distance):
        self.slide = (self.slide[0] * 0.75, self.slide[1] * 0.75)
        if self.want != self.dir and self.progress > 0:
            if self.want == opposite(self.dir):
                self.turn_back()
            elif self.progress < self.LATE_TURN and self._open(self.want):
                old = self.pos
                self.dir = self.want
                new = self.pos
                self.slide = (old[0] - new[0], old[1] - new[1])
        before = (self.tile, self.progress)
        visited = self.advance(distance, self._choose)
        self.moving = (self.tile, self.progress) != before
        return visited


class Ghost(Mover):
    """mode: house（巣で待つ）/ leave（巣から出る）/ hunt（活動中）/ eyes（目だけで帰る）"""

    def __init__(self, role, home, wait):
        Mover.__init__(self, home, UP)
        self.role = role
        self.mode = 'hunt' if home == maze.HOUSE_EXIT else 'house'
        if self.mode == 'hunt':
            self.dir = LEFT
        self.wait = wait
        self.fright = False
        self.stun = 0.0
        self.path = []
        self.near = False
        self.last_near = -10.0
        self.whim = 0.0
        self.wander = None

    @property
    def dangerous(self):
        return self.mode in ('hunt', 'leave') and not self.fright and self.stun <= 0

    def scare(self):
        if self.mode == 'eyes':
            return
        self.fright = True
        self.near = False
        self.path = []
        if self.mode == 'hunt':
            self.turn_back()

    def step(self, world, dt):
        if self.stun > 0:
            self.stun = max(0.0, self.stun - dt)
            return
        if self.mode == 'house':
            self.wait -= dt
            if self.wait > 0:
                return
            self.mode = 'leave'
        self.whim -= dt
        self.advance(self.speed(world) * dt, lambda: self.decide(world))

    def speed(self, world):
        p = world.params
        if self.mode == 'eyes':
            return p.eyes_speed
        if self.mode == 'leave':
            return p.fright_speed
        rate = p.tunnel_rate if self.tile in maze.TUNNEL else 1.0
        if self.fright:
            return p.fright_speed * rate
        rage = p.rage_bonus if self.role == 'chaser' and world.last_spurt else 0.0
        return (p.ghost_speed + rage) * rate

    # ---- 道を決める ----
    def decide(self, world):
        if self.mode == 'eyes' and self.tile == maze.HOUSE_CENTER:
            self.mode, self.stun = 'leave', 0.5
            return False
        if self.mode == 'leave' and self.tile == maze.HOUSE_EXIT:
            self.mode = 'hunt'

        if self.mode in ('eyes', 'leave'):
            goal = maze.HOUSE_CENTER if self.mode == 'eyes' else maze.HOUSE_EXIT
            self.path = astar(self.tile, goal, lambda t: maze.neighbors(t, ghost=True))
            return self._head_to(self.path[1])

        back = maze.move(self.tile, opposite(self.dir))
        options = [t for t in maze.neighbors(self.tile) if t != back] or [back]
        if self.fright:
            self.path = []
            return self._head_to(max(options, key=lambda t: world.pac_distance.get(t, 0) +
                                     world.rng.uniform(0, 5)))
        if len(options) > 1 and world.rng.random() < world.params.mistake:
            self.path = []
            return self._head_to(world.rng.choice(options))
        self.path = astar(self.tile, self.target(world), maze.neighbors,
                          cost=self.cost(world), banned=back)
        if len(self.path) < 2:
            self.path = []
            return self._head_to(world.rng.choice(options))
        return self._head_to(self.path[1])

    def _head_to(self, tile):
        for d in DIRECTIONS:
            if maze.move(self.tile, d) == tile:
                self.dir = d
                return True
        return False

    def target(self, world):
        pac = world.pacman
        if world.phase == 'scatter' and not (self.role == 'chaser' and world.last_spurt):
            return maze.CORNERS[self.role]
        if self.role == 'ambusher':
            return self._ahead(pac, 5)
        if self.role == 'drifter':
            if self.whim <= 0:              # 数秒ごとに「追う / うろつく」を気分で変える
                self.whim = world.rng.uniform(3.0, 6.0)
                self.wander = world.rng.choice(maze.ALL_TILES) if world.rng.random() < 0.5 else None
            if self.wander and self.wander != self.tile:
                return self.wander
        return pac.tile if pac.tile != self.tile else pac.nearest

    @staticmethod
    def _ahead(pac, steps):
        """パックマンが今の向きで進むと着くマス。角では道なりに曲がる。"""
        tile, direction = pac.tile, pac.dir
        for _ in range(steps):
            options = [d for d in DIRECTIONS
                       if d != opposite(direction) and maze.move(tile, d) in maze.neighbors(tile)]
            if not options:
                break
            if direction not in options:
                direction = options[0]
            tile = maze.move(tile, direction)
        return tile

    def cost(self, world):
        """仲間のいるマスは少し避ける。挟み撃ち役は追跡役の経路を大きく避け、反対側に回る。"""
        crowd = set(g.tile for g in world.ghosts if g is not self and g.mode == 'hunt')
        avoid = set()
        if self.role == 'flanker':
            avoid = set(world.ghosts[0].path[1:-1])
        return lambda t: 1 + (3 if t in crowd else 0) + (9 if t in avoid else 0)
