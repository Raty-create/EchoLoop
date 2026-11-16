import sys
import unittest

sys.path.insert(0, "src")

import pico2d

from systems.input_recorder import (
    BASE_AWAKENING_SECONDS,
    MIN_AWAKENING_SECONDS,
    InputRecorder,
)


class InputRecorderTests(unittest.TestCase):
    def test_records_immutable_frame_snapshots(self) -> None:
        recorder = InputRecorder()
        pressed_keys = {pico2d.SDLK_RIGHT}

        recorder.record_frame(pressed_keys, True, moved=True)
        pressed_keys.clear()

        self.assertEqual(recorder.frame_count, 1)
        self.assertEqual(recorder.frames[0].pressed_keys, {pico2d.SDLK_RIGHT})
        self.assertTrue(recorder.frames[0].interacting)
        self.assertTrue(recorder.frames[0].moved)

    def test_counts_only_frames_that_actually_moved(self) -> None:
        recorder = InputRecorder()
        recorder.record_frame(set(), False)
        recorder.record_frame({pico2d.SDLK_SPACE}, True)
        recorder.record_frame({pico2d.SDLK_UP}, False)
        recorder.record_frame({pico2d.SDLK_UP}, False, moved=True)

        self.assertEqual(recorder.movement_frame_count, 1)

    def test_finish_returns_recording_and_clears_frames(self) -> None:
        recorder = InputRecorder()
        recorder.record_frame({pico2d.SDLK_LEFT}, True, moved=True)

        recording = recorder.finish()

        self.assertEqual(len(recording.frames), 1)
        self.assertEqual(recorder.frame_count, 0)

    def test_finish_captures_space_changes_without_adding_movement(self) -> None:
        for end_interacting in (False, True):
            with self.subTest(end_interacting=end_interacting):
                recorder = InputRecorder()
                recorder.record_frame({pico2d.SDLK_LEFT}, not end_interacting, moved=True)

                recording = recorder.finish(end_interacting=end_interacting)

                self.assertEqual(len(recording.frames), 2)
                self.assertEqual(recording.frames[-1].interacting, end_interacting)
                self.assertEqual(recording.frames[-1].pressed_keys, frozenset())
                self.assertEqual(recording.movement_frame_count, 1)

    def test_awakening_time_uses_recorded_movement_time(self) -> None:
        recorder = InputRecorder()
        for _ in range(180):
            recorder.record_frame({pico2d.SDLK_RIGHT}, False, moved=True)

        recording = recorder.finish()

        self.assertEqual(recording.movement_frame_count, 180)
        self.assertEqual(recording.movement_seconds, 3.0)
        self.assertEqual(
            recording.awakening_seconds,
            BASE_AWAKENING_SECONDS - 3.0,
        )

    def test_awakening_time_never_drops_below_minimum(self) -> None:
        recorder = InputRecorder()
        for _ in range(720):
            recorder.record_frame({pico2d.SDLK_RIGHT}, False, moved=True)

        recording = recorder.finish()

        self.assertEqual(recording.awakening_seconds, MIN_AWAKENING_SECONDS)

    def test_standing_still_does_not_reduce_awakening_time(self) -> None:
        recorder = InputRecorder()
        for _ in range(600):
            recorder.record_frame(set(), False)

        recording = recorder.finish()

        self.assertEqual(recording.awakening_seconds, BASE_AWAKENING_SECONDS)

    def test_clear_removes_recording(self) -> None:
        recorder = InputRecorder()
        recorder.record_frame({pico2d.SDLK_LEFT}, False, moved=True)

        recorder.clear()

        self.assertEqual(recorder.frames, ())
        self.assertEqual(recorder.frame_count, 0)


if __name__ == "__main__":
    unittest.main()
