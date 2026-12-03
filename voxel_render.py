"""Render one cinematic voxel shot with Blender.

Run:
  blender -b --python voxel_render.py -- --output /tmp/shot.mp4 --duration 4 --scene-index 0

This is real 3D geometry with animated characters and camera motion, not a still-image renderer.
"""
from __future__ import annotations

import argparse
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector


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
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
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


def block_character(name, origin, outfit, skin, accent, is_pharaoh=False):
    root = empty(name, origin)
    cube(name + "_body", (0, 0, 1.25), (0.82, 0.48, 1.0), outfit, parent=root)
    cube(name + "_head", (0, -0.015, 2.08), (0.72, 0.62, 0.68), skin, parent=root)
    # Hair / headdress cap
    cube(name + "_hair", (0, 0.005, 2.43), (0.76, 0.66, 0.19), accent, parent=root)
    # Face and eyes face toward negative Y (camera side)
    for x in (-0.17, 0.17):
        cube(name + "_eye", (x, -0.331, 2.14), (0.075, 0.035, 0.09), MATS["black"], 0.008, root)
    cube(name + "_nose", (0, -0.36, 2.03), (0.09, 0.07, 0.12), skin, 0.01, root)
    # Arms and hands
    for side in (-1, 1):
        arm = cube(name + "_arm", (side * 0.53, 0, 1.36), (0.25, 0.42, 0.86), outfit, parent=root)
        arm.rotation_euler[1] = side * -0.08
        cube(name + "_hand", (side * 0.54, -0.02, 0.91), (0.23, 0.3, 0.2), skin, parent=root)
        leg = cube(name + "_leg", (side * 0.22, 0, 0.48), (0.28, 0.42, 0.78), MATS["stone_dark"], parent=root)
        cube(name + "_boot", (side * 0.22, -0.09, 0.12), (0.34, 0.56, 0.22), MATS["black"], parent=root)
    if is_pharaoh:
        cube(name + "_crown", (0, 0.02, 2.73), (0.8, 0.68, 0.48), MATS["gold"], parent=root)
        cube(name + "_crown_front", (0, -0.35, 2.61), (0.62, 0.08, 0.16), MATS["red"], parent=root)
        cube(name + "_collar", (0, -0.265, 1.82), (0.76, 0.08, 0.24), MATS["gold"], parent=root)
    else:
        cube(name + "_scarf", (0, -0.255, 1.75), (0.7, 0.08, 0.16), MATS["gold"], parent=root)
    return root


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
    # Ground plane and stepped sandstone plaza
    cube("desert_ground", (0, 0, -0.22), (80, 80, 0.4), MATS["sand"])
    for i in range(7):
        cube("temple_step", (0, 1.5 + i * 0.34, -0.02 + i * 0.12),
             (8.5 - i * 0.42, 1.0, 0.22), MATS["stone"])
    # Monumental temple columns, capitals, and obelisks
    for x in (-4.2, -2.7, 2.7, 4.2):
        cube("temple_column", (x, 2.1, 2.1), (0.62, 0.62, 4.2), MATS["stone"])
        cube("column_capital", (x, 2.1, 4.25), (0.95, 0.9, 0.42), MATS["gold"])
        for z in (0.35, 3.9):
            cube("column_band", (x, 1.77, z), (0.68, 0.06, 0.12), MATS["red"])
    for x in (-7.0, 7.0):
        cube("obelisk_base", (x, 3, 0.28), (1.25, 1.25, 0.55), MATS["stone"])
        cube("obelisk", (x, 3, 2.6), (0.5, 0.5, 4.2), MATS["sand_light"])
        pyramid("obelisk_tip", x, 3, 0.36, 0.65, MATS["gold"])
    # Distant pyramids and block-built city silhouettes
    pyramid("great_pyramid", -9, 15, 5.2, 9.0, MATS["sand_light"])
    pyramid("small_pyramid", 8, 18, 3.8, 6.8, MATS["stone"])
    for i in range(13):
        x = rng.uniform(-16, 16)
        y = rng.uniform(8, 23)
        h = rng.uniform(2.2, 5.5)
        cube("distant_city_house", (x, y, h / 2), (rng.uniform(1.3, 2.8), 1.5, h), MATS["stone_dark"], 0)
    # Statues flanking the walkway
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
    return rng


