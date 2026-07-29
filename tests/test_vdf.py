import unittest

from pge.vdf import extract_published_file_id, serialize_workshop_vdf


class VdfTests(unittest.TestCase):
    def test_serializes_and_escapes(self):
        text = serialize_workshop_vdf(
            appid=2994020,
            published_file_id="0",
            content_folder="C:/Pack",
            preview_file="C:/preview.png",
            visibility=2,
            title='Pack "One"',
            description="Line 1\nLine 2",
            change_note="Initial",
            tags=["puck", "reskin"],
        )
        self.assertIn('"appid"    "2994020"', text)
        self.assertIn('Pack \\"One\\"', text)
        self.assertIn("Line 1\\nLine 2", text)

    def test_extracts_id(self):
        self.assertEqual(extract_published_file_id('"publishedfileid" "3254871962"'), "3254871962")
