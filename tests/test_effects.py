import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from effects import EffectLevel, Effects
from door_cinematic import DoorCinematic


TICK = 1 / main.LOGIC_FPS


class EffectsTests(unittest.TestCase):
    def test_shake_offsets_fade_back_to_zero(self) -> None:
        effects = Effects()
        effects.shake(1.0, 0.25)
        offsets = []
        for _ in range(30):
            effects.update(TICK)
            offsets.append(effects.shake_offset())
        self.assertTrue(any(offset != (0, 0) for offset in offsets[:10]))
        self.assertTrue(all(abs(x) <= Effects.MAX_SHAKE and abs(y) <= Effects.MAX_SHAKE for x, y in offsets))
        self.assertEqual(offsets[-1], (0, 0))

    def test_hit_stop_freezes_whole_ticks_and_scales_with_the_level(self) -> None:
        for level, frames in ((EffectLevel.FULL, 3), (EffectLevel.REDUCED, 1), (EffectLevel.OFF, 0)):
            effects = Effects(level)
            effects.hit_stop(3)
            frozen = [effects.update(TICK) for _ in range(5)]
            self.assertEqual(frozen, [True] * frames + [False] * (5 - frames))

    def test_disabled_effects_ignore_every_trigger(self) -> None:
        effects = Effects(EffectLevel.OFF)
        effects.shake(1.0, 0.5)
        effects.flash((255, 0, 0), 200, 0.5)
        effects.vignette((255, 0, 0), 200, 0.5)
        effects.burst(10, 10, ((255, 255, 255),))
        effects.set_warning_pulse(True)
        effects.update(TICK)
        self.assertEqual(effects.shake_offset(), (0, 0))
        self.assertEqual(effects.particles, [])
        with patch.object(pico2d, "draw_rectangle") as draw:
            effects.draw_overlay(800, 540)
        draw.assert_not_called()

    def test_particles_expire_and_stay_capped(self) -> None:
        effects = Effects()
        for _ in range(20):
            effects.burst(0, 0, ((255, 255, 255),), count=20, life=0.2)
        self.assertEqual(len(effects.particles), Effects.MAX_PARTICLES)
        for _ in range(15):
            effects.update(TICK)
        self.assertEqual(effects.particles, [])

    def test_levels_cycle_through_full_reduced_and_off(self) -> None:
        self.assertEqual(EffectLevel.next(EffectLevel.FULL), EffectLevel.REDUCED)
        self.assertEqual(EffectLevel.next(EffectLevel.REDUCED), EffectLevel.OFF)
        self.assertEqual(EffectLevel.next(EffectLevel.OFF), EffectLevel.FULL)


