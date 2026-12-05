"""EchoLoop application entry point."""

from __future__ import annotations

import copy
import time
from ctypes import byref, c_int
from pathlib import Path

import pico2d
import pico2d.pico2d as pico2d_backend

from background_music import BackgroundMusic, track_for
from camera import Camera
from clue_document import draw_clue_prompt
from effects import Effects
from exit_cinematic import ExitCinematic
from ending_screen import EndingScreen
from entities.clone import CloneState
from entities.player import Player
from hitbox_overlay import draw_hitboxes
from hud import Hud
from pause_menu import PauseMenu
from lab_art import WALL_LANDMARKS
from perspective import PerspectiveRenderer, PerspectiveView
from stage_banner import StageBanner
from stage_lighting import StageLighting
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
ENDING_FADE_SECONDS = 1.2
ENDING = "ending"
TITLE = "title"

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
FOOTSTEP_SOUND_PATH = WARNING_SOUND_PATH.with_name("footstep.wav")
footstep_sound: pico2d.Wav | None = None
# Chunk volume (0-128) on top of the effects volume; steps stay in the background.
FOOTSTEP_VOLUME = 48
stage_map = TileMap.from_file(STAGES_PATH / "test_map.txt", TILE_SIZE, TileMap.LAB_TILESET_PATH)
stage_map.environment_tint = STAGES[1][2]
stage_map.wall_landmarks = WALL_LANDMARKS[1]
stage_map.zone_style = 0
stage_lighting = StageLighting(1, stage_map)
stage: Stage1 | Stage2 = Stage1(stage_map)
stage_number = 1
title_screen: TitleScreen | None = None
ending_screen: EndingScreen | None = None
pause_menu: PauseMenu | None = None
# Effects and music volume in percent, shared by the title and pause settings pages.
effects_volume = 100
music_volume = 100
fade_remaining: float | None = None
fade_target: int | str | None = None
fade_duration = SCENE_FADE_OUT_SECONDS
show_hitboxes = False
perspective_enabled = True
perspective_renderer = PerspectiveRenderer()
effects = Effects()
music = BackgroundMusic()
exit_cinematic = ExitCinematic()
# Whether the player has ever had the whole exit in sight on the current stage.
exit_seen = False


def intersects_solid(bounds: AABB) -> bool:
    """Use the active stage's door state for player collision."""
    if isinstance(stage, Stage4):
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
stage_banner = StageBanner()


def load_stage(number: int) -> None:
    """Load a fresh stage and size the camera to its world."""
    global player, stage, stage_map, stage_lighting, stage_number, title_screen, fade_remaining, fade_target
    global fade_duration, exit_seen
    stage_type, map_name, tint = STAGES[number]
    stage_map = TileMap.from_file(STAGES_PATH / map_name, TILE_SIZE, TileMap.LAB_TILESET_PATH)
    stage_map.environment_tint = tint
    stage_map.wall_landmarks = WALL_LANDMARKS[number]
    stage_map.zone_style = number - 1
    stage_lighting = StageLighting(number, stage_map)
    vision_enabled = stage.vision_enabled
    stage = stage_type(stage_map)
    stage.vision_enabled = vision_enabled
    stage_number = number
    player = spawn_player()
    stage.observe_player(player)
    camera.world_width = stage_map.width * TILE_SIZE
    camera.world_height = stage_map.height * TILE_SIZE
    camera.follow(player.x, player.y)
    if title_screen is not None:
        title_screen.close()
    title_screen = None
    _close_ending()
    close_pause_menu()
    fade_remaining = None
    fade_target = None
    fade_duration = STAGE_FADE_IN_SECONDS
    effects.clear()
    exit_cinematic.reset()
    exit_seen = False
    stage_banner.show(number, tint)
    music.play(track_for(number))


def show_ending() -> None:
    """Replace the cleared final stage with the closing monologue."""
    global ending_screen
    _close_ending()
    stage_banner.hide()
    ending_screen = EndingScreen()
    music.play(track_for(ENDING))


