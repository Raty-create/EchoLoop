import sys
import unittest

sys.path.insert(0, "src")

import pico2d

from systems.input_recorder import InputRecorder


class InputRecorderTests(unittest.TestCase):
    def test_records_immutable_frame_snapshots(self) -> None:
        recorder = InputRecorder()
        pressed_keys = {pico2d.SDLK_RIGHT}

        recorder.record_frame(pressed_keys, True)
        pressed_keys.clear()

        self.assertEqual(recorder.frame_count, 1)
        self.assertEqual(recorder.frames[0].pressed_keys, {pico2d.SDLK_RIGHT})
        self.assertTrue(recorder.frames[0].interacting)

    def test_counts_only_movement_frames(self) -> None:
        recorder = InputRecorder()
        recorder.record_frame(set(), False)
        recorder.record_frame({pico2d.SDLK_SPACE}, True)
        recorder.record_frame({pico2d.SDLK_UP}, False)

        self.assertEqual(recorder.movement_frame_count, 1)

    def test_clear_removes_recording(self) -> None:
        recorder = InputRecorder()
        recorder.record_frame({pico2d.SDLK_LEFT}, False)

        recorder.clear()

        self.assertEqual(recorder.frames, ())
        self.assertEqual(recorder.frame_count, 0)


if __name__ == "__main__":
    unittest.main()
