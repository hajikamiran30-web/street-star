from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AgentPipelineContractTests(unittest.TestCase):
    def test_manifest_has_ordered_production_stages(self):
        manifest = json.loads((ROOT / "agents" / "manifest.json").read_text())
        stage_ids = [stage["id"] for stage in manifest["stages"]]
        self.assertEqual(
            stage_ids,
            ["story", "storyboard", "scene_assets", "animation", "audio",
             "captions", "edit", "qa", "publish"],
        )
        self.assertTrue(manifest["stages"][-1]["optional"])
        self.assertTrue(manifest["default_policy"]["free_first"])

    def test_every_manifest_skill_exists(self):
        manifest = json.loads((ROOT / "agents" / "manifest.json").read_text())
        for stage in manifest["stages"]:
            skill_file = ROOT / "skills" / stage["skill"] / "SKILL.md"
            with self.subTest(skill=stage["skill"]):
                self.assertTrue(skill_file.is_file())
                self.assertIn("name:", skill_file.read_text())

    def test_blender_renderer_uses_real_geometry_and_animation(self):
        source = (ROOT / "voxel_render.py").read_text()
        compile(source, "voxel_render.py", "exec")
        self.assertIn("import bpy", source)
        self.assertIn("primitive_cube_add", source)
        self.assertIn("keyframe_insert", source)
        self.assertIn("bpy.ops.render.render(animation=True)", source)
        self.assertIn('"BLENDER_EEVEE_NEXT"', source)

    def test_pipeline_can_require_real_3d_without_static_fallback(self):
        source = (ROOT / "free_pipeline.py").read_text()
        compile(source, "free_pipeline.py", "exec")
        self.assertIn('os.getenv("REQUIRE_3D"', source)
        self.assertIn("RENDER_MODE:", source)
        self.assertIn("static image fallback is not permitted", source.lower())


if __name__ == "__main__":
    unittest.main()