def show_title() -> None:
    """Return from the ending to the title menu."""
    global title_screen
    _close_ending()
    close_pause_menu()
    stage_banner.hide()
    if title_screen is not None:
        title_screen.close()
    title_screen = TitleScreen()
    title_screen.menu.effects_volume = effects_volume
    title_screen.menu.music_volume = music_volume
    title_screen.menu.effects_level = effects.level
    music.play(track_for(TITLE))


def _close_ending() -> None:
    global ending_screen
    if ending_screen is not None:
        ending_screen.close()
    ending_screen = None


def open_pause_menu() -> None:
    """Freeze gameplay behind the pause menu; the background music keeps playing."""
    global pause_menu
    if pause_menu is not None:
        return
    # Release held keys so the player does not keep walking after resuming.
    for key in (*player.pressed_keys, pico2d.SDLK_SPACE):
        player.handle_key_event(pico2d.SDL_KEYUP, key)
    pause_menu = PauseMenu()
    pause_menu.effects_volume = effects_volume
    pause_menu.music_volume = music_volume
    pause_menu.effects_level = effects.level


def close_pause_menu() -> None:
    global pause_menu
    if pause_menu is not None:
        pause_menu.close()
    pause_menu = None


def restart_stage(*, after_failure: bool = False) -> None:
    """Restart the active stage from its first round."""
    global player, stage
    previous = stage
    stage = type(previous)(stage_map)
    stage.vision_enabled = previous.vision_enabled
    player = spawn_player()
    if (after_failure and isinstance(stage, Stage5) and isinstance(previous, Stage5)
            and stage.restore_recording_checkpoint(previous)):
        player.move_to(*stage.recording_start)
    stage.observe_player(player)
    camera.follow(player.x, player.y)
    effects.clear()
    exit_cinematic.reset()


def finish_recording() -> bool:
    """Create an echo from the current recording and restart the round."""
    if stage.is_complete or not isinstance(stage, (Stage2, Stage3, Stage4)):
        return False
    if not stage.finish_recording(player):
        return False
    exit_cinematic.reset()
    player.move_to(*stage.recording_start)
    stage.observe_player(player)
    camera.follow(player.x, player.y)
    return True


def logical_viewport_for_display(display_width: int, display_height: int) -> tuple[int, int]:
    """Return a full-screen logical viewport with a fixed base height."""
    if display_width <= 0 or display_height <= 0:
        raise ValueError("Display dimensions must be positive.")
    return round(VIRTUAL_HEIGHT * display_width / display_height), VIRTUAL_HEIGHT


def begin_stage_fade(number: int | str, seconds: float = SCENE_FADE_OUT_SECONDS) -> None:
    """Fade out the current scene before loading a stage, the ending or the title."""
    global fade_remaining, fade_target, fade_duration
    fade_remaining = seconds
    fade_duration = seconds
    fade_target = number
    if track_for(number) != music.track:
        music.fade_out(seconds)


