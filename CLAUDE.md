# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

EchoLoop is a top-down 2D puzzle-action game in Python + `pico2d` (SDL2). The player records inputs, the recording is replayed by a blue "echo" clone that helps solve the puzzle, and after an awakening timer the clone turns red and hunts the player. Game rules and scope live in `PRD.md`; README and docs are written in Korean, code and docstrings in English.

## 작업 규칙

### 개발 방식
- 점진적으로 개발한다.
- 항상 실행 가능한 상태를 유지한다.

### 커밋
- 작업 단위마다 직접 커밋한다. 메시지는 **한글**
- 한 커밋에는 하나의 논리적 변경만 담는다.
- 테스트가 통과한 상태에서만 커밋한다.
- `git add`는 파일을 명시해서 한다.
- `push`, `reset --hard`, `rebase`, `force push`는 사용자가 요청할 때만 한다.

### 소통
- 사용자에게는 한국어로 답한다. 코드 식별자와 파일명은 영어를 유지한다.

## Commands

No build step, no lint config, no `requirements.txt`. The only dependency is `pico2d` (`pip install pico2d`).

```bash
python src/main.py                                  # run the game (desktop fullscreen, 800×600 logical)
python -m unittest discover -s tests                # full suite (stdlib unittest, ~150 tests, ~20 s)
python -m unittest tests.test_stage2                # one module
python -m unittest tests.test_stage2.Stage2Tests.test_name   # one test
```

Tests run headless (no window is opened). Each test file inserts `src/` into `sys.path` itself, so run from the repo root; new test files must do the same and import modules as top-level names (`import main`, `from stages.stage2 import Stage2`).

`audit.py` is a separate standalone tool that generates `git-audit-report.html` from the repo's git history; it is not part of the game.

In-game debug keys: `C`/`B` next/previous stage, `R` restart stage, `F3` hitbox overlay, `Q` toggle line-of-sight fog, `V` toggle perspective vs flat 2.5D view, `Enter` finish recording (stages 2+).

## Architecture

**`src/main.py` is a module-level-global game loop**, not a class. It holds the current `stage`, `stage_map`, `player`, `camera`, fade state, and the `STAGES` table (stage number → stage class, map file, environment tint). It runs a fixed-timestep loop at `LOGIC_FPS = 60` (from `systems/input_recorder.py`) and calls `handle_events()` → `update(dt)` → `render()`. Stage-specific behaviour in main is dispatched with `isinstance` checks against stage classes, so adding or changing a stage usually means touching `main.py` too. Tests drive `main` directly (e.g. `main.load_stage(n)`, `main.update(...)`), patching `main.STAGES_PATH` to `tests/fixtures/`.

**Stages form an inheritance chain**: `Stage1` (keys, exit, vision) ← `Stage2` (one recording + clone, switch/door) and `Stage3` (awakening clone, traps, failure/auto-restart); `Stage1` ← `Stage4` (multiple clones, sliding walls, per-barrier switch sets via `_barrier_switches` / `_barrier_power`) ← `Stage5` (clue desks, player-only sequence switches, recording checkpoint) ← `Stage6` (linked pressure plates, power router). Subclasses override hooks such as `_update_switches`, `_barrier_power`, `_update_clone`, `_draw_map`, `exit_unlocked`, `can_record`. Common stage interface used by main: `record_frame`, `finish_recording`, `update`, `observe_player`, `draw`, `draw_visibility`, `is_complete`, `failure_reason`, `restart_ready`, `collected_keys`.

**Maps are text files** in `src/stages/*_map.txt` (stage 1 uses `test_map.txt`), parsed by `stages/tile_map.py` (`TileMap`). The tile legend is the class constants at the top of `TileMap` (`#` wall, `P` start, `K` key, `E` exit, `S` switch, `D` door, `M` sliding wall, `B`/`A`/`V`/`X G Y Z` plate variants, `?!%` clue desks, `J` journal desk (one per stage, next to the start), `~` liquid, `O`/`o` equipment, etc.). `TileMap` also owns collision against solids and doors and a large part of the tile rendering. Tests use the small maps in `tests/fixtures/`, not the campaign maps, so editing a campaign map does not change test results; fixture maps must keep the layout the tests assume.

**Record/replay must stay deterministic.** `systems/input_recorder.py` stores one `InputFrame` (pressed keys, interacting, moved) per logic tick; `Recording.awakening_seconds = max(4, 15 − movement_seconds)` and only frames where the player actually moved count. `entities/clone.py` `Clone` subclasses `Player` and replays frames through the same movement code; its states are `CloneState` replay → warning (1 s before awakening, warning sound) → chase → removed. Chasing goes straight at the player and falls back to A* (`systems/chase_navigation.py`) when walls or closed doors block it; the A* path avoids traps, the direct chase does not (so players can lure clones into traps). If a clone awakens while holding a plate, the barriers that plate opened stay open for that round.

**Rendering pipeline** (`main._draw_playfield`): the stage pushes sprites into a `WorldLayer`, which depth-sorts by ground y; then `StageLighting` / `point_light.py` draw lights and shadows, then `PlayerVision` draws line-of-sight fog with explored-area memory. `perspective.py` can project the whole playfield through a pinhole camera (`V` toggles it); everything must draw correctly through both a plain `Camera` and a `PerspectiveView`. The art modules (`lab_art`, `lab_depth`, `zone_art`, `door_art`, `exit_art`, `switch_art`, `wall_lanterns`, `vent_fan`) load sprite sheets from `assets/`; per-stage zone styles are indexed by `stage_number - 1`. The asset generation prompts and art conventions are documented in `docs/lab-art.md`.

**Collision** uses `AABB` from `systems/collision.py`. Player movement takes an `intersects_solid(bounds)` callback supplied by the stage, so door, sliding-wall and plate state decides what is solid.
