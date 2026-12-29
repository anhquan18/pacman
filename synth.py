"""numpy だけで音を作る小さなシンセサイザー。

曲は輪のように計算する（終わりの余韻は先頭に回り込む）ので、繰り返しても継ぎ目が出ない。
"""
import re

import numpy as np

RATE = 44100
TABLE = 2048
_NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
_NOTE = re.compile(r'([A-G])([#b]?)(\d)$')


def freq(note):
    """'A4' -> 440.0"""
    name, sign, octave = _NOTE.match(note).groups()
    semitone = _NAMES[name] + {'#': 1, 'b': -1, '': 0}[sign]
    return 440.0 * 2 ** ((semitone + 12 * (int(octave) - 4) - 9) / 12.0)


def parse(text):
    """'A4:2 R:4' -> [('A4', 2), ('R', 4)]。長さは16分音符いくつ分か。"""
    return [(n, int(l)) for n, l in (item.split(':') for item in text.split())]


# ---- 波形。倍音の数を音の高さで決め、耳ざわりな折り返し雑音を防ぐ ----
_tables = {}


def _table(kind, harmonics):
    key = (kind, harmonics)
    if key not in _tables:
        n = np.arange(1, harmonics + 1)
        phase = 2 * np.pi * np.arange(TABLE) / TABLE
        if kind == 'sine':
            amp = (n == 1) * 1.0
        elif kind == 'saw':
            amp = 1.0 / n
        elif kind == 'soft':                       # 角を丸めたのこぎり波
            amp = np.exp(-n / 5.0) / n
        elif kind == 'square':
            amp = (n % 2) / n
        elif kind == 'pulse':                      # 幅 25% のパルス波。ゲーム機らしい音
            amp = np.sin(np.pi * n * 0.25) / n
        elif kind == 'triangle':
            amp = (n % 2) * np.where(n % 4 == 1, 1.0, -1.0) / n ** 2
        elif kind == 'bell':
            amp = np.where(np.isin(n, (1, 3, 6)), 1.0 / n, 0)
        wave = (amp[:, None] * np.sin(n[:, None] * phase)).sum(0)
        _tables[key] = (wave / np.abs(wave).max()).astype(np.float32)
    return _tables[key]


def osc(kind, f, seconds, detune=0.0, bend=0.0, vibrato=0.0):
    n = int(seconds * RATE)
    harmonics = max(1, min(64, int(9000 / f)))
    harmonics = 2 ** int(np.log2(harmonics))
    t = np.arange(n) / float(RATE)
    phase = f * 2 ** (detune / 1200.0) * t
    if bend:
        phase = phase + f * bend * t * t / (2 * max(seconds, 1e-6))
    if vibrato:
        phase = phase + vibrato * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.25)
    return _table(kind, harmonics)[(phase * TABLE).astype(np.int64) % TABLE]


def envelope(n, attack, decay, sustain, release):
    """release は音の長さの内側に取る。"""
    env = np.full(n, sustain, np.float32)
    a = min(n, max(1, int(attack * RATE)))
    d = min(n - a, int(decay * RATE))
    env[:a] = np.linspace(0, 1, a)
    if d > 0:
        env[a:a + d] = np.linspace(1, sustain, d)
    r = min(n, max(1, int(release * RATE)))
    env[-r:] *= np.linspace(1, 0, r)
    return env


def stereo(signal, pan=0.0):
    angle = (pan + 1) * np.pi / 4
    return np.stack([signal * np.cos(angle), signal * np.sin(angle)], 1).astype(np.float32)


# ---- 楽器 ----
def lead(f, seconds, kind='pulse'):
    s = osc(kind, f, seconds, vibrato=0.05) * 0.7 + osc(kind, f, seconds, detune=9) * 0.4
    return stereo(s * envelope(len(s), 0.006, 0.12, 0.6, 0.05))


def bell(f, seconds):
    seconds = max(seconds, 0.5)
    s = osc('bell', f, seconds) + 0.3 * osc('sine', f * 2, seconds)
    return stereo(s * np.exp(-np.arange(len(s)) / (0.22 * RATE)) * envelope(len(s), 0.002, 0, 1, 0.05))


def pluck(f, seconds, pan=0.0):
    seconds = max(seconds, 0.22)
    s = osc('soft', f, seconds)
    return stereo(s * np.exp(-np.arange(len(s)) / (0.09 * RATE)) * envelope(len(s), 0.002, 0, 1, 0.03), pan)