def handle_events() -> bool:
    """Return whether the application should continue running."""
    global show_hitboxes, perspective_enabled
    for event in pico2d.get_events():
        if event.type == pico2d.SDL_QUIT:
            return False
        if title_screen is not None:
            if fade_remaining is None:
                action = title_screen.menu.handle_event(
                    event, camera.viewport_width, camera.viewport_height
                )
                if action == "play":
                    begin_stage_fade(1)
                elif action == "quit":
                    return False
                elif action == "volume":
                    set_effects_volume(title_screen.menu.effects_volume)
                elif action == "music_volume":
                    set_music_volume(title_screen.menu.music_volume)
                elif action == "effects":
                    effects.level = title_screen.menu.effects_level
            continue
        if pause_menu is not None:
            action = pause_menu.handle_event(event, camera.viewport_width, camera.viewport_height)
            if action == "resume":
                close_pause_menu()
            elif action == "title":
                close_pause_menu()
                begin_stage_fade(TITLE)
            elif action == "quit":
                return False
            elif action == "volume":
                set_effects_volume(pause_menu.effects_volume)
            elif action == "music_volume":
                set_music_volume(pause_menu.music_volume)
            elif action == "effects":
                effects.level = pause_menu.effects_level
            continue
        if event.type not in (pico2d.SDL_KEYDOWN, pico2d.SDL_KEYUP):
            continue
        key_down = event.type == pico2d.SDL_KEYDOWN
        if ending_screen is not None:
            if key_down and fade_remaining is None and event.key in (
                    pico2d.SDLK_SPACE, pico2d.SDLK_RETURN, pico2d.SDLK_KP_ENTER, pico2d.SDLK_ESCAPE):
                ending_screen.skip()
            continue
        if stage.open_document is not None:
            if key_down and event.key in (pico2d.SDLK_f, pico2d.SDLK_ESCAPE):
                stage.open_document = None
            continue
        if fade_remaining is not None:
            continue
        if key_down and event.key == pico2d.SDLK_ESCAPE:
            open_pause_menu()
            continue
        if key_down and event.key in (pico2d.SDLK_c, pico2d.SDLK_b):
            target = stage_number + (1 if event.key == pico2d.SDLK_c else -1)
            if target in STAGES:
                begin_stage_fade(target)
            continue
        if stage.is_complete and stage_number + 1 in STAGES:
            continue
        if key_down:
            if event.key == pico2d.SDLK_f:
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
    global fade_remaining, fade_target, fade_duration
    if title_screen is not None:
        title_screen.update(delta_time)
    if pause_menu is not None:
        # Everything in the stage, including echo timers and the recorder,
        # waits while the menu is open.
        pause_menu.update(delta_time)
        return
    logic_frozen = effects.update(delta_time)
    stage_banner.update(delta_time)

    if fade_remaining is not None:
        if title_screen is None and ending_screen is None and stage.is_complete:
            stage_map.update_exit(True, delta_time)
            _focus_exit(delta_time)
        fade_remaining -= delta_time
        if fade_remaining <= 1e-9:
            if fade_target in (ENDING, TITLE):
                show_ending() if fade_target == ENDING else show_title()
                fade_target = None
                fade_remaining = fade_duration = ENDING_FADE_SECONDS
            elif fade_target is not None:
                load_stage(fade_target)
                fade_remaining = STAGE_FADE_IN_SECONDS
            else:
                fade_remaining = None
        return
    if title_screen is not None:
        return
    if ending_screen is not None:
        ending_screen.update(delta_time)
        if ending_screen.finished:
            begin_stage_fade(TITLE, ENDING_FADE_SECONDS)
        return
    if stage.open_document is not None:
        return
    if exit_cinematic.active:
        focus = exit_cinematic.update(delta_time, stage_map, (player.x, player.y), effects)
        camera.track(*focus, delta_time, look_ahead=False)
        return
    if logic_frozen:
        # Hit-stop skips whole ticks for every actor and the recorder alike,
        # so recordings and replays stay frame-aligned.
        return
    if stage.is_complete:
        stage_map.update_exit(True, delta_time)
        _focus_exit(delta_time)
        _begin_next_stage_when_exit_opens()
        return
    if isinstance(stage, (Stage3, Stage4)) and stage.failure_reason is not None:
        effects.set_warning_pulse(False)
        player.update(delta_time)
        stage.update(player, delta_time)
        if stage.restart_ready:
            restart_stage(after_failure=True)
        else:
            camera.track(player.x, player.y, delta_time, look_ahead=False)
        return

    previous_position = player.x, player.y
    player.update(delta_time)
    if player.footstep:
        play_footstep()
    if isinstance(stage, (Stage2, Stage3, Stage4)):
        stage.record_frame(
            player.pressed_keys,
            player.is_interacting,
            moved=(player.x, player.y) != previous_position,
        )
    stage.update(player, delta_time)
    _play_stage_effects()
    if not stage.is_complete:
        exit_cinematic.observe(stage.exit_unlocked, _exit_focus_point(), exit_seen, effects)
    stage.observe_player(player, delta_time)
    _remember_exit_sight()
    if isinstance(stage, Stage4):
        echoes = tuple(stage.clones)
    elif isinstance(stage, Stage3) and stage.clone is not None:
        echoes = (stage.clone,)
    else:
        echoes = ()
    awakening_clones = echoes if getattr(stage, "failure_reason", None) is None else ()
    if any(clone.clone_state is CloneState.WARNING and clone.remaining_awakening_seconds == 1
           for clone in awakening_clones):
        play_awakening_warning()
    effects.set_warning_pulse(any(clone.clone_state is CloneState.WARNING for clone in awakening_clones))
    # An echo can awaken and catch the player on the same tick; still jolt.
    if any(clone.just_awakened for clone in echoes):
        play_awakening_effects()
    if stage.is_complete:
        _focus_exit(delta_time)
    else:
        camera.track(player.x, player.y, delta_time)
    _begin_next_stage_when_exit_opens()


