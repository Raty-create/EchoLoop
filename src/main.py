"""EchoLoop application entry point."""

from __future__ import annotations

import argparse
import time
from ctypes import byref, c_int
from pathlib import Path

import pico2d
import pico2d.pico2d as pico2d_backend

from camera import Camera
from clue_document import draw_clue_prompt
from entities.clone import CloneState
from entities.player import Player
from hitbox_overlay import draw_hitboxes
from hud import Hud
from lab_art import WALL_LANDMARKS
from perspective import PerspectiveRenderer, PerspectiveView
from stage_lighting import StageLighting
from stages.motion_stage import MotionStage
from stages.stage1 import Stage1
from stages.stage2 import Stage2
from stages.stage3 import Stage3
from stages.stage4 import Stage4
from stages.stage5 import Stage5
from stages.stage6 import Stage6
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.input_recorder import LOGIC_FPS
from title_screen import TitleScreen
from world_layer import WorldLayer


VIRTUAL_WIDTH = 800
VIRTUAL_HEIGHT = 600
TILE_SIZE = 40
SCENE_FADE_OUT_SECONDS = 0.35
STAGE_FADE_IN_SECONDS = 0.40

STAGES_PATH = Path(__file__).parent / "stages"
STAGES = {
    1: (Stage1, "test_map.txt", (255, 236, 202)),
    2: (Stage2, "stage2_map.txt", (225, 200, 243)),
    3: (Stage3, "stage3_map.txt", (189, 240, 248)),
    4: (Stage4, "stage4_map.txt", (242, 238, 181)),
    5: (Stage5, "stage5_map.txt", (255, 218, 186)),
    6: (Stage6, "stage6_map.txt", (204, 212, 253)),
}
WARNING_SOUND_PATH = STAGES_PATH.parents[1] / "assets" / "awakening_warning.wav"
warning_sound: pico2d.Wav | None = None
stage_map = TileMap.from_file(STAGES_PATH / "test_map.txt", TILE_SIZE, TileMap.LAB_TILESET_PATH)
stage_map.environment_tint = STAGES[1][2]
stage_map.wall_landmarks = WALL_LANDMARKS[1]
stage_map.zone_style = 0
stage_lighting = StageLighting(1, stage_map)
stage: Stage1 | Stage2 = Stage1(stage_map)
stage_number = 1
title_screen: TitleScreen | None = None
fade_remaining: float | None = None
fade_target: int | None = None
opening_stage = 1
show_hitboxes = False
perspective_enabled = True
perspective_renderer = PerspectiveRenderer()


def intersects_solid(bounds: AABB) -> bool:
    """Use the active stage's door state for player collision."""
    if isinstance(stage, (Stage4, MotionStage)):
        return stage.intersects_solid(bounds)
    return stage_map.intersects_solid(bounds, getattr(stage, "door_open", False))


def spawn_player() -> Player:
    return Player(
        *stage_map.player_start_position(),
        stage_map.width * TILE_SIZE,
        stage_map.height * TILE_SIZE,
        intersects_solid,
    )


player = spawn_player()
stage.observe_player(player)
camera = Camera(
    VIRTUAL_WIDTH,
    VIRTUAL_HEIGHT,
    stage_map.width * TILE_SIZE,
    stage_map.height * TILE_SIZE,
    top_inset=Hud.HEIGHT,
)
camera.follow(player.x, player.y)
hud = Hud()


def load_stage(number: int) -> None:
    """Load a fresh stage and size the camera to its world."""
    global player, stage, stage_map, stage_lighting, stage_number, title_screen, fade_remaining, fade_target
    vision_enabled = stage.vision_enabled
    if number <= 0:
        prototype = 1 if number == 0 else 3
        stage = MotionStage.from_file(STAGES_PATH / f"motion{prototype}.json",
                                      TILE_SIZE, prototype - 1, STAGES[prototype][2])
        stage_map = stage.tile_map
    else:
        stage_type, map_name, tint = STAGES[number]
        stage_map = TileMap.from_file(STAGES_PATH / map_name, TILE_SIZE, TileMap.LAB_TILESET_PATH)
        stage_map.environment_tint = tint
        stage_map.wall_landmarks = WALL_LANDMARKS[number]
        stage_map.zone_style = number - 1
        stage = stage_type(stage_map)
    stage_lighting = StageLighting(stage_map.zone_style + 1, stage_map)
    stage.vision_enabled = vision_enabled
    stage_number = number
    player = spawn_player()
    stage.observe_player(player)
    camera.world_width = stage_map.width * TILE_SIZE
    camera.world_height = stage_map.height * TILE_SIZE
    camera.follow(player.x, player.y)
    title_screen = None
    fade_remaining = None
    fade_target = None


