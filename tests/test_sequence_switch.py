import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.sequence_switch import SequenceSwitch


class _Actor:
    def __init__(self) -> None:
        self.button: int | None = None
        self.is_interacting = False

    def overlaps(self, bounds) -> bool:
        return self.button is not None and bounds == BUTTONS[self.button]


BUTTONS = tuple((i * 100.0, i * 100.0 + 40, 0.0, 40.0) for i in range(4))


class SequenceSwitchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.switch = SequenceSwitch(BUTTONS)
        self.actor = _Actor()

    def press(self, button: int) -> None:
        self.actor.button = button
        self.actor.is_interacting = True
        self.switch.update(self.actor)
        self.actor.is_interacting = False
        self.switch.update(self.actor)

    def test_a_lit_button_stays_on_after_release(self) -> None:
        self.press(2)
        self.assertEqual(self.switch.entered, (2,))

    def test_pressing_a_lit_button_again_cancels_it(self) -> None:
        self.press(0)
        self.press(2)
        self.press(1)
        self.press(2)
        self.assertEqual(self.switch.entered, (0, 1))
        self.assertFalse(self.switch.rejected)

    def test_holding_a_lit_button_does_not_cancel_it(self) -> None:
        self.actor.button = 1
        self.actor.is_interacting = True
        for _ in range(10):
            self.switch.update(self.actor)
        self.assertEqual(self.switch.entered, (1,))

    def test_cancelled_input_can_be_entered_again_and_solved(self) -> None:
        self.press(0)
        self.press(2)
        self.press(2)
        for button in (1, 2, 3):
            self.press(button)
        self.assertTrue(self.switch.is_complete)

    def test_a_solved_circuit_stays_locked(self) -> None:
        for button in range(4):
            self.press(button)
        self.press(3)
        self.assertTrue(self.switch.is_complete)

    def test_four_distinct_wrong_inputs_still_reject(self) -> None:
        for button in (1, 0, 2):
            self.press(button)
        self.actor.button = 3
        self.actor.is_interacting = True
        self.assertTrue(self.switch.update(self.actor))
        self.actor.is_interacting = False
        self.assertFalse(self.switch.update(self.actor))
        self.assertEqual(self.switch.entered, ())
        self.assertTrue(self.switch.rejected)


if __name__ == "__main__":
    unittest.main()
