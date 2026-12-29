"""見た目だけの演出（粒子・輪・得点の文字・大きな告知・揺れ）。ルールには影響しない。"""
import math
import random

MAX_PARTICLES = 350


class Effects(object):
    def __init__(self):
        self.clear()

    def clear(self):
        self.particles = []     # [x, y, vx, vy, 残り, 全体, 色, 大きさ]
        self.rings = []         # [x, y, 残り, 全体, 色, 最大半径]
        self.popups = []        # [x, y, 残り, 全体, 文字, 色, 大きさ]
        self.trail = []         # [x, y, 残り, 全体, 向き]
        self.banner = None      # [文字, 色, 残り, 全体]
        self.shake = 0.0

    def burst(self, x, y, color, count, speed=220, life=0.6, size=5):
        for _ in range(min(count, MAX_PARTICLES - len(self.particles))):
            angle = random.uniform(0, 2 * math.pi)
            v = speed * random.uniform(0.25, 1.0)
            t = life * random.uniform(0.5, 1.0)
            self.particles.append([x, y, math.cos(angle) * v, math.sin(angle) * v, t, t, color, size])

    def ring(self, x, y, color, radius=90, life=0.45):
        self.rings.append([x, y, life, life, color, radius])

    def popup(self, x, y, text, color, size=24, life=0.9):
        self.popups.append([x, y, life, life, text, color, size])

    def announce(self, text, color, life=1.3):
        self.banner = [text, color, life, life]

    def shock(self, amount):
        self.shake = max(self.shake, amount)

    def offset(self):
        if self.shake < 0.5:
            return 0, 0
        return (int(random.uniform(-self.shake, self.shake)),
                int(random.uniform(-self.shake, self.shake)))

    def update(self, dt):
        drag = 0.06 ** dt
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= drag
            p[3] *= drag
            p[4] -= dt
        for r in self.rings:
            r[2] -= dt
        for p in self.popups:
            p[1] -= 38 * dt
            p[2] -= dt
        for t in self.trail:
            t[2] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        self.rings = [r for r in self.rings if r[2] > 0]
        self.popups = [p for p in self.popups if p[2] > 0]
        self.trail = [t for t in self.trail if t[2] > 0]
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        self.shake *= 0.002 ** dt
