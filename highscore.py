"""上位5つの記録。ファイルが壊れていても書けなくても、ゲームは続ける。"""
import json
import os

KEEP = 5


def default_path():
    base = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    return os.path.join(base, 'pacman-arrange', 'scores.json')


class Scores(object):
    def __init__(self, path=None):
        self.path = path or default_path()
        self.entries = self._load()

    def _load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
            entries = [{'score': int(e['score']), 'level': int(e['level'])} for e in data['scores']]
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
            return []
        entries = [e for e in entries if e['score'] > 0]
        return sorted(entries, key=lambda e: -e['score'])[:KEEP]

    @property
    def best(self):
        return self.entries[0]['score'] if self.entries else 0

    def add(self, score, level):
        """記録して順位（1〜5）を返す。圏外と0点は None。"""
        if score <= 0:
            return None
        entry = {'score': score, 'level': level}
        rank = sum(e['score'] >= score for e in self.entries) + 1
        if rank > KEEP:
            return None
        self.entries.insert(rank - 1, entry)
        del self.entries[KEEP:]
        try:
            folder = os.path.dirname(self.path)
            if not os.path.isdir(folder):
                os.makedirs(folder)
            temporary = self.path + '.tmp'
            with open(temporary, 'w') as f:
                json.dump({'scores': self.entries}, f)
            os.replace(temporary, self.path)
        except OSError:
            pass
        return rank
