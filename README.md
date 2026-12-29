# PAC-MAN ARRANGE EDITION

pygame で作ったパックマンのアレンジ版。ゴーストは4体とも **A\*** で道を決めます。
（もともと A\* の自習用に始めたプロジェクトです。探索の本体は `astar.py`）

![緊張の場面。線はゴーストが A* で選んだ経路](docs/images/paths.png)

| タイトル | 反撃 | フィーバー |
|---|---|---|
| ![](docs/images/title.png) | ![](docs/images/power.png) | ![](docs/images/fever.png) |

## 遊び方

環境は [uv](https://docs.astral.sh/uv/) で作ります。Python 本体もライブラリも uv が用意します。

```
uv run game_start.py
```

初回だけ、自動で `.venv` が作られます。uv が無ければ先に入れてください。

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

| キー | 動作 |
|---|---|
| ←↑↓→ | 移動。早めに押しておくと次の角で曲がる |
| SPACE / SHIFT | ダッシュ。ゲージを半分使い、その間はゴーストをすり抜けて気絶させる |
| A | ゴーストが選んだ A\* の経路を表示 |
| M | 音の切り替え（すべて → 効果音だけ → 無音） |
| P / ESC | 一時停止 |
| F11 | 全画面 |

## 得点のこつ

- **コンボ**: 途切れずにドットを食べると最大5倍。5倍の間はフィーバー
- **連続食い**: パワーエサ1つで 200 → 400 → 800 → 1600。4体すべてで +3000
- **すれすれ**: ゴーストにぎりぎりまで近づいて離れると +100×倍率。ダッシュのゲージも増える
- 1万点と5万点で残機が増える

## ゴースト

| 色 | 性格 | A\* の使い方 |
|---|---|---|
| 赤 | 追跡 | パックマンのいるマスへ最短で向かう。残りわずかになると速くなる |
| 桃 | 先回り | 道なりに5マス先を狙う |
| 水 | 挟み撃ち | 赤の経路に高い費用を付け、別の道から来る |
| 橙 | 気まぐれ | 追うか散歩するかを数秒ごとに変える |

## 曲

曲も効果音も `music.py` の音符から起動時に作ります（音声ファイルなし）。
場面で切り替わります: 探索 / 緊張 / 追い込み / フィーバー / 反撃（パワーエサ）/ タイトル

## 構成

| ファイル | 役割 |
|---|---|
| `game_start.py` | 起動、キー入力、画面の切り替え |
| `stage.py` `character.py` | ルールと動き（描画なしで動く） |
| `map.py` `astar.py` | 迷路と経路探索 |
| `view.py` `effects.py` | 描画と演出 |
| `synth.py` `music.py` `sound.py` | 音作り、曲、曲の切り替え |
| `parameter.py` | 速さ・得点・配色などの調整値 |
| `highscore.py` | 記録（`~/.local/share/pacman-arrange/`） |

テスト: `uv run pytest`

## 資料

- [仕組みの解説](docs/how-it-works.md): A\* の使い方、曲の切り替え、最適化、調整のしかた
- [設計](docs/superpowers/specs/2026-12-29-pacman-arrange-design.md) / [作業計画](docs/superpowers/plans/2026-12-29-pacman-arrange.md)
