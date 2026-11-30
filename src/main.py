"""EchoLoop application entry point."""

from __future__ import annotations

import time
from ctypes import byref, c_int
from pathlib import Path

import pico2d
import pico2d.pico2d as pico2d_backend

from camera import Camera
from entities.player import Player
from hitbox_overlay import draw_hitboxes
from hud import Hud
from perspective import PerspectiveRenderer, PerspectiveView
from stage_guidance import current_objective
from stage_lighting import StageLighting
from surface_geometry import Point, draw_surface
from stages.motion_stage import MotionStage
from systems.collision import AABB
from systems.device_tasks import TaskInput
from systems.motion import LOGIC_FPS
from title_screen import TitleScreen
from world_layer import WorldLayer


VIRTUAL_WIDTH = 800
VIRTUAL_HEIGHT = 600
TILE_SIZE = 40
SCENE_FADE_OUT_SECONDS = 0.35
STAGE_FADE_IN_SECONDS = 0.40
STAGES_PATH = Path(__file__).parent / "stages"
STAGES = {
    1: ("motion1.json", (255, 236, 202)),
    2: ("motion2.json", (225, 200, 243)),
    3: ("motion3.json", (189, 240, 248)),
}


def build_stage(number: int) -> MotionStage:
    map_name, tint = STAGES[number]
    return MotionStage.from_file(STAGES_PATH / map_name, TILE_SIZE, number - 1, tint)


stage_number = 1
stage = build_stage(stage_number)
stage_map = stage.tile_map
floor_lights = {stage.floor: StageLighting(stage_number, stage_map)}
title_screen: TitleScreen | None = None
fade_remaining: float | None = None
fade_target: int | None = None
show_hitboxes = False
perspective_enabled = True
perspective_renderer = PerspectiveRenderer()
_interaction_key_down = False
TASK_KEYS: dict[int, TaskInput] = {
    pico2d.SDLK_LEFT: "left", pico2d.SDLK_RIGHT: "right",
    pico2d.SDLK_UP: "up", pico2d.SDLK_DOWN: "down",
    pico2d.SDLK_SPACE: "confirm",
}


def intersects_solid(bounds: AABB) -> bool:
    return stage.intersects_solid(bounds)


def spawn_player() -> Player:
    return Player(
        *stage_map.player_start_position(),
        stage_map.width * TILE_SIZE,
        stage_map.height * TILE_SIZE,
        intersects_solid,
    )


player = spawn_player()
stage.observe_player(player)
camera = Camera(VIRTUAL_WIDTH, VIRTUAL_HEIGHT, *stage.scene_size, top_inset=Hud.HEIGHT)
camera.follow(*stage.scene_player_position(player))
hud = Hud()


def _replace_stage(new_stage: MotionStage) -> None:
    global stage, player, stage_map
    new_stage.vision_enabled = stage.vision_enabled
    stage = new_stage
    stage_map = stage.tile_map
    floor_lights.clear()
    player = spawn_player()
    sync_floor()


def load_stage(number: int) -> None:
    global stage_number, title_screen, fade_remaining, fade_target
    next_stage = build_stage(number)
    stage_number = number
    _replace_stage(next_stage)
    title_screen = None
    fade_remaining = None
    fade_target = None


def restart_stage() -> None:
    _replace_stage(stage.fresh())


def sync_floor(*, recenter: bool = True, delta_time: float = 0.0) -> None:
    global stage_map
    stage_map = stage.tile_map
    if stage.floor not in floor_lights:
        floor_lights[stage.floor] = StageLighting(stage_number, stage_map)
    camera.world_width, camera.world_height = stage.scene_size
    stage.observe_player(player, delta_time)
    if recenter:
        camera.follow(*stage.scene_camera_position(player))


def logical_viewport_for_display(display_width: int, display_height: int) -> tuple[int, int]:
    if display_width <= 0 or display_height <= 0:
        raise ValueError("Display dimensions must be positive.")
    return round(VIRTUAL_HEIGHT * display_width / display_height), VIRTUAL_HEIGHT


def begin_stage_fade(number: int) -> None:
    global fade_remaining, fade_target
    fade_remaining = SCENE_FADE_OUT_SECONDS
    fade_target = number