def setup_camera(scene, frame_end, scene_index):
    # Every beat gets a distinct cinematic shot instead of repeating one framing.
    shots = [
        {"start": (-3.8, -9.0, 4.8), "middle": (-6.2, -11.2, 5.8), "end": (-8.5, -14.0, 7.0),
         "target_start": (0, 4.0, 1.8), "target_end": (0, 2.0, 2.0), "lens": 34},
        {"start": (5.0, -10.0, 3.2), "middle": (3.4, -8.0, 3.0), "end": (1.8, -6.2, 2.8),
         "target_start": (0, 1.5, 2.0), "target_end": (0, 1.0, 2.1), "lens": 42},
        {"start": (-0.8, -4.7, 2.4), "middle": (-1.6, -5.3, 2.45), "end": (-2.4, -6.0, 2.55),
         "target_start": (0, -0.5, 2.0), "target_end": (0, -0.5, 2.05), "lens": 58},
        {"start": (8.0, -6.5, 4.4), "middle": (6.0, -4.8, 3.8), "end": (4.0, -3.2, 3.2),
         "target_start": (0, 1.0, 1.8), "target_end": (0, 1.0, 1.9), "lens": 38},
        {"start": (1.2, 0.5, 3.0), "middle": (0.6, -0.2, 3.25), "end": (0.0, -1.0, 3.5),
         "target_start": (0, 5.2, 2.25), "target_end": (0, 5.2, 2.3), "lens": 52},
        {"start": (0.6, -4.0, 10.5), "middle": (0.0, -2.0, 9.0), "end": (-0.6, -0.5, 7.5),
         "target_start": (0, 2.0, 0.0), "target_end": (0, 2.0, 0.0), "lens": 40},
    ]
    shot = dict(shots[scene_index % len(shots)])
    cycle = scene_index // len(shots)
    distance_scale = [1.0, 0.82, 1.08, 0.93][cycle % 4]
    lens_scale = [1.0, 1.12, 0.92, 1.18][cycle % 4]
    for location_key, target_key in (("start", "target_start"), ("middle", "target_start"), ("end", "target_end")):
        target = Vector(shot[target_key])
        location = Vector(shot[location_key])
        shot[location_key] = tuple(target + (location - target) * distance_scale)
    shot["lens"] *= lens_scale
    cam = bpy.data.objects.new("cinematic_camera", bpy.data.cameras.new("cinematic_lens"))
    bpy.context.collection.objects.link(cam)
    cam.data.lens = shot["lens"]
    scene.camera = cam
    middle_frame = max(2, frame_end // 2)
    keys = [
        (1, shot["start"], shot["target_start"]),
        (middle_frame, shot["middle"], shot["target_start"]),
        (frame_end, shot["end"], shot["target_end"]),
    ]
    for frame, location, target in keys:
        cam.location = location
        cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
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
    key.data.energy = 1700
    key.data.shape = "DISK"
    key.data.size = 8
    key.data.color = (1.0, 0.68, 0.38)
    key.rotation_euler = (math.radians(25), 0, math.radians(-25))
    bpy.ops.object.light_add(type="AREA", location=(6, 4, 8))
    rim = bpy.context.object
    rim.data.energy = 1100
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
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 32
    # Render a higher-detail 3D source; motion interpolation is applied only after the native 8 fps render.
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.fps = 8
    frame_end = max(12, int(args.duration * scene.render.fps))
    scene.frame_start = 1
    scene.frame_end = frame_end
    # Render PNG frames first; Blender 5.x removed the legacy FFMPEG image format.
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.color_mode = "RGB"

    rng = build_environment(args.seed, args.scene_index)
    # Add a different story location/prop silhouette to each beat.
    shot_id = args.scene_index % 6
    cycle = args.scene_index // 6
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
    protagonist = block_character("Sami", (0, -1.0, 0), MATS["blue"], MATS["skin"], MATS["black"])
    beat = args.narration.lower()
    layla = None
    if "layla" in beat:
        layla = block_character("Layla", (1.7, -0.5, 0), MATS["stone"], MATS["skin"], MATS["black"])
        cube("Layla_crimson_scarf", (0, -0.29, 1.75), (0.74, 0.10, 0.2), MATS["red"], parent=layla)
        for side in (-1, 1):
            cube("Layla_braid", (side * 0.31, 0.18, 1.95), (0.14, 0.18, 0.72), MATS["black"], parent=layla)
            cube("Layla_gold_cuff", (side * 0.58, -0.02, 1.0), (0.27, 0.34, 0.12), MATS["gold"], parent=layla)
        cube("Layla_lantern", (0.68, -0.28, 0.92), (0.25, 0.25, 0.3), MATS["gold"], parent=layla)
    pharaoh = None
    if any(word in beat for word in ("pharaoh", "king", "crown", "mirror")):
        pharaoh = block_character("Pharaoh", (0, 5.2, 0), MATS["red"], MATS["skin"], MATS["gold"], True)
    if "father" in beat:
        block_character("Father", (2.0, 2.2, 0), MATS["stone_dark"], MATS["skin"], MATS["black"])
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
    setup_camera(scene, frame_end, args.scene_index)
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
            "-vf", "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=1080:1920:flags=lanczos,unsharp=5:5:0.35:3:3:0.15,format=yuv420p",
            "-r", "24", "-fps_mode", "cfr",
            "-c:v", "libx264", "-preset", "slow", "-crf", "17",
            "-pix_fmt", "yuv420p", str(output_path),
        ], check=True)
    print("VOXEL_RENDER_OK", str(output_path), "frames", frame_end, "title", args.title)


if __name__ == "__main__":
    main()