def restart_stage(*, after_failure: bool = False) -> None:
    """Restart the active stage from its first round."""
    global player, stage, stage_map, stage_lighting
    previous = stage
    stage = previous.fresh() if isinstance(previous, MotionStage) else type(previous)(stage_map)
    if isinstance(previous, MotionStage):
        stage_map = stage.tile_map
        stage_lighting = StageLighting(stage_map.zone_style + 1, stage_map)
    stage.vision_enabled = previous.vision_enabled
    player = spawn_player()
    if (after_failure and isinstance(stage, Stage5) and isinstance(previous, Stage5)
            and stage.restore_recording_checkpoint(previous)):
        player.move_to(*stage.recording_start)
    stage.observe_player(player)
    camera.follow(player.x, player.y)


def sync_floor() -> None:
    global stage_map, stage_lighting
    stage_map = stage.tile_map
    stage_lighting = StageLighting(stage_map.zone_style + 1, stage_map)
    camera.world_width = stage_map.width * TILE_SIZE
    camera.world_height = stage_map.height * TILE_SIZE
    stage.observe_player(player)
    camera.follow(player.x, player.y)


def finish_recording() -> bool:
    """Create an echo from the current recording and restart the round."""
    if stage.is_complete or not isinstance(stage, (Stage2, Stage3, Stage4)):
        return False
    if not stage.finish_recording(player):
        return False
    player.move_to(*stage.recording_start)
    stage.observe_player(player)
    camera.follow(player.x, player.y)
    return True


def logical_viewport_for_display(display_width: int, display_height: int) -> tuple[int, int]:
    """Return a full-screen logical viewport with a fixed base height."""
    if display_width <= 0 or display_height <= 0:
        raise ValueError("Display dimensions must be positive.")
    return round(VIRTUAL_HEIGHT * display_width / display_height), VIRTUAL_HEIGHT


def begin_stage_fade(number: int) -> None:
    """Fade out the current scene before loading the requested stage."""
    global fade_remaining, fade_target
    fade_remaining = SCENE_FADE_OUT_SECONDS
    fade_target = number


def handle_events() -> bool:
    """Return whether the application should continue running."""
    global show_hitboxes, perspective_enabled
    for event in pico2d.get_events():
        if event.type == pico2d.SDL_QUIT:
            return False
        if event.type not in (pico2d.SDL_KEYDOWN, pico2d.SDL_KEYUP):
            continue
        key_down = event.type == pico2d.SDL_KEYDOWN
        if isinstance(stage, Stage5) and stage.open_document is not None:
            if key_down and event.key in (pico2d.SDLK_f, pico2d.SDLK_ESCAPE):
                stage.open_document = None
            continue
        if key_down and event.key == pico2d.SDLK_ESCAPE:
            return False
        if fade_remaining is not None:
            continue
        if title_screen is not None:
            if key_down and event.key in (pico2d.SDLK_RETURN, pico2d.SDLK_KP_ENTER):
                begin_stage_fade(opening_stage)
            continue
        if key_down and event.key in (pico2d.SDLK_c, pico2d.SDLK_b):
            target = stage_number + (1 if event.key == pico2d.SDLK_c else -1)
            if stage_number > 0 and target in STAGES:
                begin_stage_fade(target)
            continue
        if stage.is_complete and stage_number > 0 and stage_number + 1 in STAGES:
            continue
        if key_down:
            if event.key == pico2d.SDLK_SPACE and isinstance(stage, MotionStage):
                if not player.is_interacting:
                    stage.interact(player)
            elif event.key == pico2d.SDLK_f and isinstance(stage, MotionStage):
                if stage.use_portal(player):
                    sync_floor()
            elif event.key == pico2d.SDLK_f and isinstance(stage, Stage5):
                desk = stage.nearby_desk(player)
                if desk is not None:
                    _, stage.open_document = desk
                    for key in (*player.pressed_keys, pico2d.SDLK_SPACE):
                        player.handle_key_event(pico2d.SDL_KEYUP, key)
            elif event.key == pico2d.SDLK_F3:
                show_hitboxes = not show_hitboxes
            elif event.key == pico2d.SDLK_v:
                perspective_enabled = not perspective_enabled
            elif event.key == pico2d.SDLK_q:
                stage.vision_enabled = not stage.vision_enabled
                stage.observe_player(player)
            elif event.key == pico2d.SDLK_r:
                restart_stage()
            elif event.key in (pico2d.SDLK_RETURN, pico2d.SDLK_KP_ENTER):
                finish_recording()
        player.handle_key_event(event.type, event.key)
    return True


