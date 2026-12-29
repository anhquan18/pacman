"""場面ごとの曲。音符はここに書いてあるものがすべてで、起動時に synth で音にする。"""
import numpy as np

import synth

CHORDS = {
    'Am': 'A C E', 'F': 'F A C', 'C': 'C E G', 'G': 'G B D', 'E': 'E G# B', 'Em': 'E G B',
    'D': 'D F# A', 'B': 'B D# F#', 'Dm': 'D F A', 'Bb': 'Bb D F', 'Bm': 'B D F#',
    'A': 'A C# E', 'Fmaj7': 'F A C E', 'Em7': 'E G B D', 'Am7': 'A C E G', 'E7': 'E G# B D',
}

SONGS = {
    # 落ち着いた導入
    'title': dict(
        bpm=96, loudness=0.13,
        chords=['Fmaj7', 'G', 'Em7', 'Am7', 'Fmaj7', 'G', 'C', 'E7'],
        lead=['R:4 C5:4 A4:2 C5:2 E5:4', 'D5:6 B4:2 G4:8', 'R:4 B4:4 G4:2 B4:2 D5:4',
              'C5:6 B4:2 A4:8', 'R:4 A4:2 C5:2 F5:4 E5:4', 'D5:6 E5:2 G5:8',
              'E5:6 D5:2 C5:4 G4:4', 'G#4:4 B4:4 E5:8']),
    # 軽快。ふだんの探索
    'normal': dict(
        bpm=126, loudness=0.14,
        chords=['Am', 'F', 'C', 'G', 'Am', 'F', 'G', 'E'],
        lead=['A4:2 C5:2 E5:3 D5:1 C5:2 A4:2 C5:4', 'A4:2 C5:2 F5:3 E5:1 C5:2 A4:2 A4:4',
              'G4:2 C5:2 E5:3 G5:1 E5:2 D5:2 C5:4', 'B4:2 D5:2 G5:3 F5:1 D5:2 B4:2 D5:4',
              'E5:3 E5:1 C5:2 E5:2 A5:4 G5:2 E5:2', 'F5:3 F5:1 C5:2 F5:2 A5:4 G5:2 F5:2',
              'G5:3 G5:1 D5:2 G5:2 B5:4 A5:2 G5:2', 'G#5:4 E5:2 B4:2 E5:2 G#5:2 B5:4']),
    # 忍び寄る。心音、半音のぶつかり。通常曲と同じテンポ・同じ長さ
    'tension': dict(
        bpm=126, loudness=0.15,
        chords=['Am'] * 8,
        lead=['R:8 A5:2 G#5:2 A5:4', 'R:8 C6:2 B5:2 G#5:4', 'R:8 Bb5:2 A5:2 Bb5:4',
              'R:4 D6:2 C#6:2 Bb5:2 A5:2 F5:4', 'R:8 A5:2 G#5:2 A5:4', 'R:8 C6:2 B5:2 D6:4',
              'F6:2 E6:2 D#6:2 E6:2 F6:2 E6:2 D#6:2 E6:2', 'F6:1 E6:1 F6:1 E6:1 F6:1 E6:1 F6:1 E6:1 G#5:8']),
    # 追い込み。いちばん速い
    'climax': dict(
        bpm=164, loudness=0.18,
        chords=['Em', 'C', 'D', 'B', 'Em', 'C', 'Am', 'B'],
        lead=['E5:2 E5:1 G5:1 F#5:2 E5:2 B4:2 E5:2 G5:4', 'G5:2 G5:1 A5:1 G5:2 E5:2 C5:2 E5:2 G5:4',
              'A5:2 A5:1 B5:1 A5:2 F#5:2 D5:2 F#5:2 A5:4', 'B5:2 A5:2 F#5:2 D#5:2 B4:2 D#5:2 F#5:4',
              'B5:3 G5:1 E5:2 G5:2 B5:4 C6:2 B5:2', 'C6:3 G5:1 E5:2 G5:2 C6:4 B5:2 G5:2',
              'A5:3 E5:1 C5:2 E5:2 A5:4 B5:2 C6:2', 'B5:4 D#6:4 F#5:2 A5:2 B5:4']),
    # コンボ最大。跳ねるリズム
    'fever': dict(
        bpm=138, loudness=0.17,
        chords=['D', 'Bm', 'G', 'A', 'D', 'Bm', 'Em', 'A'],
        lead=['F#5:3 A5:3 D6:2 C#6:3 A5:3 F#5:2', 'D5:3 F#5:3 B5:2 A5:3 F#5:3 D5:2',
              'G5:3 B5:3 D6:2 B5:3 A5:3 G5:2', 'A5:3 C#6:3 E6:2 C#6:3 B5:3 A5:2',
              'D6:3 A5:3 F#5:2 A5:3 D6:3 E6:2', 'F#6:3 D6:3 B5:2 D6:3 B5:3 F#5:2',
              'G5:3 B5:3 E6:2 D6:3 B5:3 G5:2', 'E6:3 C#6:3 A5:2 B5:3 C#6:3 E6:2']),
    # パワーエサ。数秒しか鳴らないので1拍目から全開
    'power': dict(
        bpm=150, loudness=0.21,
        chords=['F', 'C', 'Dm', 'Bb', 'F', 'C', 'Dm', 'Bb'],
        lead=['C5:2 F5:2 A5:4 G5:2 F5:2 G5:2 A5:2', 'G5:6 E5:2 C5:4 E5:2 G5:2',
              'A5:2 F5:2 D5:4 F5:2 A5:2 C6:2 A5:2', 'Bb5:6 A5:2 G5:4 F5:2 G5:2',
              'A5:2 C6:2 F6:4 E6:2 C6:2 A5:2 C6:2', 'G5:2 C6:2 E6:4 D6:2 C6:2 G5:2 C6:2',
              'F6:4 E6:2 D6:2 A5:4 D6:2 E6:2', 'D6:4 C6:2 Bb5:2 G5:2 Bb5:2 C6:4']),
}