def _exit_focus_point() -> tuple[float, float]:
    x, y = stage_map.position_for_tile(stage_map.exit_position)
    return x, y + TILE_SIZE * 0.45


def _remember_exit_sight() -> None:
    """Note once the player's sight has covered the whole exit frame."""
    global exit_seen
    if exit_seen:
        return
    if not stage.vision_enabled:
        exit_seen = True
        return
    (left, _, front, back), (_, right, _, _) = stage_map.exit_jambs
    x, y = stage_map.position_for_tile(stage_map.exit_position)
    corners = ((left + 1, front + 1), (right - 1, front + 1), (left + 1, back - 1), (right - 1, back - 1), (x, y))
    exit_seen = all(stage.vision.is_visible(*point) for point in corners)


def _focus_exit(delta_time: float) -> None:
    camera.track(*_exit_focus_point(), delta_time, look_ahead=False)


def _begin_next_stage_when_exit_opens() -> None:
    next_stage = stage_number + 1
    if stage.is_complete and stage_map.exit_animation_finished:
        if next_stage in STAGES:
            begin_stage_fade(next_stage)
        else:
            begin_stage_fade(ENDING, ENDING_FADE_SECONDS)


def set_effects_volume(percent: int) -> None:
    """Set WAV channel volume for current and future sound effects."""
    global effects_volume
    effects_volume = percent
    if pico2d_backend.audio_on:
        volume = round(pico2d_backend.MIX_MAX_VOLUME * percent / 100)
        pico2d_backend.Mix_Volume(-1, volume)


def set_music_volume(percent: int) -> None:
    """Set the background music volume; the playing track follows at once."""
    global music_volume
    music_volume = percent
    music.set_volume(percent)


def play_awakening_warning() -> None:
    """Play the warning tone once when the echo enters its warning state."""
    global warning_sound
    if not pico2d_backend.audio_on:
        return
    if warning_sound is None:
        warning_sound = pico2d.load_wav(str(WARNING_SOUND_PATH))
    warning_sound.play()


def play_footstep() -> None:
    """Play a soft step when the player's walk cycle plants a foot."""
    global footstep_sound
    if not pico2d_backend.audio_on:
        return
    if footstep_sound is None:
        footstep_sound = pico2d.load_wav(str(FOOTSTEP_SOUND_PATH))
        footstep_sound.set_volume(FOOTSTEP_VOLUME)
    footstep_sound.play()


SPIKE_SPARKS = ((255, 238, 196), (255, 170, 92), (214, 64, 58))
ECHO_SPARKS = ((150, 196, 255), (255, 238, 196), (255, 110, 120))


def _play_stage_effects() -> None:
    """Turn the stage's presentation cues from this tick into screen effects."""
    events = stage.effect_events
    if not events:
        return
    for kind, x, y in events:
        if kind == "spike_player":
            effects.hit_stop(3)
            effects.shake(0.55, 0.3)
            effects.flash((255, 60, 60), 56, 0.18)
            effects.burst(x, y, SPIKE_SPARKS, count=18, speed=280)
        elif kind == "spike_echo":
            effects.hit_stop(2)
            effects.shake(0.35, 0.22)
            effects.burst(x, y, ECHO_SPARKS, count=14, speed=230)
        elif kind == "sequence_rejected":
            effects.shake(0.6, 0.4)
            effects.vignette((226, 30, 44), 230, 1.1)
    events.clear()