class MainEffectsTests(unittest.TestCase):
    def setUp(self) -> None:
        maps = patch.object(main, "STAGES_PATH", Path(__file__).with_name("fixtures"))
        maps.start()
        self.addCleanup(maps.stop)
        self.addCleanup(main.load_stage, 1)
        main.load_stage(2)

    def _press_right(self, frames: int) -> None:
        main.player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_RIGHT)
        for _ in range(frames):
            main.update(TICK)
        main.player.handle_key_event(pico2d.SDL_KEYUP, pico2d.SDLK_RIGHT)

    def test_hit_stop_holds_movement_and_recording_without_dropping_input(self) -> None:
        self._press_right(4)
        x, frames = main.player.x, main.stage.recorder.frame_count
        main.effects.hit_stop(3)
        self._press_right(3)
        self.assertEqual((main.player.x, main.stage.recorder.frame_count), (x, frames))
        self._press_right(1)
        self.assertGreater(main.player.x, x)
        self.assertEqual(main.stage.recorder.frame_count, frames + 1)

    def test_shake_is_applied_to_a_render_copy_of_the_camera(self) -> None:
        camera_position = main.camera.x, main.camera.y
        shaken = main._shaken_view(main.camera, (5, -3))
        self.assertIsNot(shaken, main.camera)
        self.assertEqual((shaken.x, shaken.y), (camera_position[0] + 5, camera_position[1] - 3))
        self.assertEqual((main.camera.x, main.camera.y), camera_position)
        self.assertIs(main._shaken_view(main.camera, (0, 0)), main.camera)

    def test_loading_or_restarting_a_stage_clears_running_effects(self) -> None:
        main.effects.shake(1.0, 1.0)
        main.effects.burst(0, 0, ((255, 255, 255),))
        main.effects.update(TICK)
        main.restart_stage()
        self.assertEqual(main.effects.shake_offset(), (0, 0))
        self.assertEqual(main.effects.particles, [])


    @patch.object(main, "play_awakening_warning")
    def test_echo_warning_pulses_the_edges_and_awakening_jolts_once(self, _) -> None:
        main.load_stage(4)
        main.update(TICK)
        main.finish_recording()
        with patch.object(main, "play_awakening_effects", wraps=main.play_awakening_effects) as awaken:
            pulsing = False
            for _ in range(16 * round(main.LOGIC_FPS)):
                main.update(TICK)
                pulsing |= main.effects._pulse_target == 1.0
                if awaken.called:
                    break
            self.assertTrue(pulsing)
            awaken.assert_called_once()
            self.assertEqual(main.effects._pulse_target, 0.0)
            main.update(TICK)
            self.assertNotEqual(main.effects.shake_offset(), (0, 0))
            for _ in range(10):
                main.update(TICK)
            awaken.assert_called_once()

    def test_stepping_on_spikes_freezes_briefly_and_sprays_sparks(self) -> None:
        main.load_stage(3)
        trap = main.stage.trap
        main.player.move_to(trap.x - 40, trap.y - main.player.SPRITE_FOOT_OFFSET)
        main.player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_RIGHT)
        for _ in range(20):
            main.update(TICK)
            if main.stage.failure_reason is not None:
                break
        self.assertIsNotNone(main.stage.failure_reason)
        self.assertEqual(main.stage.effect_events, [])
        self.assertTrue(main.effects.particles)
        frames_left = main.stage._failure_frames_remaining
        frozen = []
        for _ in range(4):
            main.update(TICK)
            frozen.append(main.stage._failure_frames_remaining == frames_left)
        self.assertEqual(frozen, [True, True, True, False])

    def test_an_echo_on_the_spikes_triggers_a_lighter_hit(self) -> None:
        main.load_stage(3)
        trap = main.stage.trap
        main.update(TICK)
        main.finish_recording()
        clone = main.stage.clone
        clone.move_to(trap.x, trap.y - clone.SPRITE_FOOT_OFFSET)
        with patch.object(main.effects, "hit_stop", wraps=main.effects.hit_stop) as hit_stop:
            main.update(TICK)
        self.assertIsNone(main.stage.clone)
        hit_stop.assert_called_once_with(2)
        self.assertTrue(main.effects.particles)

    def _hold_switch(self) -> None:
        switch_x, switch_y = main.stage_map.position_for_tile(main.stage.switch_position)
        main.player.move_to(switch_x, switch_y - main.player.SPRITE_FOOT_OFFSET)
        main.player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_SPACE)
        for _ in range(10):
            main.update(TICK)
            if main.stage.door_open:
                return
        self.fail("door did not open")

    def test_first_door_opening_pans_to_the_door_and_holds_logic(self) -> None:
        self._hold_switch()
        self.assertTrue(main.door_cinematic.active)
        door = main.stage.door_position
        door_x, door_y = main.stage_map.position_for_tile(door)
        start_distance = abs(main.camera.tracked_x - door_x)
        player_position = main.player.x, main.player.y
        frames = main.stage.recorder.frame_count
        shown, shaken, closest = [], False, start_distance
        ticks = round(DoorCinematic().total_seconds * main.LOGIC_FPS) + 2
        for _ in range(ticks):
            main.update(TICK)
            shown.append(main.stage.door_fraction_overrides.get(door))
            shaken |= main.effects.shake_offset() != (0, 0)
            closest = min(closest, abs(main.camera.tracked_x - door_x))
            if not main.door_cinematic.active:
                break
        self.assertFalse(main.door_cinematic.active)
        self.assertEqual((main.player.x, main.player.y), player_position)
        self.assertEqual(main.stage.recorder.frame_count, frames)
        self.assertEqual(shown[0], 0.0)
        self.assertEqual(shown[-1], 1.0)
        self.assertEqual(shown, sorted(shown))
        self.assertTrue(shaken)
        self.assertGreater(start_distance, 80)
        self.assertLess(closest, 8)

        # The leaf stays open while the real door finishes, and the same door never repeats the beat.
        for _ in range(20):
            main.update(TICK)
            self.assertEqual(main.stage._shown_fraction(door, main.stage._door_motion.open_fraction), 1.0)
        self.assertEqual(main.stage.door_fraction_overrides, {})
        main.player.handle_key_event(pico2d.SDL_KEYUP, pico2d.SDLK_SPACE)
        for _ in range(30):
            main.update(TICK)
        self.assertFalse(main.stage.door_open)
        main.restart_stage()
        self._hold_switch()
        self.assertFalse(main.door_cinematic.active)

    def test_door_cinematic_is_skipped_when_effects_are_off(self) -> None:
        self.addCleanup(setattr, main.effects, "level", main.effects.level)
        main.effects.level = EffectLevel.OFF
        self._hold_switch()
        self.assertFalse(main.door_cinematic.active)
        self.assertEqual(main.stage.door_fraction_overrides, {})

    def test_loading_a_stage_shows_its_doors_again(self) -> None:
        self._hold_switch()
        main.load_stage(2)
        self.assertFalse(main.door_cinematic.active)
        self._hold_switch()
        self.assertTrue(main.door_cinematic.active)

if __name__ == "__main__":
    unittest.main()
