import json
import tempfile
import unittest
from pathlib import Path

from pge.project_service import ProjectService
from pge.validation import validate_project


class ProjectServiceTests(unittest.TestCase):
    def test_import_build_and_export(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            input_file = root / "jersey_home.png"
            input_file.write_bytes(b"fake-png")
            service = ProjectService(str(root / "projects"))
            project = service.new_project("Test Pack")
            service.import_paths(project, [str(input_file)])
            self.assertFalse([i for i in validate_project(project) if i.level == "error"])
            built = service.build(project)
            manifest = json.loads((built / "reskinpack.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["reskins"][0]["type"], "jersey_torso")
            archive = service.export_zip(project)
            self.assertTrue(archive.exists())
