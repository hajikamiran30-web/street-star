from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import audio_pipeline
import assemble_video
import scene_renderer


ROOT = Path(__file__).resolve().parents[1]


class StoryPipelineContractTests(unittest.TestCase):
    def setUp(self):
        self.story = json.loads((ROOT / "story.json").read_text(encoding="utf-8"))

    def test_example_story_has_105_to_155_german_words_24_scenes_and_complete_scene_contract(self):
        narration = " ".join(scene["narration_text"] for scene in self.story["scenes"])
        self.assertGreaterEqual(len(narration.split()), 105)
        self.assertLessEqual(len(narration.split()), 155)
        audio_pipeline.validate_story(self.story)
        self.assertEqual(len(self.story["scenes"]), 24)
        for scene in self.story["scenes"]:
            self.assertTrue(scene["scene_id"])
            self.assertGreater(scene["duration_sec"], 0)
            self.assertIn(scene["camera_angle"], scene_renderer.CAMERAS)
            self.assertIn(scene["lighting_preset"], scene_renderer.LIGHTS)
            self.assertTrue(scene["visual_elements"])
            self.assertTrue(scene["sfx_cue"])

    def test_story_output_contract_is_portrait_1080x1920_at_30fps(self):
        self.assertEqual(self.story["render"]["source_width"], 900)
        self.assertEqual(self.story["render"]["source_height"], 1600)
        self.assertEqual(self.story["render"]["eevee_samples"], 48)
        self.assertEqual(self.story["render"]["crf"], 16)
        self.assertEqual(self.story["render"]["preset"], "slow")
        self.assertEqual(self.story["format"]["width"], 1080)
        self.assertEqual(self.story["format"]["height"], 1920)
        self.assertEqual(self.story["format"]["fps"], 30)
        self.assertEqual(self.story["format"]["aspect_ratio"], "9:16")

    def test_renderer_has_separate_preview_and_production_profiles(self):
        source = (ROOT / "scene_renderer.py").read_text(encoding="utf-8")
        self.assertIn('"production": (900, 1600, 48)', source)
        self.assertIn('"preview": (540, 960, 8)', source)
        assembly = (ROOT / "assemble_video.py").read_text(encoding="utf-8")
        self.assertIn('"slow", "-crf", "16"', assembly)
        self.assertIn("64 <= duration <= 70", assembly)
        self.assertIn('choices=("preview", "production")', source)

    def test_camera_motion_is_shot_motivated_and_not_one_repeated_drift(self):
        start = (0.0, -8.0, 3.0)
        target = (0.0, 0.0, 2.0)
        paths = {
            shot: scene_renderer.camera_path_for(shot, start, target)
            for shot in scene_renderer.CAMERAS
        }
        self.assertEqual(len(paths), 8)
        self.assertEqual(len({path[-1] for path in paths.values()}), len(paths))
        for path in paths.values():
            self.assertEqual(len(path), 3)
            self.assertNotEqual(path[0], path[-1])
        distance = lambda point: sum((point[i] - target[i]) ** 2 for i in range(3)) ** 0.5
        self.assertLess(distance(paths["close_up"][-1]), distance(start))
        self.assertLess(distance(paths["macro_reveal"][-1]), distance(start))
        self.assertGreater(distance(paths["wide_emotional"][-1]), distance(start))
        orbit_radius = distance(start)
        self.assertAlmostEqual(distance(paths["orbit_close"][-1]), orbit_radius, places=5)

    def test_story_validation_rejects_duplicate_scene_ids(self):
        invalid = json.loads(json.dumps(self.story))
        invalid["scenes"][1]["scene_id"] = invalid["scenes"][0]["scene_id"]
        with self.assertRaisesRegex(ValueError, "Duplicate scene_id"):
            audio_pipeline.validate_story(invalid)

    def test_story_validation_rejects_missing_scene_fields(self):
        invalid = json.loads(json.dumps(self.story))
        del invalid["scenes"][0]["sfx_cue"]
        with self.assertRaisesRegex(ValueError, "missing fields"):
            audio_pipeline.validate_story(invalid)

    def test_karaoke_ass_uses_real_word_times_and_phone_safe_position(self):
        subtitles = {
            "words": [
                {"text": "Die", "start": 0.1, "end": 0.3},
                {"text": "Uhr", "start": 0.31, "end": 0.72},
                {"text": "flüstert.", "start": 0.73, "end": 1.2},
                {"text": "Noah", "start": 1.3, "end": 1.65},
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.ass"
            assemble_video.build_ass(subtitles, target)
            output = target.read_text(encoding="utf-8")
        self.assertIn(r"{\k20}Die", output)
        self.assertIn(r"{\k41}Uhr", output)
        self.assertIn("MarginV, Effect, Text", output)
        self.assertIn("420,1", output)
        self.assertIn("&H0000D7FF", output)

    def test_renderer_refuses_static_image_fallback(self):
        source = (ROOT / "scene_renderer.py").read_text(encoding="utf-8")
        self.assertIn("bpy.ops.render.render(animation=True)", source)
        self.assertIn("no static-image fallback is permitted", source)
        self.assertIn('scene.render.resolution_x = width', source)
        self.assertIn('scene.render.resolution_y = height', source)
        self.assertIn('scene.render.fps = fps', source)

    def test_assembly_has_full_decode_and_timeline_gates(self):
        source = (ROOT / "assemble_video.py").read_text(encoding="utf-8")
        self.assertIn('ffprobe', source)
        self.assertIn('1080x1920', source)
        self.assertIn('64 <= duration <= 70', source)
        self.assertIn('sidechaincompress', source)
        self.assertIn('Full MP4 decode', source)
        self.assertIn('timeline_drift_sec', source)


if __name__ == "__main__":
    unittest.main()
