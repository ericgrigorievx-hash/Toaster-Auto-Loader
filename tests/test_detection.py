import unittest

from pge.detection import detect_resource


class DetectionTests(unittest.TestCase):
    def test_detects_common_assets(self):
        cases = {
            "jersey_home.png": "jersey_torso",
            "shorts_black.png": "jersey_groin",
            "goalie_mask.png": "goalie_mask",
            "goalie_stick.png": "stick_goalie",
            "puck_black.png": "puck",
            "ice_surface.png": "rink_ice",
            "stadium.unity3d": "arena_bundle",
        }
        for filename, expected in cases.items():
            with self.subTest(filename=filename):
                self.assertEqual(detect_resource(filename).type, expected)