def tones(chord, octave):
    """和音の構成音。根音から上へ積む。"""
    result, last = [], 0
    for name in CHORDS[chord].split():
        f = synth.freq(name + str(octave))
        while f < last:
            f *= 2
        result.append(f)
        last = f
    return result


def _parts(name):
    """伴奏（キックで引っ込める側）と、前に出す側（旋律と打楽器）の2つに分ける。"""
    song = SONGS[name]
    steps = 16 * len(song['lead'])
    back, front = synth.Mix(song['bpm'], steps), synth.Mix(song['bpm'], steps)
    s = back.step
    kicks = []

    def drum(at, sound, gain):
        front.add(at, sound, gain)

    hat, open_hat = synth.hat(), synth.hat(True)
    kick, snare, clap = synth.kick(), synth.snare(), synth.clap()

    for bar, chord in enumerate(song['chords']):
        b = bar * 16
        root = tones(chord, 1)[0]
        root = root * 2 if root < 41 else root
        mid = tones(chord, 3)
        high = tones(chord, 4)

        if name == 'title':
            for f in mid:
                back.add(b, synth.pad(f, 16 * s), 0.30)
            back.add(b, synth.bass(root, 7 * s), 0.6)
            back.add(b + 10, synth.bass(root, 5 * s), 0.45)
            order = [0, 1, 2, 3, 2, 1, 2, 1]
            for i, k in enumerate(order):
                back.add(b + i * 2, synth.pluck(high[k % len(high)], 0.3, (-0.5, 0.5)[i % 2]), 0.30)
            drum(b, synth.kick(True), 0.35)
            drum(b + 8, synth.kick(True), 0.3)
            for i in range(2, 16, 4):
                drum(b + i, hat, 0.15)

        elif name == 'normal':
            for at, mult, length in ((0, 1, 2), (3, 1, 2), (6, 2, 1), (8, 1, 2), (11, 2, 2), (14, 1, 2)):
                back.add(b + at, synth.bass(root * mult, length * s), 0.75)
            for i in range(16):
                if i % 4 != 0:
                    back.add(b + i, synth.pluck(high[i % 3], 0.2, (-0.6, 0.6)[i % 2]), 0.22)
            for at in (4, 12):
                for f in mid:
                    back.add(b + at, synth.pluck(f, 0.3), 0.22)
            for at in (0, 6, 8):
                drum(b + at, kick, 0.7)
                kicks.append(b + at)
            for at in (4, 12):
                drum(b + at, snare, 0.55)
            for i in range(0, 16, 2):
                drum(b + i, hat, 0.32 if i % 4 else 0.2)

        elif name == 'tension':
            low = synth.freq('A1')
            shift = 2 ** (1 / 12.0) if bar in (2, 3, 6) else 1.0
            for i, semi in enumerate((0, 0, 0, 1, 0, 0, 3, 2)):
                back.add(b + i * 2, synth.bass(low * shift * 2 ** (semi / 12.0), 1.4 * s), 0.8)
            for at in (0, 8):                       # ドクン、ドクン
                drum(b + at, synth.kick(True), 0.8)
                drum(b + at + 3, synth.kick(True), 0.5)
            swell = 0.10 + 0.05 * (bar % 4)
            for i in range(16):                     # 半音でぶつかる弦のさざめき
                f = synth.freq('E5' if i % 2 else 'F5') * shift
                back.add(b + i, synth.pad(f, 1.0 * s, True) * 1.0, swell)
            for i in range(0, 16, 2):
                drum(b + i, hat, 0.3)
            if bar in (3, 7):
                for f in [synth.freq(n) for n in ('A3', 'C4', 'D#4', 'F#4')]:
                    back.add(b + 12, synth.pad(f, 4 * s, True), 0.35)

        elif name == 'climax':
            for i in range(16):
                back.add(b + i, synth.bass(root * (2 if i % 4 == 2 else 1), 0.9 * s), 0.7)
                back.add(b + i, synth.pluck(high[(i * 2) % 3] * (2 if i % 8 > 3 else 1), 0.2,
                                            (-0.7, 0.7)[i % 2]), 0.22)
            for f in mid:
                back.add(b, synth.pad(f, 6 * s, True), 0.22)
                back.add(b + 6, synth.pad(f, 10 * s, True), 0.22)
            for at in (0, 4, 8, 10, 12):
                drum(b + at, kick, 0.75)
                kicks.append(b + at)
            for at in (4, 12):
                drum(b + at, snare, 0.75)
            for i in range(0, 16, 2):
                drum(b + i, hat, 0.4)
            if bar in (3, 7):
                for i in range(8, 16):
                    drum(b + i, snare, 0.25 + 0.06 * (i - 8))

        elif name == 'fever':
            for at, mult, length in ((0, 1, 2), (3, 2, 1), (6, 1, 1), (7, 2, 1), (10, 1, 2),
                                     (12, 2, 1), (14, 1.4983, 1), (15, 2, 1)):
                back.add(b + at, synth.bass(root * mult, length * s), 0.8)
            for i in range(16):
                back.add(b + i, synth.pluck(high[(0, 1, 2, 1)[i % 4]] * (2 if i % 8 >= 4 else 1), 0.18,
                                            (-0.7, 0.7)[i % 2]), 0.24)
            for at in (2, 5, 10, 13):
                for f in mid:
                    back.add(b + at, synth.pad(f * 2, 1.3 * s, True), 0.18)
            for at in (0, 4, 8, 12):
                drum(b + at, kick, 0.75)
                kicks.append(b + at)
            for at in (4, 12):
                drum(b + at, clap, 0.7)
            for i in range(16):
                drum(b + i, hat, 0.35 if i % 4 == 2 else 0.18)

        elif name == 'power':
            for f in mid + [mid[0] * 2]:
                back.add(b, synth.pad(f, 16 * s, True), 0.30)
            for i in range(16):
                if i % 4:
                    back.add(b + i, synth.bass(root, 0.95 * s), 0.8)
            for i in range(16):
                back.add(b + i, synth.pluck(high[(i * 2) % 3] * 2, 0.2, (-0.8, 0.8)[i % 2]), 0.18)
            for at in (0, 4, 8, 12):
                drum(b + at, kick, 0.95)
                kicks.append(b + at)
                drum(b + at + 2, open_hat, 0.5)
            for at in (4, 12):
                drum(b + at, clap, 0.8)
            if bar in (0, 4):
                drum(b, synth.crash(), 0.7)

    voice = {'title': synth.bell, 'tension': synth.bell, 'fever': synth.bell}.get(name, synth.lead)
    gain = {'title': 0.7, 'normal': 0.75, 'tension': 0.55, 'climax': 0.72, 'fever': 0.8, 'power': 0.8}[name]
    melody = synth.Mix(song['bpm'], steps)
    for bar, text in enumerate(song['lead']):
        at = bar * 16
        for note, length in synth.parse(text):
            if note != 'R':
                f = synth.freq(note)
                melody.add(at, voice(f, length * s * 0.95), gain)
                if name in ('power', 'climax'):     # 1オクターブ下を重ねて厚くする
                    melody.add(at, synth.lead(f / 2, length * s * 0.95, 'soft'), gain * 0.7)
            at += length
    return back, front, melody, kicks


