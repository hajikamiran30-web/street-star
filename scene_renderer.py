#!/usr/bin/env python3
"""Headless Blender renderer for one animated portrait voxel scene at a time."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    import bpy
    from mathutils import Vector
except ImportError:  # Running in ordinary Python: dispatch to headless Blender.
    bpy = None
    Vector = None


LIGHTS = {
    "warm_indoor": ((1.0, 0.62, 0.30), (0.12, 0.055, 0.025), 1200),
    "golden_glow": ((1.0, 0.78, 0.34), (0.18, 0.095, 0.025), 1900),
    "sunset_dramatic": ((1.0, 0.34, 0.16), (0.035, 0.025, 0.09), 1700),
    "cool_night": ((0.30, 0.48, 1.0), (0.012, 0.025, 0.09), 1100),
}
CAMERAS = {
    "close_up": ((0.0, -7.0, 3.2), (0.0, 0.0, 2.2), 58),
    "wide_tracking": ((0.0, -12.0, 5.2), (0.0, 0.0, 1.8), 42),
    "over_shoulder": ((2.5, -8.0, 3.1), (0.0, 0.0, 2.0), 52),
    "flashback_grid": ((0.0, -10.0, 4.0), (0.0, 0.0, 2.0), 48),
    "orbit_close": ((-3.5, -7.0, 3.4), (0.0, 0.0, 2.0), 55),
    "macro_reveal": ((0.0, -5.0, 2.7), (0.0, 0.0, 2.3), 68),
    "low_tracking": ((-1.0, -10.0, 1.5), (0.0, 0.0, 1.8), 48),
    "wide_emotional": ((0.0, -13.0, 5.0), (0.0, 0.0, 1.8), 40),
}


def camera_path_for(
    shot: str,
    start: tuple[float, float, float],
    target: tuple[float, float, float],
) -> tuple[tuple[float, float, float], ...]:
    """Return a restrained, shot-motivated three-point camera move.

    The motion system follows the beat's shot grammar: close-ups push in,
    tracking shots travel laterally, flashbacks crane, orbit shots arc, and
    emotional wides breathe outward. This keeps motion purposeful rather than
    repeating the same diagonal drift in every scene.
    """
    sx, sy, sz = start
    tx, ty, tz = target
    if shot == "close_up":
        end = (tx + (sx - tx) * 0.90, ty + (sy - ty) * 0.90,
               tz + (sz - tz) * 0.90)
    elif shot == "wide_tracking":
        end = (sx + 1.00, sy + 0.18, sz + 0.06)
    elif shot == "over_shoulder":
        end = (sx - 0.72, sy + 0.16, sz + 0.04)
    elif shot == "flashback_grid":
        end = (sx + 0.12, sy + 0.18, sz + 0.62)
    elif shot == "orbit_close":
        angle = math.radians(9.0)
        dx, dy = sx - tx, sy - ty
        end = (tx + dx * math.cos(angle) - dy * math.sin(angle),
               ty + dx * math.sin(angle) + dy * math.cos(angle), sz + 0.08)
    elif shot == "macro_reveal":
        end = (tx + (sx - tx) * 0.82, ty + (sy - ty) * 0.82,
               tz + (sz - tz) * 0.82)
    elif shot == "low_tracking":
        end = (sx + 0.82, sy + 0.12, sz + 0.015)
    elif shot == "wide_emotional":
        end = (tx + (sx - tx) * 1.08, ty + (sy - ty) * 1.08,
               tz + (sz - tz) * 1.08 + 0.10)
    else:
        raise ValueError(f"Unknown camera shot: {shot}")
    middle = tuple((a + b) / 2.0 for a, b in zip(start, end))
    return (start, middle, end)


def material(name: str, color: tuple[float, float, float], metallic: float = 0.0,
             roughness: float = 0.65) -> Any:
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def cube(name: str, location: tuple[float, float, float],
         scale: tuple[float, float, float], mat: Any) -> Any:
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return obj


def animated_limb(name: str, location: tuple[float, float, float],
                  dimensions: tuple[float, float, float], mat: Any,
                  frames: int, phase: float) -> Any:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    pivot = bpy.context.object
    pivot.name = name + "_pivot"
    limb = cube(name, (0, 0, 0), dimensions, mat)
    limb.parent = pivot
    limb.location = (0, 0, -dimensions[2] * 0.42)
    for frame, angle in ((1, -phase), (max(2, frames // 2), phase),
                         (frames, -phase)):
        pivot.rotation_euler[0] = angle
        pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
    return pivot


def character(name: str, x: float, outfit: Any, skin: Any,
              frames: int, energetic: bool = False) -> None:
    body = cube(name + "_torso", (x, 0, 1.75), (0.9, 0.52, 1.25), outfit)
    head = cube(name + "_head", (x, -0.02, 2.65), (0.78, 0.72, 0.78), skin)
    hair = material(name + "_hair", (0.055, 0.035, 0.025))
    cube(name + "_hair_cap", (x, 0.03, 3.02), (0.82, 0.75, 0.22), hair)
    eye = material(name + "_eyes", (0.025, 0.018, 0.012))
    cube(name + "_eye_left", (x - 0.18, -0.39, 2.73), (0.09, 0.035, 0.10), eye)
    cube(name + "_eye_right", (x + 0.18, -0.39, 2.73), (0.09, 0.035, 0.10), eye)
    arm_phase = 0.42 if energetic else 0.18
    leg_phase = 0.48 if energetic else 0.16
    animated_limb(name + "_arm_left", (x - 0.58, 0, 2.12),
                   (0.28, 0.34, 0.92), outfit, frames, arm_phase)
    animated_limb(name + "_arm_right", (x + 0.58, 0, 2.12),
                   (0.28, 0.34, 0.92), outfit, frames, -arm_phase)
    pants = material(name + "_pants", (0.12, 0.18, 0.24))
    animated_limb(name + "_leg_left", (x - 0.24, 0, 1.10),
                   (0.34, 0.42, 0.95), pants, frames, leg_phase)
    animated_limb(name + "_leg_right", (x + 0.24, 0, 1.10),
                   (0.34, 0.42, 0.95), pants, frames, -leg_phase)
    for frame, z in ((1, 1.75), (max(2, frames // 2), 1.83), (frames, 1.75)):
        body.location.z = z
        body.keyframe_insert(data_path="location", frame=frame)
        head.location.z = 2.65 + (z - 1.75)
        head.keyframe_insert(data_path="location", frame=frame)


def setup_world(scene: Any, preset: str) -> None:
    color, background, energy = LIGHTS.get(preset, LIGHTS["warm_indoor"])
    world = bpy.data.worlds.new("VoxelStoryWorld") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (*background, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    bpy.ops.object.light_add(type="AREA", location=(-5, -5, 9))
    key = bpy.context.object
    key.name = "CinematicKey"
    key.data.energy = energy
    key.data.shape = "DISK"
    key.data.size = 7
    key.data.color = color
    key.rotation_euler = (0.35, 0.0, -0.55)
    bpy.ops.object.light_add(type="POINT", location=(2, -1, 3))
    rim = bpy.context.object
    rim.name = "WarmRim"
    rim.data.energy = energy * 0.24
    rim.data.color = (1.0, 0.48, 0.16)
    rim.data.shadow_soft_size = 2.0


def create_watch(bronze: Any, gold: Any, frames: int) -> None:
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.46, depth=0.13,
                                        location=(1.35, -0.3, 2.15),
                                        rotation=(1.5708, 0, 0))
    case = bpy.context.object
    case.name = "PocketWatchCase"
    case.data.materials.append(bronze)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.34, depth=0.025,
                                        location=(1.35, -0.39, 2.15),
                                        rotation=(1.5708, 0, 0))
    face = bpy.context.object
    face.name = "PocketWatchFace"
    face.data.materials.append(gold)
    for frame, angle in ((1, 0.0), (frames, 6.28318)):
        case.rotation_euler[1] = angle
        case.keyframe_insert(data_path="rotation_euler", frame=frame)


def camera_for(scene: Any, shot: str, frames: int) -> None:
    start, target, lens = CAMERAS.get(shot, CAMERAS["wide_tracking"])
    data = bpy.data.cameras.new("StoryCamera")
    cam = bpy.data.objects.new("StoryCamera", data)
    bpy.context.collection.objects.link(cam)
    data.lens = lens
    scene.camera = cam
    keyframes = (1, max(2, frames // 2), frames)
    for frame, location in zip(keyframes, camera_path_for(shot, start, target)):
        cam.location = location
        cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)



def story_props(item: dict[str, Any], bronze: Any, gold: Any, frames: int) -> None:
    elements = " ".join(str(value).lower() for value in item.get("visual_elements", []))
    wood = material("StoryWood", (0.25, 0.13, 0.065))
    paper = material("OldPaper", (0.72, 0.60, 0.39))
    glass = material("BrokenGlass", (0.18, 0.52, 0.68), 0.35, 0.12)
    if "toy chest" in elements:
        cube("GrandfatherToyChest", (-3.0, -0.5, 0.45), (2.1, 1.0, 0.85), wood)
        lid = cube("ChestLid", (-3.0, -0.5, 0.92), (2.15, 1.05, 0.18), bronze)
        lid.rotation_euler[1] = -0.18
    if "falling glass" in elements or "shards reversing" in elements:
        for index in range(7):
            shard = cube(f"RewindingGlassShard{index}", (1.7 + index * 0.16, -0.65, 1.2 + (index % 3) * 0.2),
                         (0.10, 0.08, 0.22), glass)
            shard.rotation_euler[1] = index * 0.31
            shard.keyframe_insert(data_path="location", frame=1)
            shard.location.z += 0.9
            shard.keyframe_insert(data_path="location", frame=frames)
    if "storm through skylight" in elements:
        cube("StormWindowFrame", (2.8, 2.7, 5.3), (3.0, 0.18, 1.8), bronze)
        cube("StormWindowGlass", (2.8, 2.58, 5.3), (2.72, 0.06, 1.52), glass)
        bpy.ops.object.light_add(type="AREA", location=(2.8, -1.5, 6.0))
        lightning = bpy.context.object
        lightning.name = "StormLightning"
        lightning.data.energy = 2400
        lightning.data.color = (0.35, 0.58, 1.0)
        lightning.data.keyframe_insert(data_path="energy", frame=1)
        lightning.data.energy = 100
        lightning.data.keyframe_insert(data_path="energy", frame=max(2, frames // 2))
    if "falling roof beam" in elements or "fallen beam" in elements:
        beam = cube("FallingRoofBeam", (2.4, -0.8, 4.5), (5.0, 0.42, 0.42), wood)
        beam.rotation_euler[1] = -0.12
        beam.keyframe_insert(data_path="location", frame=1)
        beam.location.z = 2.1
        beam.rotation_euler[1] = 0.72
        beam.keyframe_insert(data_path="location", frame=frames)
        beam.keyframe_insert(data_path="rotation_euler", frame=frames)
    if "handwritten note" in elements:
        cube("GrandfatherLetter", (1.5, -0.75, 2.9), (1.05, 0.06, 0.72), paper)
        for row in range(3):
            cube(f"LetterInkLine{row}", (1.5, -0.80, 3.08 - row * 0.16),
                 (0.72 - row * 0.08, 0.018, 0.025), bronze)
    if "mother and son embrace" in elements:
        cube("GoldenMemoryHalo", (0.0, 0.4, 3.0), (3.6, 0.12, 3.2), gold)
    if "small brass key" in elements:
        key_head = bpy.ops.mesh.primitive_torus_add(major_radius=0.16, minor_radius=0.045,
                                                    location=(-0.7, -0.92, 1.45))
        key_ring = bpy.context.object
        key_ring.name = "BrassKeyRing"
        key_ring.data.materials.append(gold)
        shaft = cube("BrassKeyShaft", (-0.35, -0.92, 1.45), (0.52, 0.075, 0.075), gold)
        tooth = cube("BrassKeyTooth", (-0.18, -0.92, 1.36), (0.10, 0.075, 0.16), gold)
    if "old family photographs" in elements or "photo collage" in elements or "old photograph" in elements:
        for index, x in enumerate((-2.5, 0.0, 2.5)):
            frame = cube(f"FamilyPhotoFrame{index}", (x, 2.55, 4.0), (1.45, 0.12, 1.55), bronze)
            image = cube(f"FamilyPhotoImage{index}", (x, 2.46, 4.0), (1.20, 0.045, 1.30), paper)
    if "staircase" in elements or "long staircase" in elements or "boy sprinting downstairs" in elements:
        for step in range(7):
            cube(f"AtticStair_{step}", (-3.8 + step * 0.72, -1.0 + step * 0.22,
                 0.18 + step * 0.24), (1.15, 1.35, 0.22), wood)
    if "rain across window" in elements or "storm through skylight" in elements:
        for index in range(24):
            x = -3.2 + (index % 8) * 0.9
            z = 3.1 + (index // 8) * 0.62
            drop = cube(f"RainDrop_{index}", (x, 2.25, z), (0.025, 0.045, 0.30), glass)
            drop.keyframe_insert(data_path="location", frame=1)
            drop.location.z -= 0.55
            drop.keyframe_insert(data_path="location", frame=frames)
    if "empty doorway" in elements:
        for x in (-1.0, 1.0):
            cube(f"DoorFrameSide_{x}", (x, 3.0, 2.0), (0.16, 0.25, 4.0), wood)
        cube("DoorFrameTop", (0.0, 3.0, 3.95), (2.15, 0.25, 0.16), wood)
    if "watch face" in elements or "Noah turning crown" in elements:
        crown = cube("PocketWatchCrown", (1.35, -0.30, 2.67), (0.18, 0.16, 0.20), bronze)
        crown.rotation_euler[1] = 0.2
    if "grandfather holding baby" in elements or "grandfather memory silhouette" in elements:
        grey = material("GrandfatherSilverHair", (0.62, 0.65, 0.68))
        elder_skin = material("GrandfatherSkin", (0.58, 0.38, 0.27))
        elder_clothes = material("GrandfatherSandCardigan", (0.58, 0.43, 0.27))
        character("Grandfather", 2.5, elder_clothes, elder_skin, frames, False)
        cube("GrandfatherSilverHairCap", (2.5, 0.03, 3.02), (0.84, 0.76, 0.24), grey)


def render_in_blender(story_path: Path, scene_index: int, output: Path, profile: str = "production") -> None:
    story = json.loads(story_path.read_text(encoding="utf-8"))
    item = story["scenes"][scene_index]
    fps = int(story.get("format", {}).get("fps", 30))
    profiles = {"production": (900, 1600, 48), "preview": (540, 960, 8)}
    if profile not in profiles:
        raise ValueError(f"Unknown render profile: {profile}")
    width, height, samples = profiles[profile]
    frames = max(2, round(float(item["duration_sec"]) * fps))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    available_engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    preferred_engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in available_engines else "BLENDER_EEVEE"
    if preferred_engine not in available_engines:
        raise RuntimeError(f"No supported Eevee engine in this Blender build: {sorted(available_engines)}")
    scene.render.engine = preferred_engine
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    else:
        raise RuntimeError("This Blender Eevee build does not expose the required render-sample setting")
    print(f"Render profile={profile} resolution={width}x{height} samples={samples} fps={fps}", flush=True)
    scene.frame_start, scene.frame_end = 1, frames
    # Blender 5 removed FFmpeg from ImageSettings.file_format. Render a PNG
    # sequence (supported across Blender versions), then encode with system FFmpeg.
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    floor = material("MidnightSandstone", (0.11, 0.095, 0.085))
    wall = material("AtticWood", (0.23, 0.13, 0.075))
    outfit = material("NoahTeal", (0.035, 0.30, 0.34))
    skin = material("WarmSkin", (0.55, 0.31, 0.19))
    bronze = material("AgedBronze", (0.32, 0.17, 0.055), 0.72, 0.24)
    gold = material("ClockGold", (0.95, 0.64, 0.18), 0.65, 0.2)
    mother_outfit = material("MotherRed", (0.38, 0.055, 0.075))
    cube("Ground", (0, 0, -0.25), (16, 16, 0.5), floor)
    cube("AtticBackWall", (0, 3.8, 3.5), (15, 0.4, 8), wall)
    for x in range(-6, 7, 2):
        cube("AtticBeam", (x, 2.9, 6.5), (0.22, 1.6, 0.22), bronze)
    energetic = any(word in " ".join(item["visual_elements"]).lower()
                    for word in ("sprint", "falling", "reaching", "running"))
    character("Noah", -1.0, outfit, skin, frames, energetic)
    if scene_index >= 6:
        character("Mother", 1.2, mother_outfit, skin, frames, False)
    create_watch(bronze, gold, frames)
    story_props(item, bronze, gold, frames)
    if item["camera_angle"] == "flashback_grid":
        photo = material("MemorySepia", (0.65, 0.48, 0.27))
        for idx, x in enumerate((-2.2, 0.0, 2.2)):
            cube(f"MemoryFrame{idx}", (x, -0.8, 4.3), (1.65, 0.12, 1.8), bronze)
            cube(f"MemoryPhoto{idx}", (x, -0.9, 4.3), (1.42, 0.06, 1.55), photo)
    # Story-motivated floating dust / rewind particles, animated across the beat.
    particle_mat = material("GoldenParticles", (1.0, 0.63, 0.12), 0.2, 0.3)
    for idx in range(18):
        x = ((idx % 6) - 2.5) * 0.55
        z = 1.3 + (idx // 6) * 0.65
        particle = cube(f"Particle{idx}", (x, -0.55, z), (0.055, 0.055, 0.055), particle_mat)
        particle.location.x += 0.6
        particle.keyframe_insert(data_path="location", frame=1)
        particle.location.x -= 1.2
        particle.location.z += 0.25
        particle.keyframe_insert(data_path="location", frame=frames)
    setup_world(scene, item["lighting_preset"])
    camera_for(scene, item["camera_angle"], frames)
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which(os.getenv("FFMPEG_BIN", "ffmpeg"))
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to encode the rendered PNG sequence")
    with tempfile.TemporaryDirectory(prefix=f"{output.stem}_frames_", dir=output.parent) as frame_dir:
        scene.render.filepath = str(Path(frame_dir) / "frame_")
        scene.render.use_file_extension = True
        bpy.ops.render.render(animation=True)
        first_frame = Path(frame_dir) / "frame_0001.png"
        if not first_frame.exists():
            raise RuntimeError(f"Blender produced no PNG frames in {frame_dir}")
        command = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(fps), "-i", str(Path(frame_dir) / "frame_%04d.png"),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", str(output),
        ]
        subprocess.run(command, check=True)
    if not output.exists() or output.stat().st_size == 0:
        raise RuntimeError(f"FFmpeg did not produce scene clip: {output}")


def render_scene(story_path: Path, scene_index: int, output: Path, profile: str = "production") -> None:
    if bpy is not None:
        render_in_blender(story_path, scene_index, output, profile)
        return
    blender = shutil.which(os.getenv("BLENDER_BIN", "blender"))
    if not blender:
        raise RuntimeError("Blender is required for genuine 3D rendering; no static-image fallback is permitted")
    command = [blender, "--background", "--python", str(Path(__file__).resolve()),
               "--", "--story", str(story_path.resolve()), "--scene-index", str(scene_index),
               "--output", str(output.resolve()), "--profile", profile]
    subprocess.run(command, check=True)
    rendered = output if output.exists() else output.with_suffix(".mp4")
    if not rendered.exists() or rendered.stat().st_size == 0:
        raise RuntimeError(f"Blender subprocess returned without a valid scene clip: {rendered}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story", type=Path, default=Path("story.json"))
    parser.add_argument("--scene-index", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("output/story_run/renders"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--profile", choices=("preview", "production"), default="production")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    story = json.loads(args.story.read_text(encoding="utf-8"))
    indices = [args.scene_index] if args.scene_index is not None else list(range(len(story["scenes"])))
    for index in indices:
        if index < 0 or index >= len(story["scenes"]):
            raise IndexError(f"Scene index {index} is outside story.json")
        scene_id = story["scenes"][index]["scene_id"]
        target = args.output or (args.output_dir / f"{scene_id}.mp4")
        render_scene(args.story, index, target, args.profile)
        print(f"Rendered {scene_id}: {target}")


if __name__ == "__main__":
    main()
