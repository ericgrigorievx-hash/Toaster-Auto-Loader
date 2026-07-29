import unittest

from pge.manifest import build_manifest
from pge.models import Project, Resource


class ManifestTests(unittest.TestCase):
    def test_manifest_matches_trl_schema(self):
        project = Project(name="Falcons Pack", unique_id="falcons-pack", version="1.2.0")
        project.resources = [
            Resource(name="Home Jersey", type="jersey_torso", relative_path="textures/home.png"),
            Resource(name="Arena", type="arena_bundle", relative_path="AssetBundles/arena.unity3d"),
        ]
        manifest = build_manifest(project)
        self.assertEqual(manifest["unique-id"], "falcons-pack")
        self.assertEqual(len(manifest["reskins"]), 1)
        self.assertEqual(manifest["reskins"][0]["type"], "jersey_torso")