def update(delta_time: float) -> None:
    """Advance game logic by one fixed timestep."""
    global fade_remaining
    if title_screen is not None:
        title_screen.update(delta_time)

    if fade_remaining is not None:
        if title_screen is None and stage.is_complete:
            stage_map.update_exit(True, delta_time)
            _focus_exit(delta_time)
        fade_remaining -= delta_time
        if fade_remaining <= 1e-9:
            if fade_target is not None:
                load_stage(fade_target)
                fade_remaining = STAGE_FADE_IN_SECONDS
            else:
                fade_remaining = None
        return
    if title_screen is not None:
        return
    if isinstance(stage, Stage5) and stage.open_document is not None:
        return
    if stage.is_complete:
        stage_map.update_exit(True, delta_time)
        _focus_exit(delta_time)
        _begin_next_stage_when_exit_opens()
        return
    if isinstance(stage, (Stage3, Stage4)) and stage.failure_reason is not None:
        player.update(delta_time)
        stage.update(player, delta_time)
        if stage.restart_ready:
            restart_stage(after_failure=True)
        else:
            camera.track(player.x, player.y, delta_time, look_ahead=False)
        return

    previous_position = player.x, player.y
    player.update(delta_time)
    if isinstance(stage, (Stage2, Stage3, Stage4)):
        stage.record_frame(
            player.pressed_keys,
            player.is_interacting,
            moved=(player.x, player.y) != previous_position,
        )
    stage.update(player, delta_time)
    if isinstance(stage, MotionStage) and stage.restart_ready:
        restart_stage()
        return
    stage.observe_player(player, delta_time)
    if isinstance(stage, Stage4) and stage.failure_reason is None:
        awakening_clones = stage.clones
    elif isinstance(stage, Stage3) and stage.failure_reason is None and stage.clone is not None:
        awakening_clones = (stage.clone,)
    else:
        awakening_clones = ()
    if any(clone.clone_state is CloneState.WARNING and clone.remaining_awakening_seconds == 1
           for clone in awakening_clones):
        play_awakening_warning()
    if stage.is_complete:
        _focus_exit(delta_time)
    else:
        camera.track(player.x, player.y, delta_time)
    _begin_next_stage_when_exit_opens()


def _focus_exit(delta_time: float) -> None:
    x, y = stage_map.position_for_tile(stage_map.exit_position)
    camera.track(x, y + TILE_SIZE * 0.45, delta_time, look_ahead=False)


def _begin_next_stage_when_exit_opens() -> None:
    next_stage = stage_number + 1
    if stage_number > 0 and stage.is_complete and stage_map.exit_animation_finished and next_stage in STAGES:
        begin_stage_fade(next_stage)


def play_awakening_warning() -> None:
    """Play the warning tone once when the echo enters its warning state."""
    global warning_sound
    if not pico2d_backend.audio_on:
        return
    if warning_sound is None:
        warning_sound = pico2d.load_wav(str(WARNING_SOUND_PATH))
    warning_sound.play()


def _draw_playfield(view: Camera, clue_position: tuple[float, float] | None = None) -> None:
    playfield = pico2d.SDL_Rect(0, view.top_inset, view.viewport_width, view.playfield_height)
    pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, playfield)
    try:
        background = (
            stage.vision.FOG_COLOR
            if isinstance(view, PerspectiveView) and stage.vision_enabled else (14, 17, 25)
        )
        pico2d.draw_rectangle(0, 0, view.viewport_width, view.playfield_height,
                              *background, filled=True)
        if isinstance(view, PerspectiveView):
            pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, view.world_clip())
        layer = WorldLayer()
        stage.draw(view, layer)
        layer.actor(player, view)
        stage_lighting.draw_point_lights(view, layer)
        layer.draw()
        active_switches = ()
        if isinstance(stage, Stage4):
            active_switches = stage.active_switches
        elif isinstance(stage, (Stage2, Stage3)) and stage.switch_active:
            active_switches = (stage.switch_position,)
        stage_lighting.draw(view, collected_keys=stage.collected_keys, active_switches=active_switches)
        stage.draw_visibility(view)
        if show_hitboxes:
            draw_hitboxes(stage, player, view)
        if clue_position is not None:
            projection = view if isinstance(view, PerspectiveView) else None
            draw_clue_prompt(*view.world_to_screen(*clue_position), projection, stage_map.tile_size / 40)
    finally:
        pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, None)


