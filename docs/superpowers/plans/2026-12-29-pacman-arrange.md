# パックマン アレンジ版 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 作りかけのパックマンを、A* ゴースト・攻める要素・場面別の曲を持つゲームとして完成させる。
**Architecture:** ルール（`stage.World`）は pygame に依存せず 1/60 秒固定で進み、出来事を `events` に積む。描画・効果・音はそれを読むだけ。
**Tech Stack:** Python 3.8+, pygame 2.1+, numpy, pytest
**Spec:** docs/superpowers/specs/2026-12-29-pacman-arrange-design.md

## Global Constraints
- 起動は `uv run game_start.py`。ルール側（parameter/map/astar/character/stage）は pygame を import しない。
- 外部素材なし。音の装置なしでも動く。

## Review Focus
- 音の装置が無い → 無音で遊べる
- ハイスコアのファイルが壊れている・書けない → 落ちずに続く
- 処理落ちの後 → 一気に進んで即死しない
- トンネル通過中の反転・ダッシュ → 壁に入らない
- 目だけのゴーストがいる間に次のパワーエサ → 目は巣へ帰り続ける

### Task 1: 迷路と A*
Files: `parameter.py` `map.py` `astar.py` / `tests/test_astar.py`
Produces: `map.neighbors(tile, ghost=False)`, `map.distances(start)`, `map.start_dots()`, `astar.astar(start, goal, neighbors, cost=None, banned=None) -> list`
- [x] 最短長が幅優先探索と一致、トンネルを使う、費用で迂回、到達不能は `[]`
### Task 2: 移動とルール
Files: `character.py` `stage.py` / `tests/test_rules.py`
Produces: `World(seed).step(dt)`, `.turn(dir)`, `.dash()`, `.events`, `.scene()`
- [x] 早押しで曲がる、壁に入らない（乱数操作）、コンボ、連続食い、すれすれ、ダッシュ、残機、クリア、目の帰還、場面の優先順
### Task 3: 音
Files: `synth.py` `music.py` `sound.py` / `tests/test_sound.py`
- [x] 全曲が鳴る・音割れなし・継ぎ目なし・通常と緊張が同じ長さ・下への切替は待つ・装置なしでも動く
### Task 4: 画面とゲーム本体
Files: `effects.py` `view.py` `highscore.py` `game_start.py` / `tests/test_app.py`
- [x] 画面遷移を通しで実行、壊れた記録、処理落ち
### Task 5: 調整と仕上げ
Files: `README.md` `pyproject.toml` `uv.lock`
- [x] 自動操作で難しさを測り調整、描画時間を測る、画面を目で確認、独立レビュー
