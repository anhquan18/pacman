import numpy as np
import pytest

import music
import sound
import synth


@pytest.fixture(scope='module')
def songs():
    return {name: music.render(name) for name in music.SONGS}


def test_every_scene_has_its_own_song(songs):
    assert set(songs) == {'title', 'normal', 'tension', 'climax', 'fever', 'power'}
    names = sorted(songs)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            n = min(len(songs[a]), len(songs[b]))
            corr = np.corrcoef(songs[a][:n, 0], songs[b][:n, 0])[0, 1]
            assert abs(corr) < 0.4, (a, b)


def test_songs_are_audible_and_never_clip(songs):
    for name, wave in songs.items():
        assert wave.dtype == np.float32 and wave.shape[1] == 2
        assert 0.3 < np.abs(wave).max() <= 0.98, name
        assert 0.05 < np.sqrt((wave ** 2).mean()) < 0.35, name


def test_loop_seam_is_smooth(songs):
    for name, wave in songs.items():
        inside = np.abs(np.diff(wave[:, 0])).max()
        assert abs(wave[0, 0] - wave[-1, 0]) <= inside, name


def test_normal_and_tension_share_length(songs):
    assert len(songs['normal']) == len(songs['tension'])


def test_exciting_scenes_are_faster():
    bpm = {k: v['bpm'] for k, v in music.SONGS.items()}
    assert bpm['title'] < bpm['normal'] < bpm['fever'] < bpm['power'] < bpm['climax']


def test_melodies_fill_their_bars():
    for name, song in music.SONGS.items():
        for bar in song['lead']:
            assert sum(length for _, length in synth.parse(bar)) == 16, (name, bar)


def test_director_goes_up_at_once_and_comes_down_late():
    d = sound.Director()
    assert d.update('normal', 0.1) == 'normal'
    assert d.update('tension', 0.016) == 'tension'
    assert d.update('normal', 0.5) == 'tension'
    assert d.update('tension', 0.5) == 'tension'
    assert d.update('normal', 1.0) == 'tension'      # 待ち時間は数え直し
    assert d.update('normal', 1.0) == 'normal'
    assert d.update('power', 0.016) == 'power'
    assert d.update(None, 0.016) is None


def test_plays_without_a_sound_device(monkeypatch):
    def broken(*args, **kwargs):
        raise sound.pygame.error('no device')
    monkeypatch.setattr(sound.pygame.mixer, 'init', broken)
    audio = sound.Audio()
    assert not audio.enabled
    audio.play('dot')
    audio.update('power', 0.016)
    audio.cycle_mode()
    assert 0 <= audio.beat < 1


def test_melody_is_not_buried_under_the_bass(songs):
    """小さなスピーカーでも聞こえるよう、低音だけに偏らせない。"""
    for name, wave in songs.items():
        power = np.abs(np.fft.rfft(wave[:, 0])) ** 2
        hz = np.fft.rfftfreq(len(wave), 1.0 / synth.RATE)
        assert power[hz > 200].sum() / power.sum() > 0.3, name