def render(name):
    back, front, melody, kicks = _parts(name)
    if kicks:
        back.duck(kicks, 0.65 if name in ('power', 'fever') else 0.4)
    melody.echo(3, 0.34 if name in ('title', 'tension') else 0.24)
    return synth.master(back.buf + front.buf + melody.buf, SONGS[name]['loudness'])


JINGLES = {
    # (テンポ, 旋律, 音の終わりの和音, 音量)
    'ready': (132, 'C5:2 E5:2 G5:2 C6:2 A5:2 B5:2 C6:4', 'C', 0.16),
    'clear': (150, 'G4:1 C5:1 E5:1 G5:3 E5:2 F5:1 A5:1 C6:1 F6:3 D6:2 E6:8', 'C', 0.18),
    'gameover': (88, 'E5:3 D#5:1 D5:3 C#5:1 C5:2 B4:2 A4:8', 'Am', 0.14),
}


def render_jingle(name):
    bpm, text, chord, loudness = JINGLES[name]
    notes = synth.parse(text)
    total = sum(l for _, l in notes)
    mix = synth.Mix(bpm, total, loop=False, tail=0.5)
    at = 0
    for i, (note, length) in enumerate(notes):
        f = synth.freq(note)
        mix.add(at, synth.lead(f, length * mix.step), 0.5)
        mix.add(at, synth.bass(f / 4, length * mix.step), 0.5)
        if name != 'gameover':
            mix.add(at, synth.snare(), 0.3)
        if i == len(notes) - 1:
            for f in tones(chord, 4):
                mix.add(at, synth.pad(f, length * mix.step, True), 0.3)
            if name == 'clear':
                mix.add(at, synth.crash(), 0.6)
        at += length
    mix.echo(3, 0.25)
    return synth.master(mix.buf, loudness) * np.minimum(
        1, np.linspace(len(mix.buf) / (0.1 * synth.RATE), 0, len(mix.buf)))[:, None].astype(np.float32)