def handle_events() -> bool:
    global show_hitboxes, perspective_enabled, _interaction_key_down
    for event in pico2d.get_events():
        if event.type == pico2d.SDL_QUIT:
            return False
        if event.type not in (pico2d.SDL_KEYDOWN, pico2d.SDL_KEYUP):
            continue
        key_down = event.type == pico2d.SDL_KEYDOWN
        key = event.key
        interaction_pressed = False
        if key == pico2d.SDLK_f:
            interaction_pressed = key_down and not _interaction_key_down
            _interaction_key_down = key_down
        if stage.device_work is not None:
            if key_down:
                if key == pico2d.SDLK_ESCAPE:
                    stage.device_work = None
                elif key == pico2d.SDLK_r:
                    restart_stage()
                elif key in TASK_KEYS:
                    stage.do_device_task(TASK_KEYS[key])
            continue
        if key_down and key == pico2d.SDLK_ESCAPE:
            return False
        if fade_remaining is not None:
            continue
        if title_screen is not None:
            if key_down and key in (pico2d.SDLK_RETURN, pico2d.SDLK_KP_ENTER):
                begin_stage_fade(1)
            continue
        if key_down and key in (pico2d.SDLK_c, pico2d.SDLK_b):
            target = stage_number + (1 if key == pico2d.SDLK_c else -1)
            if target in STAGES:
                begin_stage_fade(target)
            continue
        if key_down and key == pico2d.SDLK_r:
            restart_stage()
        elif key_down and key == pico2d.SDLK_F3:
            show_hitboxes = not show_hitboxes
        elif key_down and key == pico2d.SDLK_v:
            perspective_enabled = not perspective_enabled
        elif key_down and key == pico2d.SDLK_q:
            stage.vision_enabled = not stage.vision_enabled
            stage.observe_player(player)
        elif not stage.is_complete:
            if key_down and key in (pico2d.SDLK_RETURN, pico2d.SDLK_KP_ENTER):
                stage.toggle_echo_recording(player)
            elif key_down and key == pico2d.SDLK_BACKSPACE:
                stage.dismiss_echo()
            elif interaction_pressed and not stage.use_portal(player) and stage.interact(player):
                player.clear_input()
            if not stage.on_stairs or not key_down:
                player.handle_key_event(event.type, key)
    return True


def update(delta_time: float) -> None:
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
    if stage.device_work is not None:
        stage.device_work.job.update(delta_time)
        return
    if stage.is_complete:
        stage_map.update_exit(True, delta_time)
        _focus_exit(delta_time)
        return

    was_riding = stage.in_transit
    if not was_riding and not stage.on_stairs:
        previous = player.x, player.y
        player.update(delta_time)
        stage.echo.record(player, previous)
    stage.update(player, delta_time)
    if stage.restart_ready:
        restart_stage()
        return
    if stage_map is not stage.tile_map:
        sync_floor(recenter=not was_riding, delta_time=delta_time)
    else:
        stage.observe_player(player, delta_time)

    if stage.is_complete:
        _focus_exit(delta_time)
        if stage_number + 1 in STAGES:
            begin_stage_fade(stage_number + 1)
    else:
        camera.track(*stage.scene_camera_position(player), delta_time,
                     look_ahead=stage.failure_reason is None
                     and not (was_riding or stage.in_transit or stage.on_stairs))


def _focus_exit(delta_time: float) -> None:
    x, y = stage_map.position_for_tile(stage_map.exit_position)
    origin_x, origin_y = stage.floor_origin(stage.floor)
    camera.track(x + origin_x, y + origin_y + TILE_SIZE * 0.45, delta_time, look_ahead=False)


def _draw_floor(floor: int, view: Camera, *, draw_player: bool) -> None:
    tile_map = stage.floors[floor]
    if (view.x >= tile_map.width * TILE_SIZE or view.y >= tile_map.height * TILE_SIZE
            or view.x + view.viewport_width <= 0 or view.y + view.playfield_height <= 0):
        return
    if floor not in floor_lights:
        floor_lights[floor] = StageLighting(stage_number, tile_map)
    lighting = floor_lights[floor]
    layer = WorldLayer()
    stage.draw_floor(floor, view, layer)
    if draw_player:
        height = stage.player_draw_height(player)
        if height:
            base_x, base_y = view.world_to_screen(player.x, player.y + player.SPRITE_FOOT_OFFSET)
            x, y = view.raised_point(base_x, base_y, height)
            layer.actor(player, view.local_view(x - base_x, y - base_y))
        else:
            layer.actor(player, view)
    lighting.draw_point_lights(view, layer)
    layer.draw()
    lighting.draw(view, collected_keys=stage.keys_on_floor(floor), active_switches=())
    stage.draw_floor_visibility(floor, view)


