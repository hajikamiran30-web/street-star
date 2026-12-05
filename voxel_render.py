"""Render one cinematic voxel shot with Blender.

Run:
  blender -b --python voxel_render.py -- --output /tmp/shot.mp4 --duration 4 --scene-index 0

This is real 3D geometry with animated characters and camera motion, not a still-image renderer.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


PALETTE = {
    "sand": (0.55, 0.30, 0.12, 1),
    "sand_light": (0.88, 0.58, 0.27, 1),
    "stone": (0.62, 0.49, 0.34, 1),
    "stone_dark": (0.22, 0.15, 0.12, 1),
    "gold": (1.0, 0.62, 0.08, 1),
    "blue": (0.035, 0.16, 0.42, 1),
    "turquoise": (0.02, 0.48, 0.48, 1),
    "skin": (0.62, 0.31, 0.16, 1),
    "black": (0.025, 0.025, 0.035, 1),
    "white": (0.92, 0.84, 0.66, 1),
    "red": (0.48, 0.045, 0.025, 1),
}


def material(name, color, metallic=0.0, roughness=0.82):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


MATS = {}
CHARACTER_RIGS = {}


def cube(name, location, scale, mat, bevel=0.035, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Soft voxel edges", "BEVEL")
        mod.width = bevel
        mod.segments = 1
    if parent:
        # Geometry coordinates are character-local. Preserve root-relative transforms.
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.location = location
    return obj


def empty(name, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    return obj


def animate(obj, frame_a, loc_a, frame_b, loc_b, rot_a=None, rot_b=None):
    obj.location = loc_a
    obj.keyframe_insert(data_path="location", frame=frame_a)
    obj.location = loc_b
    obj.keyframe_insert(data_path="location", frame=frame_b)
    if rot_a is not None and rot_b is not None:
        obj.rotation_euler = rot_a
        obj.keyframe_insert(data_path="rotation_euler", frame=frame_a)
        obj.rotation_euler = rot_b
        obj.keyframe_insert(data_path="rotation_euler", frame=frame_b)
    # Blender 5.x stores action curves in layered channel bags rather than
    # exposing Action.fcurves. Keyframes already default to Bezier interpolation.


def block_character(name, origin, outfit, skin, accent, is_pharaoh=False, scarf_material=None):
    root = empty(name, origin)
    torso_pivot = empty(name + "_torso_pivot")
    torso_pivot.parent = root
    torso_pivot.location = (0, 0, 1.25)
    cube(name + "_body", (0, 0, 0), (0.82, 0.48, 1.0), outfit, parent=torso_pivot)

    head_pivot = empty(name + "_head_pivot")
    head_pivot.parent = torso_pivot
    head_pivot.location = (0, -0.015, 0.83)
    cube(name + "_head", (0, 0, 0), (0.72, 0.62, 0.68), skin, parent=head_pivot)
    cube(name + "_hair", (0, 0.02, 0.35), (0.76, 0.66, 0.19), accent, parent=head_pivot)
    for x in (-0.17, 0.17):
        cube(name + "_eyebrow", (x, -0.326, 0.19), (0.14, 0.045, 0.045), MATS["black"], 0.008, head_pivot)
        cube(name + "_eye", (x, -0.316, 0.06), (0.075, 0.035, 0.09), MATS["black"], 0.008, head_pivot)
    cube(name + "_nose", (0, -0.34, -0.05), (0.09, 0.07, 0.12), skin, 0.01, head_pivot)
    cube(name + "_mouth", (0, -0.319, -0.205), (0.18, 0.025, 0.035), MATS["black"], 0.006, head_pivot)

    # Three motion layers: articulated limbs, torso weight/bounce, and subtle head follow-through.
    walk_rig = [(torso_pivot, 0.0, 0.075), (head_pivot, math.pi / 2, 0.035)]
    for side, side_name in ((-1, "left"), (1, "right")):
        arm_pivot = empty(name + "_" + side_name + "_arm_pivot")
        arm_pivot.parent = root
        arm_pivot.location = (side * 0.53, 0, 1.79)
        cube(name + "_" + side_name + "_arm", (0, 0, -0.43),
             (0.25, 0.42, 0.86), outfit, parent=arm_pivot)
        cube(name + "_" + side_name + "_hand", (0, -0.02, -0.91),
             (0.23, 0.3, 0.2), skin, parent=arm_pivot)

        leg_pivot = empty(name + "_" + side_name + "_leg_pivot")
        leg_pivot.parent = root
        leg_pivot.location = (side * 0.22, 0, 0.86)
        cube(name + "_" + side_name + "_leg", (0, 0, -0.39),
             (0.28, 0.42, 0.78), MATS["stone_dark"], parent=leg_pivot)
        cube(name + "_" + side_name + "_boot", (0, -0.09, -0.77),
             (0.34, 0.56, 0.22), MATS["black"], parent=leg_pivot)

        leg_phase = 0.0 if side < 0 else math.pi
        arm_phase = leg_phase + math.pi
        walk_rig.extend(((leg_pivot, leg_phase, 0.62), (arm_pivot, arm_phase, 0.62)))

    if is_pharaoh:
        cube(name + "_crown", (0, 0.02, 2.73), (0.8, 0.68, 0.48), MATS["black"], parent=root)
        cube(name + "_crown_front", (0, -0.35, 2.61), (0.66, 0.08, 0.16), MATS["gold"], parent=root)
        for side in (-1, 1):
            cube(name + "_nemes_flap", (side * 0.34, 0.02, 2.18), (0.18, 0.66, 0.66), MATS["gold"], parent=root)
        cube(name + "_collar", (0, -0.265, 1.82), (0.76, 0.08, 0.24), MATS["gold"], parent=root)
    else:
        cube(name + "_scarf", (0, -0.255, 1.75), (0.7, 0.08, 0.16), scarf_material or MATS["gold"], parent=root)

    CHARACTER_RIGS[name] = walk_rig
    return root


def animate_walk_cycle(name, frame_end, fps=30):
    """Keyframe a continuous alternating arm/leg gait on the character's local rig."""
    rig = CHARACTER_RIGS.get(name, [])
    if not rig:
        return
    cycle_frames = max(16, int(fps * 0.82))
    stride = 0.62
    for frame in range(1, frame_end + 1):
        phase = 2.0 * math.pi * (frame - 1) / cycle_frames
        for pivot, offset, amplitude in rig:
            pivot.rotation_euler[0] = amplitude * math.sin(phase + offset)
            pivot.keyframe_insert(data_path="rotation_euler", index=0, frame=frame)
            if pivot.name.endswith("_torso_pivot"):
                pivot.location.z = 1.25 + 0.035 * (1.0 - math.cos(2.0 * phase))
                pivot.keyframe_insert(data_path="location", index=2, frame=frame)
            elif pivot.name.endswith("_head_pivot"):
                pivot.rotation_euler[2] = 0.035 * math.sin(phase * 0.5)
                pivot.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)