def bass(f, seconds):
    s = osc('soft', f, seconds) * 0.8 + osc('sine', f, seconds) * 0.6
    s = s + osc('saw', f, seconds) * 0.35 * np.exp(-np.arange(len(s)) / (0.05 * RATE))
    return stereo(s * envelope(len(s), 0.004, 0.1, 0.75, 0.03) * 0.5)


def pad(f, seconds, bright=False):
    kind = 'saw' if bright else 'soft'
    left = osc(kind, f, seconds, -11) + osc(kind, f, seconds, 4) * 0.8
    right = osc(kind, f, seconds, 10) + osc(kind, f, seconds, -3) * 0.8
    attack = 0.01 if bright else 0.18
    env = envelope(len(left), attack, 0.2, 0.8, min(0.2, seconds / 3))
    return np.stack([left * env, right * env], 1).astype(np.float32) * 0.5


# ---- 打楽器 ----
_rng = np.random.RandomState(7)
_NOISE = _rng.uniform(-1, 1, RATE * 3).astype(np.float32)


def noise(seconds, high=False):
    n = int(seconds * RATE)
    return np.diff(_NOISE[:n + 1]) * 0.7 if high else _NOISE[:n].copy()


def _t(seconds):
    return np.arange(int(seconds * RATE)) / float(RATE)


def kick(deep=False):
    t = _t(0.32)
    low, drop = (38, 60) if deep else (48, 150)
    phase = low * t + drop / 32.0 * (1 - np.exp(-t * 32))
    s = np.sin(2 * np.pi * phase) * np.exp(-t * (9 if deep else 11))
    if not deep:
        s[:200] += _NOISE[:200] * np.linspace(0.35, 0, 200)
    return stereo(s * envelope(len(s), 0.001, 0, 1, 0.05) * 1.3)


def snare():
    t = _t(0.22)
    s = noise(0.22, True) * np.exp(-t * 20) + 0.6 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)
    return stereo(s * envelope(len(s), 0.001, 0, 1, 0.02))


def clap():
    t = _t(0.22)
    s = sum(np.where(t >= d, np.exp(-np.maximum(t - d, 0) * (110 if d < 0.02 else 22)), 0)
            for d in (0.0, 0.01, 0.021))
    return stereo(noise(0.22, True) * s * 0.7)


def hat(opened=False):
    seconds = 0.2 if opened else 0.05
    t = _t(seconds)
    return stereo(noise(seconds, True) * np.exp(-t * (16 if opened else 75)) * 0.6, 0.2)


def crash():
    t = _t(1.4)
    return stereo(noise(1.4, True) * np.exp(-t * 3.2) * 0.55, -0.15)


# ---- まとめ ----
class Mix(object):
    """16分音符の格子に音を置いていく。loop=True なら終わりは先頭につながる。"""

    def __init__(self, bpm, steps, loop=True, tail=0.0):
        self.step = 60.0 / bpm / 4
        self.loop = loop
        self.buf = np.zeros((int(round((steps * self.step + tail) * RATE)), 2), np.float32)

    def add(self, at, signal, gain=1.0):
        start = int(round(at * self.step * RATE))
        n = len(self.buf)
        if self.loop:
            start %= n
            first = min(len(signal), n - start)
            self.buf[start:start + first] += signal[:first] * gain
            if first < len(signal):
                self.buf[:len(signal) - first] += signal[first:first + n] * gain
        elif start < n:
            part = signal[:n - start]
            self.buf[start:start + len(part)] += part * gain

    def echo(self, steps, gain=0.3, repeats=3):
        """左右に交互に返るこだま。"""
        source, shift = self.buf.copy(), int(steps * self.step * RATE)
        for i in range(1, repeats + 1):
            moved = np.roll(source, shift * i, axis=0)
            if not self.loop:
                moved[:shift * i] = 0
            self.buf += (moved[:, ::-1] if i % 2 else moved) * gain ** i

    def duck(self, beats, depth):
        """キックに合わせて伴奏を引っ込め、うねりを出す。"""
        n = int(4 * self.step * RATE)
        curve = 1 - depth * np.exp(-np.arange(n) / (0.09 * RATE))
        curve[:60] = np.linspace(1, curve[60], 60)
        gain = np.ones(len(self.buf), np.float32)
        for at in beats:
            start = int(at * self.step * RATE)
            part = gain[start:start + n]
            np.minimum(part, curve[:len(part)], out=part)
        self.buf *= gain[:, None]


def master(buf, loudness):
    """音量をそろえ、はみ出す山だけをなめらかに抑える。"""
    rms = np.sqrt((buf ** 2).mean()) + 1e-9
    return (np.tanh(buf * (loudness / rms)) * 0.95).astype(np.float32)
