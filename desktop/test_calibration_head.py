import math
import unittest

from calibration_head import demonstration_pose, rotate
from guided_calibration import GuidedCalibration
from motion import Sample


class AnimatedCalibrationTests(unittest.TestCase):
    def test_motion_begins_after_capture_and_holds_the_final_pose(self):
        self.assertEqual(demonstration_pose("capture", "zero", 1), (0, 0))
        self.assertEqual(demonstration_pose("countdown", "right", 2.9), (0, 0))
        self.assertEqual(demonstration_pose("capture", "right", .1), (0, 0))
        self.assertEqual(demonstration_pose("capture", "right", 2), (9, 0))
        self.assertEqual(demonstration_pose("countdown", "down", 0), (9, 0))
        self.assertEqual(demonstration_pose("countdown", "down", 1), (0, 0))
        self.assertEqual(demonstration_pose("capture", "down", 2), (0, 9))

    def test_avatar_moves_towards_screen_right_and_down(self):
        angle = math.radians(9)
        self.assertGreater(rotate((0, 0, 1), angle, 0)[0], 0)
        self.assertLess(rotate((0, 0, 1), 0, angle)[1], 0)

    def test_guided_stillness_accepts_airpods_sample_rate_after_retry(self):
        flow = GuidedCalibration(0, min_still_samples=34)
        flow.fail("Interrupted", restart=True)
        flow.retry(0)
        flow.tick(3)
        for index in range(52):
            now = 6 + index * .04
            flow.collect(Sample(round(now * 1_000_000), (0, 0, 1), (0, 0, 0)), now)
        self.assertEqual((flow.phase, flow.step), ("countdown", "right"))