def pyramid(name, x, y, width, height, mat):
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=width, radius2=0, depth=height,
                                    location=(x, y, height / 2))
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler[2] = math.radians(45)
    obj.data.materials.append(mat)
    return obj


def build_environment(seed, scene_index):
    rng = random.Random(seed + scene_index * 31)
    # Shared desert floor and distant skyline; foreground sets vary by story beat.
    cube("desert_ground", (0, 0, -0.22), (80, 80, 0.4), MATS["sand"])
    if scene_index % 12 < 2:
        # The opening establishes the Sphinx-side temple plaza only.
        for i in range(7):
            cube("temple_step", (0, 1.5 + i * 0.34, -0.02 + i * 0.12),
                 (8.5 - i * 0.42, 1.0, 0.22), MATS["stone"])
        for x in (-4.2, -2.7, 2.7, 4.2):
            cube("temple_column", (x, 2.1, 2.1), (0.62, 0.62, 4.2), MATS["stone"])
            cube("column_capital", (x, 2.1, 4.25), (0.95, 0.9, 0.42), MATS["gold"])
            for z in (0.35, 3.9):
                cube("column_band", (x, 1.77, z), (0.68, 0.06, 0.12), MATS["red"])
        for x in (-7.0, 7.0):
            cube("obelisk_base", (x, 3, 0.28), (1.25, 1.25, 0.55), MATS["stone"])
            cube("obelisk", (x, 3, 2.6), (0.5, 0.5, 4.2), MATS["sand_light"])
            pyramid("obelisk_tip", x, 3, 0.36, 0.65, MATS["gold"])
        for x in (-2.0, 2.0):
            root = empty("guardian_statue", (x, 0.2, 0))
            cube("statue_pedestal", (0, 0, 0.35), (1.35, 1.1, 0.7), MATS["stone"], parent=root)
            cube("statue_body", (0, 0, 1.5), (0.95, 0.75, 1.8), MATS["stone_dark"], parent=root)
            cube("statue_head", (0, -0.02, 2.65), (0.82, 0.72, 0.85), MATS["stone"], parent=root)
            cube("statue_headdress", (0, 0, 3.08), (1.0, 0.8, 0.25), MATS["gold"], parent=root)
            for eye_x in (-0.19, 0.19):
                cube("statue_eye", (eye_x, -0.39, 2.72), (0.1, 0.035, 0.1), MATS["gold"], parent=root)
            if x > 0:
                animate(root, 1, (x, 0.2, 0), 75, (x, 0.2, 0),
                        (0, 0, math.radians(-8)), (0, 0, math.radians(8)))
    # Distant pyramids and city silhouettes remain visible as a geographic anchor.
    pyramid("great_pyramid", -9, 15, 5.2, 9.0, MATS["sand_light"])
    pyramid("small_pyramid", 8, 18, 3.8, 6.8, MATS["stone"])
    for i in range(13):
        x = rng.uniform(-16, 16)
        y = rng.uniform(8, 23)
        h = rng.uniform(2.2, 5.5)
        cube("distant_city_house", (x, y, h / 2), (rng.uniform(1.3, 2.8), 1.5, h), MATS["stone_dark"], 0)
    return rng