def render() -> None:
    """Draw the current game state."""
    pico2d.clear_canvas()
    if title_screen is not None:
        title_screen.draw(camera.viewport_width, camera.viewport_height)
    else:
        nearby_desk = (stage.nearby_desk(player)
                       if isinstance(stage, Stage5) and fade_remaining is None else None)
        clue_position = nearby_desk[0] if nearby_desk is not None else None
        projected = (perspective_enabled
                     and perspective_renderer.draw(
                         camera, lambda view: _draw_playfield(view, clue_position),
                         focus=(player.x, player.y + player.SPRITE_FOOT_OFFSET),
                     ))
        if not projected:
            _draw_playfield(camera, clue_position)
        width, height = camera.viewport_width, camera.viewport_height
        hud.draw(stage_number, stage, width, height, document_nearby=nearby_desk is not None,
                 motion_hint=stage.control_hint(player) if isinstance(stage, MotionStage) else None)
        if isinstance(stage, Stage5) and stage.open_document is not None:
            hud.draw_document(stage.open_document, width, height)
    if fade_remaining is not None:
        draw_scene_fade(fade_remaining)
    pico2d.update_canvas()


def draw_scene_fade(remaining: float) -> None:
    """Composite black over an outgoing or incoming scene."""
    if fade_target is not None:
        opacity = 1 - remaining / SCENE_FADE_OUT_SECONDS
    else:
        opacity = remaining / STAGE_FADE_IN_SECONDS
    alpha = round(255 * opacity * opacity * (3 - 2 * opacity))
    pico2d_backend.SDL_SetRenderDrawBlendMode(
        pico2d_backend.renderer, pico2d.SDL_BLENDMODE_BLEND
    )
    try:
        pico2d.draw_rectangle(
            0, 0, camera.viewport_width, camera.viewport_height, 0, 0, 0, alpha, filled=True
        )
    finally:
        pico2d_backend.SDL_SetRenderDrawBlendMode(
            pico2d_backend.renderer, pico2d.SDL_BLENDMODE_NONE
        )


def open_fullscreen_canvas() -> tuple[int, int]:
    """Open fullscreen and configure a logical viewport matching its aspect ratio."""
    pico2d.open_canvas(VIRTUAL_WIDTH, VIRTUAL_HEIGHT, sync=False)

    if (
        pico2d.SDL_SetWindowFullscreen(
            pico2d_backend.window, pico2d.SDL_WINDOW_FULLSCREEN_DESKTOP
        )
        != 0
    ):
        raise RuntimeError("Unable to switch to desktop fullscreen mode.")

    display_width = c_int()
    display_height = c_int()
    pico2d.SDL_GetWindowSize(
        pico2d_backend.window, byref(display_width), byref(display_height)
    )
    logical_width, logical_height = logical_viewport_for_display(
        display_width.value, display_height.value
    )
    if (
        pico2d.SDL_RenderSetLogicalSize(
            pico2d_backend.renderer, logical_width, logical_height
        )
        != 0
    ):
        raise RuntimeError("Unable to configure the fullscreen logical resolution.")
    return logical_width, logical_height


def run(start_stage: int = 1) -> None:
    """Run the fixed-step game loop until the window is closed."""
    global title_screen, fade_remaining, fade_target, opening_stage
    opening_stage = start_stage
    logic_step = 1.0 / LOGIC_FPS

    viewport_width, viewport_height = open_fullscreen_canvas()
    camera.set_viewport(viewport_width, viewport_height)
    camera.follow(player.x, player.y)
    title_screen = TitleScreen()
    fade_remaining = None
    fade_target = None
    next_tick = time.perf_counter()
    try:
        while handle_events():
            now = time.perf_counter()
            if now < next_tick:
                time.sleep(next_tick - now)
                continue
            # Keep presentation on the simulation clock. Carry late wakeups
            # into the next deadline instead of drifting or drawing duplicates.
            ticks = 1 + int((now - next_tick) / logic_step)
            next_tick += ticks * logic_step
            for _ in range(min(ticks, int(0.25 * LOGIC_FPS))):
                update(logic_step)
            render()
    finally:
        title_screen = None
        fade_remaining = None
        fade_target = None
        hud.close()
        perspective_renderer.close()
        pico2d.close_canvas()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    prototypes = parser.add_mutually_exclusive_group()
    prototypes.add_argument("--workbench", action="store_true")
    prototypes.add_argument("--cooling", action="store_true")
    args = parser.parse_args()
    run(-1 if args.cooling else 0 if args.workbench else 1)
