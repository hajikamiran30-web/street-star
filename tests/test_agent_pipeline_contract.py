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

    def test_claude_obsidian_skills_and_agents_are_registered(self):
        manifest = json.loads((ROOT / "agents" / "manifest.json").read_text())
        package = manifest["external_skill_packages"][0]
        self.assertEqual(package["version"], "3.0.1")
        self.assertEqual(len(package["skills"]), 15)
        self.assertEqual(len(package["agents"]), 3)
        for name in package["skills"]:
            with self.subTest(skill=name):
                self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file())
        for name in package["agents"]:
            with self.subTest(agent=name):
                self.assertTrue((ROOT / "agents" / f"{name}.md").is_file())

    def test_renderer_has_distinct_shots_and_vertical_master_output(self):
        source = (ROOT / "voxel_render.py").read_text()
        self.assertIn('"target_start"', source)
        self.assertIn('"lens": 58', source)
        self.assertIn('scene.render.resolution_x = 480', source)
        self.assertIn('scene.render.fps = 8', source)
        self.assertIn('minterpolate=fps=24', source)
        self.assertIn('scale=1080:1920', source)

    def test_pipeline_builds_word_level_captions_and_slower_voice(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn('"-s","128"', source)
        self.assertIn('for word, weight in zip(words, weights)', source)
        self.assertIn('FontSize=50', source)
        self.assertIn('Outline=5', source)

    def test_story_bank_matches_egyptian_visual_world(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn("EGYPT_STORIES = [", source)
        self.assertIn("random.choice(EGYPT_STORIES)", source)
        self.assertGreaterEqual(source.count("The Pharaoh's Missing Shadow"), 1)
        self.assertIn("The Door Beneath the Sphinx", source)
        self.assertIn("The Last Lantern of the Nile", source)

    def test_pipeline_can_require_real_3d_without_static_fallback(self):
        source = (ROOT / "free_pipeline.py").read_text()
        compile(source, "free_pipeline.py", "exec")
        self.assertIn('os.getenv("REQUIRE_3D"', source)
        self.assertIn("RENDER_MODE:", source)
        self.assertIn("static image fallback is not permitted", source.lower())


if __name__ == "__main__":
    unittest.main()
