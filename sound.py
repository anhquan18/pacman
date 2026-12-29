"""音を鳴らす係。効果音と、場面に合わせた曲の切り替え。"""
import threading

import numpy as np
import pygame

import music
import synth
from synth import RATE

# 右ほど強い。強い方へはすぐ移り、弱い方へは HOLD 秒続いてから戻る
RANK = {'normal': 0, 'tension': 1, 'climax': 2, 'fever': 3, 'power': 4}
HOLD = 1.8
SYNCED = ('normal', 'tension')      # 同時に流しておき、音量だけを入れ替える組
FADE_IN, FADE_OUT = 0.25, 0.5
MODES = ('all', 'effects', 'mute')


class Director(object):
    """場面から曲を決める。音の装置には触らない。"""

    def __init__(self):
        self.current = None
        self._waiting = 0.0

    def update(self, scene, dt):
        if scene == self.current:
            self._waiting = 0.0
        elif scene not in RANK or self.current not in RANK or RANK[scene] > RANK[self.current]:
            self.current, self._waiting = scene, 0.0
        else:
            self._waiting += dt
            hold = 0.3 if self.current == 'power' else HOLD
            if self._waiting >= hold:
                self.current, self._waiting = scene, 0.0
        return self.current


def _env(s, attack=0.003, release=0.03):
    return s * synth.envelope(len(s), attack, 0, 1, release)


def _tone(kind, f, seconds, bend=0.0, fall=0.0):
    s = synth.osc(kind, f, seconds, bend=bend)
    if fall:
        s = s * np.exp(-np.arange(len(s)) / (fall * RATE))
    return _env(s)


def _run(kind, notes, each, gap=None, fall=0.08):
    """音を続けて鳴らす（アルペジオ）。"""
    gap = gap or each
    out = np.zeros(int((gap * (len(notes) - 1) + each) * RATE) + 1, np.float32)
    for i, n in enumerate(notes):
        s = _tone(kind, synth.freq(n), each, fall=fall)
        at = int(i * gap * RATE)
        out[at:at + len(s)] += s
    return out


def _whoosh(seconds, rising):
    n = int(seconds * RATE)
    s = synth.noise(seconds, True)
    shape = np.sin(np.linspace(0, np.pi, n)) ** 2
    sweep = synth.osc('soft', 180 if rising else 620, seconds, bend=4 if rising else -0.75)
    return (s * 0.5 + sweep * 0.5) * shape


def effects():
    """名前 -> (波形, 音量)"""
    fx = {}
    # ドットは2音交互。コンボ倍率が上がるほど音階を上る
    for m, (a, b) in enumerate((('C5', 'E5'), ('D5', 'G5'), ('E5', 'A5'), ('G5', 'C6'), ('A5', 'D6')), 1):
        fx['dot%d0' % m] = (_tone('triangle', synth.freq(a), 0.07, fall=0.03), 0.30)
        fx['dot%d1' % m] = (_tone('triangle', synth.freq(b), 0.07, fall=0.03), 0.30)
    for i in range(1, 5):
        up = 2 ** ((i - 1) * 4 / 12.0)
        hit = _tone('saw', 220 * up, 0.38, bend=3.0, fall=0.16)
        hit[:int(0.2 * RATE)] += synth.kick()[:int(0.2 * RATE), 0]
        fx['ghost%d' % i] = (hit, 0.42)
    fx['perfect'] = (_run('bell', ('C6', 'E6', 'G6', 'C7', 'E7', 'G7'), 0.5, 0.07, 0.2), 0.40)
    fx['power'] = (_run('saw', ('C4', 'G4', 'C5', 'E5', 'G5'), 0.14, 0.035), 0.30)
    fx['power_warn'] = (_tone('square', 880, 0.05, fall=0.03), 0.14)
    fx['combo_up'] = (_run('pulse', ('E5', 'A5', 'C6'), 0.1, 0.05), 0.24)
    fx['fever'] = (_run('saw', ('D5', 'F#5', 'A5', 'D6', 'F#6', 'A6'), 0.2, 0.05, 0.12), 0.32)
    near = _whoosh(0.3, True)
    chime = _run('bell', ('A6', 'E7'), 0.12, 0.05)
    near[:len(chime)] += chime * 0.6
    fx['near'] = (near, 0.42)
    fx['pierce'] = (_tone('saw', 1400, 0.3, bend=-0.9, fall=0.12), 0.32)
    fx['dash'] = (_whoosh(0.4, True), 0.50)
    fx['dash_ready'] = (_run('bell', ('E6', 'B6'), 0.2, 0.07), 0.20)
    fx['fruit_appear'] = (_run('bell', ('G5', 'B5', 'D6'), 0.2, 0.08), 0.24)
    fx['fruit'] = (_run('pulse', ('G5', 'C6', 'E6', 'G6'), 0.12, 0.05), 0.30)
    fx['extra_life'] = (_run('bell', ('C6', 'E6', 'G6', 'E6', 'G6', 'C7'), 0.3, 0.09, 0.15), 0.42)
    fx['last_spurt'] = (_run('saw', ('E5', 'E5', 'B5'), 0.16, 0.1), 0.30)
    fx['menu'] = (_tone('pulse', 660, 0.09, fall=0.05), 0.22)
    t = np.arange(int(1.3 * RATE)) / float(RATE)
    wobble = np.cumsum(620 * np.exp(-1.7 * t) * (1 + 0.28 * np.sin(2 * np.pi * 9 * t))) / RATE
    fx['die'] = (_env(np.sin(2 * np.pi * wobble) * 0.8 + np.sign(np.sin(2 * np.pi * wobble)) * 0.15,
                      release=0.4), 0.42)
    return fx


