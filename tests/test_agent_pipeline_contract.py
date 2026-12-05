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
        self.assertIn("import os", source)
        self.assertIn("primitive_cube_add", source)
        self.assertIn("keyframe_insert", source)
        self.assertIn("bpy.ops.render.render(animation=True)", source)
        self.assertIn('"BLENDER_EEVEE_NEXT"', source)

    def test_external_skill_packages_and_agents_are_registered(self):
        manifest = json.loads((ROOT / "agents" / "manifest.json").read_text())
        packages = manifest["external_skill_packages"]
        self.assertEqual(
            {package["name"] for package in packages},
            {"claude-obsidian", "hyperframes", "claudex-loop", "impeccable",
             "youtube-agent-skill-pack", "iart-ai-motion-craft", "ui-skills-video-catalog",
             "openai-agents-sdk", "generative-media-skills"},
        )
        installed = [p for p in packages if p["installation_mode"] != "catalog reference only"]
        self.assertEqual(sum(len(package.get("skills", [])) for package in installed), 45)
        for package in installed:
            with self.subTest(package=package["name"]):
                for name in package.get("skills", []):
                    if package["name"] == "generative-media-skills":
                        skill_file = ROOT / "skills" / f"generative-media-{name}" / "SKILL.md"
                    else:
                        skill_file = ROOT / "skills" / name / "SKILL.md"
                    self.assertTrue(skill_file.is_file(), name)
        catalog = next(p for p in packages if p["name"] == "ui-skills-video-catalog")
        self.assertEqual(catalog["installation_mode"], "catalog reference only")
        obsidian = next(p for p in packages if p["name"] == "claude-obsidian")
        self.assertEqual(len(obsidian["agents"]), 3)
        for name in obsidian["agents"]:
            with self.subTest(agent=name):
                self.assertTrue((ROOT / "agents" / (name + ".md")).is_file())
    def test_renderer_has_distinct_shots_and_vertical_master_output(self):
        source = (ROOT / "voxel_render.py").read_text()
        self.assertIn('Portrait-safe camera blocking', source)
        self.assertIn("Camera grammar requires 24 distinct shot profiles.", source)
        self.assertIn('shot = shots[select_camera_profile_index(narration, scene_index)]', source)
        self.assertIn('"preview": {"width": 540, "height": 960, "samples": 8', source)
        self.assertIn('"production": {"width": 900, "height": 1600, "samples": 48', source)
        self.assertIn('profile["width"]', source)
        self.assertIn('profile["height"]', source)
        self.assertIn('profile["samples"]', source)
        self.assertIn('scene.render.fps = 30', source)
        self.assertIn('cycle = (args.scene_index // 2) % 6', source)
        self.assertIn('elif cycle == 4', source)
        self.assertIn('elif cycle == 5', source)
        self.assertIn('def animate_walk_cycle', source)
        self.assertIn('arm_pivot', source)
        self.assertIn('leg_pivot', source)
        self.assertIn('torso_pivot', source)
        self.assertIn('head_pivot', source)
        self.assertIn('_eyebrow', source)
        self.assertIn('_mouth', source)
        self.assertIn('math.cos(2.0 * phase)', source)
        self.assertIn('keyframe_insert(data_path="rotation_euler", index=0, frame=frame)', source)
        self.assertIn('for character_name in ("Sami", "Layla")', source)
        self.assertNotIn('minterpolate=fps=', source)
        self.assertIn('scale=1080:1920', source)
        pipeline = (ROOT / "free_pipeline.py").read_text()
        self.assertIn('VIDEO_RENDER_PROFILE', pipeline)
        self.assertIn('quality_profile.json', pipeline)
        self.assertIn('scripts" / "probe-mp4.sh', pipeline)
        self.assertIn('keyframes.jpg', pipeline)
        self.assertIn('master_duration/2', pipeline)
        self.assertIn('master_duration-0.5', pipeline)

    def test_camera_grammar_has_24_unique_motivated_profiles(self):
        source = (ROOT / "voxel_render.py").read_text()
        self.assertIn("Camera grammar requires 24 distinct shot profiles.", source)
        self.assertIn('shot = shots[select_camera_profile_index(narration, scene_index)]', source)
        self.assertIn('"name": "macro_artifact"', source)
        self.assertIn('"name": "three_quarter_orbit"', source)
        self.assertIn('"name": "symmetrical_closing"', source)

    def test_action_led_camera_selection_uses_the_24_profile_library(self):
        import ast
        source = (ROOT / "voxel_render.py").read_text()
        tree = ast.parse(source)
        helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == "select_camera_profile_index")
        namespace = {}
        exec(compile(ast.Module(body=[helper], type_ignores=[]), "voxel_render.py", "exec"), namespace)
        choose = namespace["select_camera_profile_index"]
        self.assertEqual(choose("She whispers to the mirror", 0), 2)
        self.assertEqual(choose("The city appears beneath the temple", 0), 0)
        self.assertEqual(choose("They run to escape the flood", 0), 1)
        self.assertEqual(choose("Sami is alone and forgotten", 0), 9)
        self.assertEqual(choose("A hand finds the scarab key", 0), 6)
        self.assertEqual(choose("A quiet beat with no action words", 23), 23)
        self.assertIn("setup_camera(scene, frame_end, args.scene_index, args.narration)", source)

    def test_blender_scene_rendering_is_bounded_and_parallel(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn("from concurrent.futures import ThreadPoolExecutor", source)
        self.assertIn('os.getenv("VIDEO_RENDER_WORKERS", "4")', source)
        self.assertIn("executor.submit(", source)
        self.assertIn('"--threads", "1"', source)
        self.assertIn("timeout=45 * 60", source)
        self.assertIn("executor.shutdown(wait=True)", source)
        self.assertNotIn("cancel_futures=True", source)

    def test_pipeline_builds_word_level_captions_and_slower_voice(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn('PIPER_MODEL', source)
        self.assertIn('atempo=0.95', source)
        self.assertIn('visual_hold_seconds', source)
        self.assertIn('effective_speech_rate', source)
        self.assertIn('word_timestamps=True', source)
        self.assertIn('def generate_word_cues', source)
        self.assertIn('FontSize=58', source)
        self.assertIn('Outline=6', source)
        self.assertIn('MarginV=60', source)
        self.assertIn("scene_frame_samples", source)
        self.assertIn("select_terms", source)
        self.assertIn("tile=4x6", source)
        self.assertIn("actual_visual_hold", source)
        self.assertIn('f"{duration:.6f}"', source)
        self.assertIn("int(round(args.duration * scene.render.fps))", (ROOT / "voxel_render.py").read_text())
        agent_team = (ROOT / "agent_team.py").read_text()
        self.assertIn('24 visual scene beats form one coherent story', agent_team)
        self.assertIn('24-shot contact sheet', agent_team)
        technical_team = (ROOT / "agent_team.py").read_text()
        self.assertIn('"fps_30": 29.8 <= fps <= 30.2', technical_team)
        self.assertIn('"duration_64_to_70_seconds": 64 <= duration <= 70', technical_team)

    def test_story_bank_matches_egyptian_visual_world(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn("EGYPT_STORIES = [", source)
        self.assertIn("def choose_fallback_story(banned_titles)", source)
        self.assertIn("return random.choice(available or EGYPT_STORIES)", source)
        self.assertGreaterEqual(source.count("The Pharaoh's Last Reflection"), 1)
        self.assertIn("The City Beneath the Sphinx", source)
        self.assertIn('TARGET_SECONDS = 67', source)
        self.assertIn('SCENE_COUNT = 24', source)
        self.assertIn('if len(scene_lines) != SCENE_COUNT', source)
        self.assertIn("The Lantern That Remembered", source)

    def test_fallback_stories_expand_to_24_scenes_without_repeating_narration(self):
        import ast
        source = (ROOT / "free_pipeline.py").read_text()
        tree = ast.parse(source)
        story_node = next(item for item in tree.body if isinstance(item, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == "EGYPT_STORIES"
                                  for target in item.targets))
        stories = ast.literal_eval(story_node.value)
        helper_node = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                           and item.name == "expand_fallback_story")
        namespace = {"SCENE_COUNT": 24}
        exec(compile(ast.Module(body=[helper_node], type_ignores=[]), "free_pipeline.py", "exec"), namespace)
        self.assertEqual(len(stories), 3)
        for story in stories:
            with self.subTest(title=story["title"]):
                expanded = namespace["expand_fallback_story"](story)
                self.assertEqual(len(expanded["scenes"]), 24)
                text = " ".join(expanded["scenes"])
                self.assertEqual(text, " ".join(story["scenes"]))
                self.assertGreaterEqual(len(text.split()), 105)
                self.assertLessEqual(len(text.split()), 155)
                self.assertTrue(text.lower().startswith(
                    "in this town, nobody is allowed to"
                ))

    def test_video_qa_gate_checks_master_and_word_captions(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn("def validate_video(video: Path)", source)
        self.assertIn("master video must be 1080x1920", source)
        self.assertIn("master video must be 30 fps", source)
        self.assertIn("story must contain 105-155 spoken words", source)
        self.assertIn("storyboard must contain exactly {SCENE_COUNT} scene beats", source)
        self.assertIn("duration must be between 64 and 70 seconds", source)
        self.assertIn("one_word_caption_events", source)
        self.assertIn("validate_video(video)", source)
    def test_free_tiktok_workflow_is_manual_dry_run_without_buffer(self):
        workflow = (ROOT / ".github" / "workflows" / "free-tiktok.yml").read_text()
        self.assertIn("workflow_dispatch", workflow)
        self.assertNotIn("schedule:", workflow)
        self.assertIn('DRY_RUN: "1"', workflow)
        self.assertIn('ENABLE_PUBLISH: "0"', workflow)
        self.assertNotIn("BUFFER_API_KEY", workflow)
        self.assertNotIn("BUFFER_ORGANIZATION_ID", workflow)
        self.assertNotIn("BUFFER_TIKTOK_CHANNEL_ID", workflow)

    def test_publishing_requires_explicit_opt_in_and_fallback_avoids_recent_titles(self):
        source = (ROOT / "free_pipeline.py").read_text()
        self.assertIn('def publishing_enabled()', source)
        self.assertIn('os.getenv("ENABLE_PUBLISH"', source)
        self.assertIn('or not publishing_enabled()', source)
        self.assertIn('Publishing requires VIDEO_RENDER_PROFILE=production', source)
        self.assertIn('def choose_fallback_story(banned_titles)', source)
        self.assertIn('story["title"].casefold() not in banned', source)
        workflow = (ROOT / ".github" / "workflows" / "free-tiktok.yml").read_text()
        self.assertNotIn('ENABLE_PUBLISH: "1"', workflow)

    def test_pipeline_can_require_real_3d_without_static_fallback(self):
        source = (ROOT / "free_pipeline.py").read_text()
        compile(source, "free_pipeline.py", "exec")
        self.assertIn('os.getenv("REQUIRE_3D"', source)
        self.assertIn("RENDER_MODE:", source)
        self.assertIn("static image fallback is not permitted", source.lower())


if __name__ == "__main__":
    unittest.main()