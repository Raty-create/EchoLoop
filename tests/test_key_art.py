import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from key_art import KeyArt


class KeyArtTests(unittest.TestCase):
    def test_key_always_floats_above_the_floor(self) -> None:
        heights = [KeyArt.hover_height(step / 30) for step in range(120)]

        self.assertGreater(min(heights), 0)
        self.assertAlmostEqual(max(heights) - min(heights), 2 * KeyArt.BOB, delta=0.1)

    def test_keys_bob_out_of_step(self) -> None:
        self.assertNotAlmostEqual(KeyArt.hover_height(0.0, 0.0), KeyArt.hover_height(0.0, 0.3))

    def test_turn_never_draws_the_key_edge_on(self) -> None:
        turns = [KeyArt.turn(step / 30) for step in range(int(KeyArt.TURN_SECONDS * 30))]

        self.assertGreaterEqual(min(width for width, _ in turns), KeyArt.MIN_TURN_WIDTH)
        self.assertEqual(KeyArt.turn(0.0), (1.0, False))
        self.assertTrue(KeyArt.turn(KeyArt.TURN_SECONDS / 2)[1])


if __name__ == "__main__":
    unittest.main()