def to_sound(wave, gain=1.0):
    if wave.ndim == 1:
        wave = np.stack([wave, wave], 1)
    data = (np.clip(wave * gain, -1, 1) * 32767).astype(np.int16)
    return pygame.mixer.Sound(buffer=data.tobytes())


class Audio(object):
    def __init__(self):
        self.director = Director()
        self.mode = 'all'
        self.sounds = {}
        self.tracks = {}
        self.volume = dict.fromkeys(music.SONGS, 0.0)
        self.position = dict.fromkeys(music.SONGS, 0.0)
        self.master = 1.0
        self._dot = 0
        self._quiet = False
        self._closing = False
        self._thread = None
        try:
            pygame.mixer.init(RATE, -16, 2, 512, allowedchanges=0)
        except pygame.error:
            self.enabled = False
            return
        self.enabled = True
        pygame.mixer.set_num_channels(24)
        pygame.mixer.set_reserved(len(music.SONGS) + 1)
        self.channel = {n: pygame.mixer.Channel(i) for i, n in enumerate(sorted(music.SONGS))}
        self.jingle_channel = pygame.mixer.Channel(len(music.SONGS))
        # 曲作りは裏で進め、待たせずにタイトルを出す
        self._thread = threading.Thread(target=self._build)
        self._thread.daemon = True
        self._thread.start()

    def _build(self):
        for name, (wave, gain) in effects().items():
            self.sounds[name] = to_sound(wave, gain)
        jobs = ['title', 'ready', 'normal', 'tension', 'power', 'fever', 'climax', 'clear', 'gameover']
        for name in jobs:
            if self._closing:
                return
            if name in music.JINGLES:
                self.sounds[name] = to_sound(music.render_jingle(name))
            else:
                self.tracks[name] = to_sound(music.render(name))

    def close(self):
        """裏の計算が終わるのを待ってから装置を閉じる（途中で閉じると落ちることがある）。"""
        self._closing = True
        if self._thread:
            self._thread.join()
        if self.enabled:
            pygame.mixer.quit()

    # ---- 効果音 ----
    def play(self, name):
        if not self.enabled or self.mode == 'mute' or name not in self.sounds:
            return
        if name in music.JINGLES:
            if self.mode == 'all':
                self.jingle_channel.play(self.sounds[name])
            return
        self.sounds[name].play()

    def play_dot(self, multiplier):
        self._dot = 1 - self._dot
        self.play('dot%d%d' % (multiplier, self._dot))

    def stop_jingle(self):
        if self.enabled:
            self.jingle_channel.stop()

    def cycle_mode(self):
        self.mode = MODES[(MODES.index(self.mode) + 1) % len(MODES)]
        if self.enabled and self.mode != 'all':
            self.jingle_channel.stop()
        return self.mode

    # ---- 曲 ----
    @property
    def beat(self):
        """今の曲の拍の中の位置（0 が拍の頭）。画面を曲に合わせて光らせるのに使う。"""
        name = self.director.current
        if name not in music.SONGS:
            return 0.0
        return self.position[name] * music.SONGS[name]['bpm'] / 60.0 % 1.0

    def update(self, scene, dt, quiet=False):
        """毎コマ呼ぶ。scene が None なら曲を止める。"""
        current = self.director.update(scene, dt)
        if self.enabled and quiet != self._quiet:
            (self.jingle_channel.pause if quiet else self.jingle_channel.unpause)()
        self._quiet = quiet
        self.master += ((0.35 if quiet else 1.0) - self.master) * min(1.0, dt * 8)
        for name in music.SONGS:
            want = 1.0 if name == current else 0.0
            v = self.volume[name]
            if want and v == 0.0:
                self._start(name)
            rate = dt / (FADE_IN if want else FADE_OUT)
            self.volume[name] = v = min(want, v + rate) if want > v else max(want, v - rate)
            self.position[name] += dt
            if self.enabled and name in self.tracks:
                self.channel[name].set_volume(v * self.master if self.mode == 'all' else 0.0)
        if self.enabled:
            self._stop_silent(current)

    def _start(self, name):
        group = SYNCED if name in SYNCED else (name,)
        if self.enabled and all(self.channel[n].get_busy() for n in group):
            return                                  # 裏で流れ続けている（通常と緊張）
        for n in group:
            self.position[n] = 0.0
            if self.enabled and n in self.tracks:
                self.channel[n].set_volume(0.0)
                self.channel[n].play(self.tracks[n], loops=-1)
                self.channel[n].set_volume(0.0)

    def _stop_silent(self, current):
        for name in music.SONGS:
            channel = self.channel[name]
            if name == current:
                if name in self.tracks and not channel.get_busy():
                    self._start(name)               # 曲がまだ出来ていなかった場合
                continue
            if name in SYNCED and current in SYNCED:
                continue
            if self.volume[name] == 0.0 and channel.get_busy():
                channel.stop()