def logic_paused() -> bool:
    """Return whether a hit-stop or the exit cinematic is holding game logic."""
    return effects.frozen or exit_cinematic.active


def play_awakening_effects() -> None:
    """Short, strong jolt as an echo turns red and starts the hunt."""
    effects.shake(0.8, 0.35)
    effects.flash((255, 46, 58), 46, 0.16)
    effects.vignette((214, 24, 40), 190, 0.9)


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
        effects.draw_particles(view)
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
    elif ending_screen is not None:
        ending_screen.draw(camera.viewport_width, camera.viewport_height)
    else:
        nearby_desk = stage.nearby_desk(player) if fade_remaining is None else None
        clue_position = nearby_desk[0] if nearby_desk is not None else None
        shake = effects.shake_offset()
        projected = (perspective_enabled
                     and perspective_renderer.draw(
                         camera, lambda view: _draw_playfield(view, clue_position),
                         focus=_perspective_focus(),
                         offset=shake,
                     ))
        if not projected:
            _draw_playfield(_shaken_view(camera, shake), clue_position)
        width, height = camera.viewport_width, camera.viewport_height
        effects.draw_overlay(width, camera.playfield_height)
        hud.draw(stage_number, stage, width, height, document_nearby=nearby_desk is not None)
        stage_banner.draw(width, height)
        if stage.open_document is not None:
            hud.draw_document(stage.open_document, width, height)
        if pause_menu is not None:
            draw_pause_menu(width, height)
    if fade_remaining is not None:
        draw_scene_fade(fade_remaining)
    pico2d.update_canvas()


def draw_pause_menu(width: int, height: int) -> None:
    pico2d_backend.SDL_SetRenderDrawBlendMode(pico2d_backend.renderer, pico2d.SDL_BLENDMODE_BLEND)
    try:
        pause_menu.draw(width, height)
    finally:
        pico2d_backend.SDL_SetRenderDrawBlendMode(pico2d_backend.renderer, pico2d.SDL_BLENDMODE_NONE)


def _perspective_focus() -> tuple[float, float]:
    """Keep the player framed, except while the camera visits the opening exit."""
    if exit_cinematic.active:
        return camera.x + camera.viewport_width / 2, camera.y + camera.playfield_height / 2
    return player.x, player.y + player.SPRITE_FOOT_OFFSET


def _shaken_view(view: Camera, offset: tuple[int, int]) -> Camera:
    """Return a render-only copy of the camera moved by the shake offset."""
    if offset == (0, 0):
        return view
    shaken = copy.copy(view)
    shaken.x += offset[0]
    shaken.y += offset[1]
    return shaken


def draw_scene_fade(remaining: float) -> None:
    """Composite black over an outgoing or incoming scene."""
    if fade_target is not None:
        opacity = 1 - remaining / fade_duration
    else:
        opacity = remaining / fade_duration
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


def run() -> None:
    """Run the fixed-step game loop until the window is closed."""
    global title_screen, fade_remaining, fade_target
    logic_step = 1.0 / LOGIC_FPS

    viewport_width, viewport_height = open_fullscreen_canvas()
    camera.set_viewport(viewport_width, viewport_height)
    camera.follow(player.x, player.y)
    title_screen = TitleScreen()
    music.play(track_for(TITLE))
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
        if title_screen is not None:
            title_screen.close()
        title_screen = None
        _close_ending()
        close_pause_menu()
        fade_remaining = None
        fade_target = None
        music.stop()
        hud.close()
        stage_banner.close()
        perspective_renderer.close()
        Player.release_sprite_sheet()
        pico2d.close_canvas()


if __name__ == "__main__":
    run()