def setup_camera(scene, frame_end, scene_index):
    # Portrait-safe camera blocking with 24 distinct, motivated shot compositions.
    # Every scene receives its own camera grammar instead of cycling six repeated angles.
    shots = [
        {"name": "wide_establishing", "target": (0.0, 0.8, 1.55), "start": (-4.2, -16.0, 6.2), "middle": (-3.2, -15.0, 5.8), "end": (-2.2, -14.0, 5.2), "lens": 38},
        {"name": "two_character_tracking", "target": (0.0, 0.0, 1.45), "start": (4.8, -12.0, 3.8), "middle": (4.0, -11.0, 3.5), "end": (3.0, -10.0, 3.1), "lens": 48},
        {"name": "tight_facial_closeup", "target": (0.0, -0.2, 2.0), "start": (1.0, -7.2, 2.8), "middle": (0.5, -6.8, 2.6), "end": (0.0, -6.4, 2.5), "lens": 68},
        {"name": "low_angle_hero", "target": (0.0, 0.2, 1.9), "start": (-4.0, -9.0, 1.3), "middle": (-3.0, -8.5, 1.4), "end": (-2.0, -8.0, 1.5), "lens": 50},
        {"name": "high_overhead_reveal", "target": (0.0, 1.0, 0.3), "start": (0.0, -1.0, 12.0), "middle": (0.4, 0.0, 11.0), "end": (0.8, 1.0, 10.0), "lens": 40},
        {"name": "over_shoulder_clue", "target": (0.4, 0.4, 1.8), "start": (2.6, -7.4, 3.1), "middle": (2.1, -7.0, 2.9), "end": (1.6, -6.6, 2.7), "lens": 58},
        {"name": "macro_artifact", "target": (0.55, -0.35, 1.1), "start": (1.0, -4.8, 1.4), "middle": (0.8, -4.5, 1.35), "end": (0.6, -4.2, 1.3), "lens": 75},
        {"name": "side_profile_tracking", "target": (0.0, 0.0, 1.4), "start": (6.0, -6.8, 2.7), "middle": (5.5, -6.0, 2.6), "end": (5.0, -5.2, 2.5), "lens": 48},
        {"name": "crane_descent", "target": (0.0, 2.0, 1.5), "start": (-5.0, -12.0, 9.0), "middle": (-3.0, -10.0, 7.0), "end": (-1.0, -8.0, 5.0), "lens": 42},
        {"name": "backlit_silhouette", "target": (0.0, 3.5, 2.0), "start": (0.0, -16.0, 6.5), "middle": (0.0, -15.0, 6.2), "end": (0.0, -14.0, 6.0), "lens": 35},
        {"name": "face_dolly_in", "target": (0.0, -0.1, 1.95), "start": (-0.8, -9.0, 3.0), "middle": (-0.4, -7.8, 2.6), "end": (0.0, -6.8, 2.3), "lens": 65},
        {"name": "three_quarter_orbit", "target": (0.0, 0.3, 1.55), "start": (-4.0, -9.0, 3.4), "middle": (0.0, -10.0, 3.0), "end": (4.0, -9.0, 3.4), "lens": 50},
        {"name": "pov_doorway_glide", "target": (0.0, 4.0, 1.7), "start": (0.0, -2.5, 1.8), "middle": (0.4, -1.5, 1.9), "end": (0.8, -0.5, 2.0), "lens": 42},
        {"name": "dutch_angle_suspense", "target": (0.0, 0.4, 1.55), "start": (3.8, -10.0, 3.0), "middle": (3.0, -9.0, 2.7), "end": (2.2, -8.0, 2.4), "lens": 48},
        {"name": "reaction_closeup", "target": (0.0, -0.15, 2.0), "start": (-1.0, -7.0, 2.7), "middle": (-0.6, -6.6, 2.5), "end": (-0.2, -6.2, 2.3), "lens": 70},
        {"name": "floor_level_tracking", "target": (0.0, 0.8, 0.9), "start": (-4.0, -8.0, 0.65), "middle": (-3.0, -7.0, 0.7), "end": (-2.0, -6.0, 0.8), "lens": 52},
        {"name": "top_down_puzzle", "target": (0.0, 0.5, 0.0), "start": (0.0, -0.3, 13.0), "middle": (0.4, 0.2, 12.0), "end": (0.8, 0.7, 11.0), "lens": 48},
        {"name": "telephoto_through_columns", "target": (0.0, 0.8, 1.8), "start": (-2.0, -19.0, 4.2), "middle": (-1.6, -18.0, 3.9), "end": (-1.2, -17.0, 3.6), "lens": 80},
        {"name": "wide_environment_reveal", "target": (0.0, 6.0, 2.0), "start": (0.0, -18.0, 8.0), "middle": (0.0, -17.0, 7.4), "end": (0.0, -16.0, 6.8), "lens": 36},
        {"name": "foreground_parallax", "target": (0.2, 0.5, 1.7), "start": (-5.0, -10.0, 3.2), "middle": (-3.0, -9.5, 3.0), "end": (-1.0, -9.0, 2.8), "lens": 52},
        {"name": "decisive_hand_detail", "target": (0.55, -0.3, 1.2), "start": (1.2, -5.2, 1.6), "middle": (0.9, -4.8, 1.4), "end": (0.6, -4.4, 1.25), "lens": 72},
        {"name": "aerial_river_drift", "target": (0.0, 5.0, 0.8), "start": (-8.0, -8.0, 11.0), "middle": (-6.0, -6.0, 10.0), "end": (-4.0, -4.0, 9.0), "lens": 38},
        {"name": "rising_hero_reveal", "target": (0.0, 0.2, 1.7), "start": (-3.0, -11.0, 4.5), "middle": (-2.0, -10.0, 4.0), "end": (-1.0, -9.0, 3.6), "lens": 48},
        {"name": "symmetrical_closing", "target": (0.0, 0.8, 1.6), "start": (0.0, -15.0, 5.2), "middle": (0.0, -14.0, 4.8), "end": (0.0, -13.0, 4.4), "lens": 42},
    ]
    if len(shots) != 24 or len({shot["name"] for shot in shots}) != 24:
        raise RuntimeError("Camera grammar requires 24 distinct shot profiles.")
    shot = shots[scene_index % len(shots)]
    target = Vector(shot["target"])
    cam = bpy.data.objects.new("cinematic_camera_" + shot["name"], bpy.data.cameras.new("cinematic_lens_" + shot["name"]))
    bpy.context.collection.objects.link(cam)
    cam.data.lens = shot["lens"]
    scene.camera = cam
    middle_frame = max(2, frame_end // 2)
    for frame, location in ((1, shot["start"]), (middle_frame, shot["middle"]), (frame_end, shot["end"])):
        cam.location = location
        cam.rotation_euler = (target - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    return cam
def setup_camera_challenger(scene, frame_end, scene_index, narration=""):
    """Action-led camera grammar for System B; System A remains the default baseline."""
    beat = (narration or "").lower()
    if any(word in beat for word in ("whisper", "eyes", "reflection", "face", "remember")):
        shot = "close"
    elif any(word in beat for word in ("beneath", "reveals", "appears", "opens", "city", "temple")):
        shot = "reveal"
    elif any(word in beat for word in ("run", "hurry", "chase", "escape", "flood", "explodes")):
        shot = "tracking"
    elif any(word in beat for word in ("alone", "missing", "vanish", "silence", "forgets")):
        shot = "isolation"
    else:
        shot = ("wide", "low", "over-shoulder", "tracking", "close", "reveal")[scene_index % 6]
    profiles = {
        "wide": {"target": (0.0, 0.6, 1.65), "offset": (0.0, -13.5, 5.2), "lens": 39},
        "low": {"target": (0.0, 0.1, 1.9), "offset": (-3.4, -10.5, 2.45), "lens": 52},
        "over-shoulder": {"target": (0.0, 0.45, 1.8), "offset": (2.4, -7.2, 3.2), "lens": 58},
        "tracking": {"target": (0.0, 0.0, 1.55), "offset": (-4.2, -10.0, 3.4), "lens": 48},
        "close": {"target": (0.0, -0.12, 2.05), "offset": (0.0, -6.8, 2.75), "lens": 68},
        "reveal": {"target": (0.0, 1.1, 2.1), "offset": (0.0, -14.5, 6.4), "lens": 43},
        "isolation": {"target": (0.0, 0.0, 1.7), "offset": (3.8, -14.0, 4.8), "lens": 45},
    }
    profile = profiles[shot]
    target = Vector(profile["target"])
    ox, oy, oz = profile["offset"]
    direction = -1 if scene_index % 2 else 1
    drift = 0.65 + (scene_index % 3) * 0.18
    start = (ox - direction * drift, oy - 0.5, oz + 0.18)
    middle = (ox, oy, oz)
    end = (ox + direction * drift, oy + 0.65, oz - 0.12)
    cam = bpy.data.objects.new("system_b_action_camera", bpy.data.cameras.new("system_b_action_lens"))
    bpy.context.collection.objects.link(cam)
    cam.data.lens = profile["lens"]
    scene.camera = cam
    for frame, location in ((1, start), (max(2, frame_end // 2), middle), (frame_end, end)):
        cam.location = location
        cam.rotation_euler = (target - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    return cam

def setup_lighting(scene):
    world = bpy.data.worlds.new("desert_twilight") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.11, 0.055, 0.025, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    bpy.ops.object.light_add(type="AREA", location=(-7, -5, 11))
    key = bpy.context.object
    key.data.energy = 2200
    key.data.shape = "DISK"
    key.data.size = 7
    key.data.color = (1.0, 0.68, 0.38)
    key.rotation_euler = (math.radians(25), 0, math.radians(-25))
    bpy.ops.object.light_add(type="AREA", location=(6, 4, 8))
    rim = bpy.context.object
    rim.data.energy = 1400
    rim.data.size = 6
    rim.data.color = (0.15, 0.48, 1.0)
    rim.rotation_euler = (math.radians(20), 0, math.radians(155))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--duration", type=float, default=4.0)
    parser.add_argument("--scene-index", type=int, default=0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--title", default="The Lost Pharaoh")
    parser.add_argument("--narration", default="")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    for name, color in PALETTE.items():
        MATS[name] = material(name, color)

    scene = bpy.context.scene
    engine_items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    available_engines = {item.identifier for item in engine_items}
    if "BLENDER_EEVEE_NEXT" in available_engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in available_engines:
        scene.render.engine = "BLENDER_EEVEE"
    else:
        raise RuntimeError(f"No supported Eevee render engine found: {sorted(available_engines)}")
    profiles = {
        "preview": {"width": 540, "height": 960, "samples": 8, "crf": "20", "preset": "veryfast"},
        "production": {"width": 900, "height": 1600, "samples": 48, "crf": "16", "preset": "slow"},
    }
    profile_name = os.getenv("VIDEO_RENDER_PROFILE", "production").strip().lower()
    if profile_name not in profiles:
        raise RuntimeError(f"Unknown VIDEO_RENDER_PROFILE: {profile_name}")
    profile = profiles[profile_name]
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = profile["samples"]
    # Production renders 900x1600 at 48 Eevee samples, native 30 fps.
    scene.render.resolution_x = profile["width"]
    scene.render.resolution_y = profile["height"]
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    frame_end = max(12, int(round(args.duration * scene.render.fps)))
    scene.frame_start = 1
    scene.frame_end = frame_end
    # Render PNG frames first; Blender 5.x removed the legacy FFMPEG image format.
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.compression = 15
    scene.render.image_settings.color_mode = "RGB"

    rng = build_environment(args.seed, args.scene_index)
    # Add a different story location/prop silhouette to each beat.
    shot_id = args.scene_index % 6
    cycle = (args.scene_index // 2) % 6
    if cycle == 1:  # Nile bank and river reflections
        river = material("nile_water", (0.025, 0.22, 0.34, 1), metallic=0.25, roughness=0.18)
        cube("nile_river", (0, 6.0, -0.02), (24, 4.5, 0.18), river, 0)
        for x in (-7.0, 7.0):
            cube("river_bank_stone", (x, 6.0, 0.2), (1.1, 6.0, 0.5), MATS["stone"])
    elif cycle == 2:  # buried tomb walls and sarcophagus details
        for x in (-5.0, 5.0):
            cube("tomb_wall", (x, 3.5, 2.2), (0.5, 12.0, 4.4), MATS["stone_dark"], 0)
            for z in (1.0, 2.0, 3.0):
                cube("tomb_glyph_panel", (x * 0.88, 2.0 + z, z), (0.18, 0.9, 0.65), MATS["gold"], 0)
        cube("sarcophagus", (0, 6.0, 0.65), (2.2, 4.0, 1.3), MATS["gold"])
    elif cycle == 3:  # night market and star lanterns
        for x in (-4.0, 0.0, 4.0):
            cube("market_stall", (x, 3.0, 1.1), (2.2, 1.2, 2.2), MATS["red"])
            cube("market_canopy", (x, 3.0, 2.45), (2.8, 1.7, 0.25), MATS["gold"])
            bpy.ops.object.light_add(type="POINT", location=(x, 2.7, 3.0))
            lantern = bpy.context.object
            lantern.data.energy = 120
            lantern.data.color = (0.12, 0.45, 1.0)
    elif cycle == 4:  # deep temple interior with a central altar
        for x in (-4.2, 4.2):
            for y in (0.5, 4.5, 8.5):
                cube("inner_temple_column", (x, y, 2.4), (0.7, 0.7, 4.8), MATS["stone_dark"], 0)
                cube("inner_temple_capital", (x, y, 4.85), (1.0, 0.95, 0.38), MATS["gold"], 0)
        cube("inner_temple_altar", (0, 5.0, 0.72), (2.8, 1.8, 1.44), MATS["stone"])
        cube("inner_temple_altar_inlay", (0, 4.98, 1.47), (1.9, 1.0, 0.12), MATS["gold"], 0)
    elif cycle == 5:  # oasis pool and palm silhouettes
        water = material("oasis_water", (0.02, 0.34, 0.42, 1), metallic=0.25, roughness=0.15)
        palm_green = material("palm_green", (0.035, 0.24, 0.12, 1), roughness=0.9)
        cube("oasis_pool", (0, 6.0, -0.04), (12.0, 5.0, 0.16), water, 0)
        for x in (-5.0, -2.0, 2.0, 5.0):
            cube("palm_trunk", (x, 6.0, 1.9), (0.34, 0.34, 3.8), MATS["sand_light"], 0)
            for angle in (0, 90, 180, 270):
                frond = cube("palm_frond", (x, 6.0, 3.9), (0.28, 1.7, 0.12), palm_green, 0)
                frond.rotation_euler[2] = math.radians(angle)
        for x in (-7.0, 7.0):
            cube("oasis_house", (x, 7.0, 1.0), (2.2, 2.0, 2.0), MATS["stone"])
            cube("oasis_roof", (x, 7.0, 2.1), (2.6, 2.3, 0.28), MATS["sand_light"])
    if shot_id == 1:  # torch-lit corridor
        for x in (-3.6, 3.6):
            cube("corridor_wall", (x, 1.8, 2.0), (0.35, 9.0, 4.0), MATS["stone_dark"], 0)
            for y in (-1.0, 2.0, 5.0):
                bpy.ops.object.light_add(type="POINT", location=(x * 0.82, y, 2.7))
                torch = bpy.context.object
                torch.data.energy = 180
                torch.data.color = (1.0, 0.34, 0.08)
                torch.data.shadow_soft_size = 0.45
    elif shot_id == 2:  # treasure chamber
        for i in range(6):
            x = -2.4 + (i % 3) * 2.4
            y = 2.0 + (i // 3) * 2.0
            cube("treasure_chest", (x, y, 0.45), (1.25, 0.85, 0.8), MATS["red"])
            cube("treasure_gold_band", (x, y - 0.44, 0.48), (1.28, 0.06, 0.12), MATS["gold"], 0)
            cube("gold_stack", (x, y, 1.0), (0.62, 0.5, 0.25), MATS["gold"], 0)
    elif shot_id == 3:  # monumental guardian hall
        for x in (-4.0, 4.0):
            root = empty("giant_guardian", (x, 4.5, 0))
            cube("giant_guardian_body", (0, 0, 2.0), (1.5, 1.0, 3.0), MATS["stone_dark"], parent=root)
            cube("giant_guardian_head", (0, -0.05, 4.0), (1.35, 1.0, 1.2), MATS["stone"], parent=root)
            cube("giant_guardian_crown", (0, 0, 4.7), (1.5, 1.1, 0.35), MATS["gold"], parent=root)
    elif shot_id == 4:  # pharaoh's throne
        for i in range(4):
            cube("throne_step", (0, 5.5 + i * 0.45, 0.12 + i * 0.22),
                 (5.0 - i * 0.55, 1.0, 0.24), MATS["gold"])
        cube("royal_throne", (0, 7.2, 1.8), (2.0, 1.1, 3.0), MATS["red"])
        cube("throne_back_gold", (0, 7.65, 3.0), (2.2, 0.3, 1.0), MATS["gold"])
    elif shot_id == 5:  # glowing portal gate
        glow_gate = material("portal_gold", (0.95, 0.35, 0.02, 1), metallic=0.25, roughness=0.25)
        glow_gate.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.18, 0.01, 1)
        glow_gate.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.5
        for x in (-1.8, 1.8):
            cube("portal_pillar", (x, 4.0, 2.4), (0.45, 0.5, 4.8), glow_gate)
        cube("portal_lintel", (0, 4.0, 4.8), (4.1, 0.5, 0.45), glow_gate)
    # Each shot gives Sami a different blocking and acting beat.
    protagonist = block_character("Sami", (0, -1.0, 0), MATS["turquoise"], MATS["skin"], MATS["black"])
    beat = args.narration.lower()
    layla = None
    if "layla" in beat:
        layla = block_character("Layla", (1.7, -0.5, 0), MATS["white"], MATS["skin"], MATS["black"], scarf_material=MATS["red"])
        for side in (-1, 1):
            cube("Layla_braid", (side * 0.31, 0.18, 1.95), (0.14, 0.18, 0.72), MATS["black"], parent=layla)
            cube("Layla_gold_cuff", (side * 0.58, -0.02, 1.0), (0.27, 0.34, 0.12), MATS["gold"], parent=layla)
        cube("Layla_lantern", (0.68, -0.28, 0.92), (0.25, 0.25, 0.3), MATS["gold"], parent=layla)
    pharaoh = None
    if any(word in beat for word in ("pharaoh", "king", "crown", "mirror")):
        pharaoh = block_character("Pharaoh", (0, 2.0, 0), MATS["white"], MATS["skin"], MATS["gold"], True)
    if "father" in beat:
        block_character("Father", (2.0, 2.2, 0), MATS["stone"], MATS["skin"], MATS["black"])
    if "guard" in beat:
        block_character("Temple_Guard", (-2.0, 2.2, 0), MATS["blue"], MATS["skin"], MATS["black"])
    if "mother" in beat:
        mother = block_character("Mother", (-2.0, 2.2, 0), MATS["stone"], MATS["skin"], MATS["gold"])
        cube("Mother_turquoise_necklace", (0, -0.30, 1.82), (0.42, 0.08, 0.13), MATS["blue"], parent=mother)
    if "priest" in beat:
        priest = block_character("High_Priest", (-2.0, 2.2, 0), MATS["red"], MATS["skin"], MATS["gold"])
        cube("High_Priest_staff", (-0.62, -0.02, 1.4), (0.12, 0.12, 2.3), MATS["gold"], parent=priest)
    hero_moves = [
        ((-1.6, -1.2, 0), (0.0, -0.2, 0), -8, 5),
        ((1.4, -0.5, 0), (0.6, -0.3, 0), 18, -8),
        ((-0.4, -0.6, 0), (0.0, -0.6, 0), -22, 22),
        ((-1.8, 0.0, 0), (0.6, 0.0, 0), -12, 14),
        ((1.8, 2.0, 0), (1.1, 2.3, 0), 8, -12),
        ((0.0, -0.5, 0), (0.0, 0.8, 0), 0, 16),
    ]
    start_pos, end_pos, start_yaw, end_yaw = hero_moves[shot_id]
    animate(protagonist, 1, start_pos, frame_end, end_pos,
            (0, 0, math.radians(start_yaw)), (0, 0, math.radians(end_yaw)))
    if layla:
        layla_start = (1.7, -0.5, 0) if shot_id % 2 == 0 else (-1.7, -0.5, 0)
        layla_end = (0.8, -0.5, 0) if shot_id % 2 == 0 else (-0.8, -0.5, 0)
        animate(layla, 1, layla_start, frame_end, layla_end,
                (0, 0, math.radians(8)), (0, 0, math.radians(-8)))
    if pharaoh:
        pharaoh.scale = (1.25, 1.25, 1.25)
        pharaoh.keyframe_insert(data_path="scale", frame=1)
        pharaoh.keyframe_insert(data_path="scale", frame=frame_end)

    # Only the moving leads walk; royalty and background characters keep intentional idle poses.
    for character_name in ("Sami", "Layla"):
        if character_name in CHARACTER_RIGS:
            animate_walk_cycle(character_name, frame_end, scene.render.fps)

    # Scene-specific magical gold motes, made as real 3D emissive cubes.
    glow = material("magic_gold", (1.0, 0.52, 0.025, 1), metallic=0.2, roughness=0.3)
    glow.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.32, 0.015, 1)
    glow.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.8
    if any(word in beat for word in ("flame", "mirror", "lantern", "sunlight", "glow", "magic", "blue fire")):
      for i in range(8):
        x, y, z = rng.uniform(-3.2, 3.2), rng.uniform(-1, 5), rng.uniform(0.5, 4.5)
        mote = cube("floating_magic_mote", (x, y, z), (0.07, 0.07, 0.07), glow, 0)
        animate(mote, 1, (x, y, z - 0.25), frame_end, (x + rng.uniform(-0.25, 0.25), y, z + 0.45))

    setup_lighting(scene)
    variant = os.getenv("SYSTEM_VARIANT", "A").strip().upper()
    if variant == "B":
        setup_camera_challenger(scene, frame_end, args.scene_index, args.narration)
    elif variant == "A":
        setup_camera(scene, frame_end, args.scene_index)
    else:
        raise RuntimeError(f"Unknown SYSTEM_VARIANT: {variant}. Expected A or B.")
    scene.frame_set(1)
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="voxel_frames_") as frame_dir:
        scene.render.filepath = str(Path(frame_dir) / "frame_")
        bpy.ops.render.render(animation=True)
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(scene.render.fps),
            "-i", str(Path(frame_dir) / "frame_%04d.png"),
            "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.35:3:3:0.15,format=yuv420p",
            "-r", "30", "-fps_mode", "cfr",
            "-c:v", "libx264", "-preset", profile["preset"], "-crf", profile["crf"],
            "-pix_fmt", "yuv420p", str(output_path),
        ], check=True)
    print("VOXEL_RENDER_OK", str(output_path), "frames", frame_end, "profile", profile_name,
          "source", f'{profile["width"]}x{profile["height"]}', "samples", profile["samples"],
          "title", args.title)


if __name__ == "__main__":
    main()