def _occlude_room(view: Camera, color: tuple[int, int, int], visibility: float) -> None:
    if visibility >= 1.0:
        return
    # The moving platform and rider are drawn afterward.
    pico2d_backend.SDL_SetRenderDrawBlendMode(
        pico2d_backend.renderer, pico2d_backend.SDL_BLENDMODE_BLEND,
    )
    try:
        pico2d.draw_rectangle(0, 0, view.viewport_width, view.playfield_height,
                              *color, round((1 - visibility) * 255), filled=True)
    finally:
        pico2d_backend.SDL_SetRenderDrawBlendMode(
            pico2d_backend.renderer, pico2d_backend.SDL_BLENDMODE_NONE,
        )


def _draw_playfield(view: Camera) -> None:
    playfield = pico2d.SDL_Rect(0, view.top_inset, view.viewport_width, view.playfield_height)
    pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, playfield)
    try:
        background = (stage.vision.FOG_COLOR
                      if isinstance(view, PerspectiveView) and stage.vision_enabled else (14, 17, 25))
        pico2d.draw_rectangle(0, 0, view.viewport_width, view.playfield_height, *background, filled=True)
        if isinstance(view, PerspectiveView):
            pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, view.world_clip())
        floor_view = view
        player_view = view
        show_floor_hitboxes = True
        if stage.shaft is None:
            _draw_floor(stage.floor, view, draw_player=True)
        else:
            in_shaft_view = stage.near_lift_shaft(player)
            floor_view = view.local_view(*stage.floor_origin(stage.floor))
            room = stage.visible_lift_room()
            visibility = 0.0
            show_floor_hitboxes = room is not None and room[0] == stage.floor
            if room is not None:
                floor, visibility = room
                room_view = view.local_view(*stage.floor_origin(floor))
                _draw_floor(floor, room_view, draw_player=not in_shaft_view)
                _occlude_room(view, background, visibility)
            stage.draw_lift_background(view, 1.0 - visibility)
            stage.draw_lift_platform(view, player)
            player_view = floor_view
            if in_shaft_view:
                x, y = stage.scene_player_position(player)
                player_view = view.local_view(x - player.x, y - player.y)
                player.draw(player_view)
        if show_hitboxes:
            draw_hitboxes(stage, player, floor_view, player_view=player_view,
                          include_floor=show_floor_hitboxes)
    finally:
        pico2d_backend.SDL_RenderSetClipRect(pico2d_backend.renderer, None)


def _draw_objective_marker(target: Point, view: Camera) -> None:
    local = view.local_view(*stage.floor_origin(stage.floor))
    x, y = local.world_to_screen(*target)
    if isinstance(local, PerspectiveView):
        x, y = local.project_plane(x, y)
    x, y = round(x), round(y) - 23
    draw_surface(((x - 10, y), (x, y - 7), (x + 10, y), (x, y + 7)), (13, 26, 33))
    draw_surface(((x - 6, y), (x, y - 4), (x + 6, y), (x, y + 4)), hud.CLEAR_COLOR)


def render() -> None:
    pico2d.clear_canvas()
    width, height = camera.viewport_width, camera.viewport_height
    if title_screen is not None:
        title_screen.draw(width, height)
    else:
        x, y = stage.scene_player_position(player)
        view = None
        if perspective_enabled:
            view = perspective_renderer.draw(camera, _draw_playfield, focus=(x, y + player.SPRITE_FOOT_OFFSET))
        if view is None:
            _draw_playfield(camera)
        objective = current_objective(stage_number, stage, player)
        if objective.target is not None and not (stage.is_complete or stage.device_work):
            _draw_objective_marker(objective.target, view or camera)
        stage.draw_control_prompt(player, view or camera)
        hud.draw(stage_number, stage, objective, width, height, final_stage=stage_number == max(STAGES))
        if stage.device_work is not None:
            hud.draw_task(stage.device_work, width, height)
    if fade_remaining is not None:
        draw_scene_fade(fade_remaining)
    elif stage.stairs_fade > 0:
        _draw_black_overlay(stage.stairs_fade)
    pico2d.update_canvas()


def draw_scene_fade(remaining: float) -> None:
    """Composite black over an outgoing or incoming scene."""
    if fade_target is not None:
        opacity = 1 - remaining / SCENE_FADE_OUT_SECONDS
    else:
        opacity = remaining / STAGE_FADE_IN_SECONDS
    _draw_black_overlay(opacity * opacity * (3 - 2 * opacity))


def _draw_black_overlay(opacity: float) -> None:
    alpha = round(255 * opacity)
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
    global title_screen, fade_remaining, fade_target, _interaction_key_down
    _interaction_key_down = False
    logic_step = 1.0 / LOGIC_FPS

    viewport_width, viewport_height = open_fullscreen_canvas()
    camera.set_viewport(viewport_width, viewport_height)
    camera.follow(*stage.scene_player_position(player))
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
    run()
