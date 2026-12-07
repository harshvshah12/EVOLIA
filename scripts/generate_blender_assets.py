"""Headless Blender 5.3 Anatomical Rigged Humanoid, PBR Texture & Environmental Asset Generator for EVOLIA.

Generates UV-mapped, normal-mapped, skeletally rigged (Armature + smooth skin weights + 7 NLA AnimationClips)
evolutionary hominid stages (0..4) plus realistic botanical trees, bushes, boulders, shelters, temples, and coastal boats.
"""
from __future__ import annotations

import math
import os
import sys
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "public", "models"))
os.makedirs(OUT_DIR, exist_ok=True)


# =========================================================================
# SCENE CLEANUP & DETERMINISTIC PROCEDURAL PBR TEXTURE GENERATOR
# =========================================================================

def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.actions, bpy.data.images, bpy.data.textures):
        for block in list(col):
            if block.users == 0:
                try:
                    col.remove(block)
                except Exception:
                    pass


def _periodic_value_noise(rng: np.random.Generator, size: int, grid: int) -> np.ndarray:
    coarse = rng.random((grid, grid), dtype=np.float32)
    coords = np.linspace(0.0, grid, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % grid
    i1 = (i0 + 1) % grid
    f = coords - np.floor(coords)
    u = f * f * (3.0 - 2.0 * f)
    c00 = coarse[i0[:, None], i0[None, :]]
    c10 = coarse[i0[:, None], i1[None, :]]
    c01 = coarse[i1[:, None], i0[None, :]]
    c11 = coarse[i1[:, None], i1[None, :]]
    top = c00 * (1.0 - u[None, :]) + c10 * u[None, :]
    bot = c01 * (1.0 - u[None, :]) + c11 * u[None, :]
    return top * (1.0 - u[:, None]) + bot * u[:, None]


def _make_fbm_2d(seed: int, size: int = 128, octaves: int = 4, base_grid: int = 8, stretch_x: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    freq = base_grid
    for _ in range(octaves):
        n = _periodic_value_noise(rng, size, max(2, int(freq)))
        if stretch_x > 1.01:
            # Blend horizontal smoothing for bark/wood/fur streaks
            roll = (n + np.roll(n, 1, axis=0) + np.roll(n, -1, axis=0)) / 3.0
            n = roll
        acc += n * amp
        norm += amp
        amp *= 0.5
        freq *= 2
    acc /= max(norm, 1e-6)
    mn, mx = float(acc.min()), float(acc.max())
    if mx - mn > 1e-6:
        acc = (acc - mn) / (mx - mn)
    return acc


def _height_to_normal_rgba(height_map: np.ndarray, strength: float = 2.0) -> np.ndarray:
    h, w = height_map.shape
    dx = (np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)) * strength
    dy = (np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height_map)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = nx * inv_len * 0.5 + 0.5
    rgba[..., 1] = ny * inv_len * 0.5 + 0.5
    rgba[..., 2] = nz * inv_len * 0.5 + 0.5
    return rgba


def _numpy_to_bpy_image(name: str, rgba: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    img.pack()
    return img


def make_pbr_material(
    name: str,
    base_rgb: Tuple[float, float, float],
    dark_rgb: Tuple[float, float, float],
    roughness: float = 0.55,
    metallic: float = 0.0,
    normal_strength: float = 1.4,
    seed: int = 1,
    streak_vertical: bool = False,
    emission_rgb: Optional[Tuple[float, float, float]] = None,
    emission_strength: float = 0.0,
    tex_size: int = 128,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return mat

    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission_rgb and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    # Generate deterministic albedo + normal maps
    hm = _make_fbm_2d(seed, size=tex_size, octaves=4, base_grid=6, stretch_x=(3.0 if streak_vertical else 1.0))
    if streak_vertical:
        # Add fine longitudinal grooves
        cols = np.sin(np.linspace(0, 18 * math.pi, tex_size, dtype=np.float32))[None, :] * 0.12
        hm = np.clip(hm + cols, 0.0, 1.0)

    albedo_rgba = np.ones((tex_size, tex_size, 4), dtype=np.float32)
    for c in range(3):
        albedo_rgba[..., c] = dark_rgb[c] * (1.0 - hm) + base_rgb[c] * hm

    img_col = _numpy_to_bpy_image(f"{name}_albedo", albedo_rgba, colorspace="sRGB")
    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = img_col
    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_strength > 0.05:
        norm_rgba = _height_to_normal_rgba(hm, strength=normal_strength)
        img_norm = _numpy_to_bpy_image(f"{name}_normal", norm_rgba, colorspace="Non-Color")
        tex_norm = nt.nodes.new("ShaderNodeTexImage")
        tex_norm.image = img_norm
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.65
        nt.links.new(tex_norm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# =========================================================================
# ANATOMICAL MULTI-RING LOFT & AUTOMATIC UV / BONE WEIGHT BUILDER
# =========================================================================

def _loft_tube(
    bm: bmesh.types.BMesh,
    rings: List[Tuple[Vector, Vector, float, float, float]],
    segs: int = 12,
    cap_start: bool = True,
    cap_end: bool = True,
    mat_idx: int = 0,
    noise_amp: float = 0.0,
    seed: int = 0,
) -> List[bmesh.types.BMVert]:
    """Loft a smooth anatomical mesh along a sequence of (center, tangent, rx, ry, twist) stations."""
    rng = np.random.default_rng(seed)
    all_rings: List[List[bmesh.types.BMVert]] = []
    up_ref = Vector((0.0, 1.0, 0.0))

    for r_i, (center, tangent, rx, ry, _tw) in enumerate(rings):
        t = tangent.normalized()
        if abs(t.dot(up_ref)) > 0.94:
            up_ref = Vector((1.0, 0.0, 0.0))
        side = t.cross(up_ref).normalized()
        fwd = side.cross(t).normalized()
        ring_verts: List[bmesh.types.BMVert] = []
        for s_i in range(segs):
            ang = 2.0 * math.pi * (s_i / segs)
            jitter = 1.0 + (float(rng.uniform(-noise_amp, noise_amp)) if noise_amp > 0 else 0.0)
            offset = (side * math.cos(ang) * rx + fwd * math.sin(ang) * ry) * jitter
            v = bm.verts.new(center + offset)
            ring_verts.append(v)
        all_rings.append(ring_verts)

    uv_layer = bm.loops.layers.uv.verify()
    n_rings = len(all_rings)
    for r_i in range(n_rings - 1):
        v0_u = r_i / max(1, n_rings - 1)
        v1_u = (r_i + 1) / max(1, n_rings - 1)
        ring_a = all_rings[r_i]
        ring_b = all_rings[r_i + 1]
        for s_i in range(segs):
            s_next = (s_i + 1) % segs
            f = bm.faces.new((ring_a[s_i], ring_a[s_next], ring_b[s_next], ring_b[s_i]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = s_i / segs
            u1 = (s_i + 1) / segs
            uvs = [(u0, v0_u), (u1, v0_u), (u1, v1_u), (u0, v1_u)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    if cap_start and all_rings:
        f = bm.faces.new(list(reversed(all_rings[0])))
        f.material_index = mat_idx
        f.smooth = True
    if cap_end and all_rings:
        f = bm.faces.new(all_rings[-1])
        f.material_index = mat_idx
        f.smooth = True

    return [v for r in all_rings for v in r]


def _closest_segment_t(p: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
    ab = b - a
    ab_len2 = ab.length_squared
    if ab_len2 < 1e-8:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab_len2))
    closest = a + ab * t
    return (p - closest).length, t


def _export_glb(objects: List[bpy.types.Object], filename: str, anim_mode: str = "NLA_TRACKS") -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        if obj and obj.name in bpy.data.objects:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    out_path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_texcoords=True,
        export_tangents=True,
        export_image_format="WEBP",
        export_animations=(anim_mode != "NONE"),
        export_animation_mode=anim_mode if anim_mode != "NONE" else "ACTIONS",
        export_skins=True,
        export_bake_animation=(anim_mode != "NONE"),
        export_nla_strips=(anim_mode == "NLA_TRACKS"),
        export_anim_single_armature=True,
    )
    print(f"Exported {out_path} ({os.path.getsize(out_path)} bytes)")


# =========================================================================
# ANATOMICAL RIGGED HUMANOID / EVOLUTIONARY STAGES 0..4
# =========================================================================

def _spine_pos(z0: float, pitch: float, s: float) -> Vector:
    # Blender coordinates: +Y is forward, +Z is up
    return Vector((0.0, math.sin(pitch) * s, z0 + math.cos(pitch) * s))


def _set_bone_rot(pbone: bpy.types.PoseBone, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> None:
    pbone.rotation_mode = "XYZ"
    pbone.rotation_euler = Euler((rx, ry, rz), "XYZ")
    pbone.keyframe_insert(data_path="rotation_euler")


def _push_nla_action(arm_obj: bpy.types.Object, action_name: str, fps_frames: int, build_fn) -> None:
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=action_name)
    arm_obj.animation_data.action = act
    # Reset all pose bones cleanly before recording clip
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        pb.location = Vector((0.0, 0.0, 0.0))

    build_fn(arm_obj.pose.bones)

    track = arm_obj.animation_data.nla_tracks.new()
    track.name = action_name
    strip = track.strips.new(action_name, 1, act)
    strip.action_frame_start = 1
    strip.action_frame_end = fps_frames
    arm_obj.animation_data.action = None


def build_rigged_evo_stage(stage: int) -> None:
    clear_scene()

    # Stage anatomy parameters: quadruped -> knuckle primate -> australopith -> erectus -> sapient
    spine_pitches = {0: 1.28, 1: 0.84, 2: 0.40, 3: 0.08, 4: 0.0}
    hip_heights = {0: 0.42, 1: 0.56, 2: 0.72, 3: 0.88, 4: 0.94}
    torso_lengths = {0: 0.74, 1: 0.70, 2: 0.66, 3: 0.66, 4: 0.68}
    shoulder_widths = {0: 0.21, 1: 0.26, 2: 0.24, 3: 0.24, 4: 0.25}
    arm_lengths = {0: 0.44, 1: 0.64, 2: 0.58, 3: 0.56, 4: 0.58}
    leg_lengths = {0: 0.42, 1: 0.52, 2: 0.68, 3: 0.84, 4: 0.90}

    pitch = spine_pitches[stage]
    hip_z = hip_heights[stage]
    t_len = torso_lengths[stage]
    sh_w = shoulder_widths[stage]
    arm_l = arm_lengths[stage]
    leg_l = leg_lengths[stage]

    # Materials (named cleanly so React Three Fiber Three.js matches "body", "accent", "eye")
    m_body = make_pbr_material(
        "Body",
        base_rgb=(0.94, 0.91, 0.88) if stage >= 2 else (0.88, 0.84, 0.80),
        dark_rgb=(0.76, 0.72, 0.68),
        roughness=0.58 if stage <= 1 else 0.46,
        normal_strength=1.5 if stage <= 1 else 0.7,
        seed=10 + stage,
        streak_vertical=(stage <= 1),
    )
    m_accent = make_pbr_material(
        "Accent",
        base_rgb=(0.62, 0.56, 0.48),
        dark_rgb=(0.42, 0.36, 0.30),
        roughness=0.78,
        normal_strength=1.3,
        seed=40 + stage,
    )
    m_eye = make_pbr_material(
        "Eye",
        base_rgb=(0.14, 0.16, 0.18),
        dark_rgb=(0.04, 0.05, 0.06),
        roughness=0.08,
        metallic=0.1,
        normal_strength=0.0,
        seed=70,
        emission_rgb=(0.75, 0.85, 0.90),
        emission_strength=0.18,
    )
    m_brass = make_pbr_material(
        "BrassOrnament",
        base_rgb=(0.86, 0.68, 0.32),
        dark_rgb=(0.56, 0.40, 0.16),
        roughness=0.28,
        metallic=0.82,
        normal_strength=0.6,
        seed=88,
    )

    # Key anatomical landmarks along spine & limbs
    p_pelvis = Vector((0.0, 0.0, hip_z))
    p_lumbar = _spine_pos(hip_z, pitch, t_len * 0.35)
    p_chest = _spine_pos(hip_z, pitch, t_len * 0.78)
    p_shoulder_mid = _spine_pos(hip_z, pitch, t_len * 0.92)
    p_neck_base = _spine_pos(hip_z, pitch * 0.85, t_len * 1.02)
    p_head = p_neck_base + Vector((0.0, math.sin(pitch * 0.35) * 0.14, 0.18))

    mesh_data = bpy.data.meshes.new(f"EvoMesh_{stage}")
    mesh_obj = bpy.data.objects.new(f"EvoCharacter_{stage}", mesh_data)
    bpy.context.collection.objects.link(mesh_obj)
    for m in (m_body, m_accent, m_eye, m_brass):
        mesh_obj.data.materials.append(m)

    bm = bmesh.new()
    s_dir = (p_chest - p_pelvis).normalized()

    # 1. Continuous Pelvis -> Waist -> Ribcage -> Neck loft (material 0 = Body)
    torso_rings = [
        (p_pelvis + Vector((0, 0, -0.09)), s_dir, 0.15, 0.12, 0.0),
        (p_pelvis + Vector((0, 0, 0.02)), s_dir, 0.17, 0.13, 0.0),
        (p_lumbar, s_dir, 0.14, 0.12, 0.0),
        (p_pelvis.lerp(p_chest, 0.65), s_dir, 0.19, 0.15, 0.0),
        (p_chest, s_dir, sh_w * 0.88, 0.16, 0.0),
        (p_shoulder_mid, s_dir, sh_w * 0.96, 0.14, 0.0),
        (p_neck_base, Vector((0, math.sin(pitch * 0.4), math.cos(pitch * 0.4))), 0.068, 0.068, 0.0),
        (p_head + Vector((0, 0, -0.06)), Vector((0, 0, 1)), 0.062, 0.065, 0.0),
    ]
    _loft_tube(bm, torso_rings, segs=14, cap_start=True, cap_end=False, mat_idx=0)

    # 2. Sculpted Cranium + Brow + Jawline (upright orientation regardless of spine pitch!)
    jaw_fwd = 0.08 if stage == 0 else (0.04 if stage == 1 else 0.015)
    head_rings = [
        (p_head + Vector((0, jaw_fwd * 0.4, -0.07)), Vector((0, 0, 1)), 0.072, 0.085, 0),
        (p_head + Vector((0, jaw_fwd * 0.7, -0.01)), Vector((0, 0, 1)), 0.098, 0.118 + jaw_fwd * 0.5, 0),
        (p_head + Vector((0, jaw_fwd * 0.3, 0.06)), Vector((0, 0, 1)), 0.105, 0.122 + jaw_fwd * 0.25, 0),
        (p_head + Vector((0, -0.01, 0.13)), Vector((0, 0, 1)), 0.096, 0.112, 0),
        (p_head + Vector((0, -0.01, 0.18)), Vector((0, 0, 1)), 0.055, 0.065, 0),
    ]
    _loft_tube(bm, head_rings, segs=14, cap_start=True, cap_end=True, mat_idx=0)

    # Eyes recessed slightly under brow ridge
    eye_y = p_head.y + 0.105 + jaw_fwd * 0.55
    eye_z = p_head.z + 0.032
    for sx in (-1, 1):
        res_eye = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.024)
        for v in res_eye["verts"]:
            v.co += Vector((sx * 0.044, eye_y, eye_z))
            for f in v.link_faces:
                f.material_index = 2
                f.smooth = True

    # 3. Woven Hide / Tunic Wrap for evolved hominids (Stage 2..4 -> Accent material 1)
    if stage >= 2:
        tunic_top = p_lumbar if stage == 2 else p_chest
        tunic_bot = p_pelvis + Vector((0, 0, -0.11))
        tunic_dir = (tunic_top - tunic_bot).normalized()
        tunic_rings = [
            (tunic_bot, tunic_dir, 0.175, 0.145, 0),
            (p_pelvis + Vector((0, 0, 0.02)), tunic_dir, 0.182, 0.145, 0),
            (p_lumbar, tunic_dir, 0.155, 0.132, 0),
        ]
        if stage >= 3:
            tunic_rings.append((p_chest, tunic_dir, sh_w * 0.91, 0.168, 0))
        _loft_tube(bm, tunic_rings, segs=14, cap_start=False, cap_end=True, mat_idx=1)

    if stage == 4:
        # Subtle carved bronze headband / philosopher crown
        hb_rings = [
            (p_head + Vector((0, 0.0, 0.085)), Vector((0, 0, 1)), 0.108, 0.125, 0),
            (p_head + Vector((0, 0.0, 0.112)), Vector((0, 0, 1)), 0.106, 0.122, 0),
        ]
        _loft_tube(bm, hb_rings, segs=16, cap_start=False, cap_end=False, mat_idx=3)

    # 4. Articulated Limbs (Continuous shoulder -> bicep -> elbow -> forearm -> hand & thigh -> knee -> calf -> foot)
    bone_segments: Dict[str, Tuple[Vector, Vector]] = {
        "Pelvis": (p_pelvis + Vector((0, 0, -0.05)), p_lumbar),
        "Spine": (p_lumbar, p_chest),
        "Chest": (p_chest, p_neck_base),
        "Head": (p_neck_base, p_head + Vector((0, 0, 0.16))),
    }

    arm_reach_y = 0.30 if stage == 0 else (0.16 if stage == 1 else 0.05)
    for sx, side in ((-1, "L"), (1, "R")):
        p_sh = p_shoulder_mid + Vector((sx * sh_w, 0.0, -0.02))
        p_el = p_sh + Vector((sx * 0.04, arm_reach_y * 0.55 - 0.03, -arm_l * 0.48))
        p_wr = p_el + Vector((sx * 0.01, arm_reach_y * 0.55 + 0.04, -arm_l * 0.46))
        p_hd = p_wr + Vector((0.0, 0.03, -0.09))

        bone_segments[f"UpperArm.{side}"] = (p_sh, p_el)
        bone_segments[f"Forearm.{side}"] = (p_el, p_wr)
        bone_segments[f"Hand.{side}"] = (p_wr, p_hd)

        d_u = (p_el - p_sh).normalized()
        d_f = (p_wr - p_el).normalized()
        d_h = (p_hd - p_wr).normalized()
        arm_rings = [
            (p_sh, d_u, 0.068, 0.068, 0),
            (p_sh.lerp(p_el, 0.45), d_u, 0.056, 0.060, 0),
            (p_el, (d_u + d_f).normalized(), 0.044, 0.045, 0),
            (p_el.lerp(p_wr, 0.35), d_f, 0.046, 0.048, 0),
            (p_wr, d_f, 0.033, 0.030, 0),
            (p_hd, d_h, 0.036, 0.022, 0),
        ]
        _loft_tube(bm, arm_rings, segs=10, cap_start=True, cap_end=True, mat_idx=0)

        # Legs (anatomical hip -> thigh -> knee -> calf -> ankle -> arched foot)
        p_hip = Vector((sx * 0.11, 0.0, hip_z - 0.02))
        knee_y = 0.14 if stage <= 1 else (0.07 if stage == 2 else 0.025)
        p_kn = Vector((sx * 0.115, knee_y, hip_z * 0.54))
        p_an = Vector((sx * 0.11, -0.02, 0.08))
        p_ft = Vector((sx * 0.11, 0.13, 0.04))

        bone_segments[f"Thigh.{side}"] = (p_hip, p_kn)
        bone_segments[f"Shin.{side}"] = (p_kn, p_an)
        bone_segments[f"Foot.{side}"] = (p_an, p_ft)

        d_th = (p_kn - p_hip).normalized()
        d_sh = (p_an - p_kn).normalized()
        d_ft = (p_ft - p_an).normalized()
        leg_rings = [
            (p_hip, d_th, 0.082, 0.086, 0),
            (p_hip.lerp(p_kn, 0.5), d_th, 0.072, 0.076, 0),
            (p_kn, (d_th + d_sh).normalized(), 0.055, 0.058, 0),
            (p_kn.lerp(p_an, 0.35), d_sh, 0.058, 0.062, 0),
            (p_an, d_sh, 0.040, 0.042, 0),
            (p_an.lerp(p_ft, 0.55), d_ft, 0.044, 0.036, 0),
            (p_ft, d_ft, 0.038, 0.024, 0),
        ]
        _loft_tube(bm, leg_rings, segs=10, cap_start=True, cap_end=True, mat_idx=0)

    # 5. Articulated Tail for Basal Stages 0..1
    if stage <= 1:
        t_len_tail = 0.58 if stage == 0 else 0.34
        p_t0 = Vector((0.0, -0.08, hip_z + 0.02))
        p_t1 = p_t0 + Vector((0.0, -t_len_tail * 0.55, 0.06))
        p_t2 = p_t1 + Vector((0.0, -t_len_tail * 0.45, -0.10))
        bone_segments["Tail"] = (p_t0, p_t2)
        d_tail = (p_t1 - p_t0).normalized()
        _loft_tube(
            bm,
            [(p_t0, d_tail, 0.046, 0.046, 0), (p_t1, (p_t2 - p_t1).normalized(), 0.032, 0.032, 0), (p_t2, (p_t2 - p_t1).normalized(), 0.014, 0.014, 0)],
            segs=8,
            cap_start=True,
            cap_end=True,
            mat_idx=0,
        )

    _ensure_uv_triangulate(bm, do_triangulate=False)
    bm.to_mesh(mesh_data)
    bm.free()

    # Smooth organic subdivision modifier (+1 level cleanly keeps mesh crisp at ~2,100 tris)
    sub = mesh_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    tri = mesh_obj.modifiers.new(name="Triangulate", type="TRIANGULATE")
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.modifier_apply(modifier=sub.name)
    bpy.ops.object.modifier_apply(modifier=tri.name)

    # Create Real Blender Armature & Hierarchical Bone Rig
    arm_data = bpy.data.armatures.new(f"EvoRig_{stage}")
    arm_obj = bpy.data.objects.new(f"EvoArmature_{stage}", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    created_bones: Dict[str, bpy.types.EditBone] = {}
    for bname, (head_co, tail_co) in bone_segments.items():
        b = eb.new(bname)
        b.head = head_co
        b.tail = tail_co if (tail_co - head_co).length > 0.02 else head_co + Vector((0, 0, 0.05))
        created_bones[bname] = b

    # Wire anatomical parenting
    created_bones["Spine"].parent = created_bones["Pelvis"]
    created_bones["Chest"].parent = created_bones["Spine"]
    created_bones["Head"].parent = created_bones["Chest"]
    if "Tail" in created_bones:
        created_bones["Tail"].parent = created_bones["Pelvis"]
    for side in ("L", "R"):
        created_bones[f"UpperArm.{side}"].parent = created_bones["Chest"]
        created_bones[f"Forearm.{side}"].parent = created_bones[f"UpperArm.{side}"]
        created_bones[f"Hand.{side}"].parent = created_bones[f"Forearm.{side}"]
        created_bones[f"Thigh.{side}"].parent = created_bones["Pelvis"]
        created_bones[f"Shin.{side}"].parent = created_bones[f"Thigh.{side}"]
        created_bones[f"Foot.{side}"].parent = created_bones[f"Shin.{side}"]

    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign smooth blended inverse-distance skin weights for every vertex onto the Armature
    mesh_obj.parent = arm_obj
    arm_mod = mesh_obj.modifiers.new(name="ArmatureRig", type="ARMATURE")
    arm_mod.object = arm_obj

    vgroups = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_segments}
    for v in mesh_obj.data.vertices:
        co = v.co
        # Compute distance to every bone segment; take top 2 closest bones with soft inverse-power blend
        dists = []
        for bname, (a, b) in bone_segments.items():
            d, _t = _closest_segment_t(co, a, b)
            dists.append((d, bname))
        dists.sort(key=lambda x: x[0])
        top = dists[:2]
        w0 = 1.0 / ((top[0][0] + 0.025) ** 2.4)
        w1 = 1.0 / ((top[1][0] + 0.025) ** 2.4) if len(top) > 1 else 0.0
        tot = w0 + w1
        vgroups[top[0][1]].add([v.index], w0 / tot, "REPLACE")
        if len(top) > 1 and (w1 / tot) > 0.04:
            vgroups[top[1][1]].add([v.index], w1 / tot, "ADD")

    # =========================================================================
    # AUTHOR 7 MULTI-FRAME ANATOMICAL SKELETAL ANIMATION CLIPS (NLA TRACKS)
    # =========================================================================
    scene = bpy.context.scene
    scene.render.fps = 24

    def anim_idle(pb):
        for f, chest_x, head_y, head_z, arm_x in [
            (1, 0.0, 0.0, 0.0, 0.02),
            (16, 0.04, 0.06, 0.14, 0.06),
            (32, -0.02, -0.05, -0.12, 0.01),
            (48, 0.0, 0.0, 0.0, 0.02),
        ]:
            scene.frame_set(f)
            _set_bone_rot(pb["Chest"], rx=chest_x)
            _set_bone_rot(pb["Head"], rx=head_y * 0.4, rz=head_z)
            _set_bone_rot(pb["UpperArm.L"], rx=arm_x)
            _set_bone_rot(pb["UpperArm.R"], rx=-arm_x)
            if "Tail" in pb:
                _set_bone_rot(pb["Tail"], rz=head_z * 1.4)

    def anim_walk(pb):
        stride = 0.55 if stage >= 2 else 0.44
        for f, ph in [(1, 0.0), (9, math.pi * 0.5), (17, math.pi), (25, math.pi * 1.5), (33, math.pi * 2.0)]:
            scene.frame_set(f)
            s = math.sin(ph)
            c = math.cos(ph)
            _set_bone_rot(pb["Pelvis"], rz=0.07 * s, rx=0.04 * abs(c))
            _set_bone_rot(pb["Chest"], rz=-0.10 * s)
            _set_bone_rot(pb["Thigh.L"], rx=stride * s)
            _set_bone_rot(pb["Thigh.R"], rx=-stride * s)
            # Natural knee flexion when leg swings forward
            _set_bone_rot(pb["Shin.L"], rx=max(0.0, -0.65 * c) + 0.08)
            _set_bone_rot(pb["Shin.R"], rx=max(0.0, 0.65 * c) + 0.08)
            _set_bone_rot(pb["UpperArm.L"], rx=-stride * 0.72 * s)
            _set_bone_rot(pb["UpperArm.R"], rx=stride * 0.72 * s)
            _set_bone_rot(pb["Forearm.L"], rx=0.35 + max(0.0, 0.35 * s))
            _set_bone_rot(pb["Forearm.R"], rx=0.35 + max(0.0, -0.35 * s))
            if "Tail" in pb:
                _set_bone_rot(pb["Tail"], rz=0.22 * s, rx=0.10 * c)

    def anim_work(pb):
        for f, sp_x, a_rx, f_rx in [
            (1, 0.25, 0.75, 0.65),
            (8, 0.12, 1.55, 0.85),
            (15, 0.42, 0.45, 0.35),
            (22, 0.18, 1.35, 0.80),
            (29, 0.25, 0.75, 0.65),
        ]:
            scene.frame_set(f)
            _set_bone_rot(pb["Spine"], rx=-sp_x)
            _set_bone_rot(pb["UpperArm.R"], rx=a_rx)
            _set_bone_rot(pb["Forearm.R"], rx=f_rx)
            _set_bone_rot(pb["UpperArm.L"], rx=a_rx * 0.6)
            _set_bone_rot(pb["Forearm.L"], rx=f_rx * 0.7)
            _set_bone_rot(pb["Head"], rx=-0.18)

    def anim_eat(pb):
        for f, hd_x, a_rx, f_rx in [
            (1, -0.15, 0.45, 0.55),
            (10, -0.05, 0.95, 1.35),
            (18, -0.25, 0.85, 1.25),
            (28, -0.15, 0.45, 0.55),
        ]:
            scene.frame_set(f)
            _set_bone_rot(pb["Spine"], rx=-0.18)
            _set_bone_rot(pb["Head"], rx=hd_x)
            _set_bone_rot(pb["UpperArm.R"], rx=a_rx)
            _set_bone_rot(pb["Forearm.R"], rx=f_rx)

    def anim_pray(pb):
        for f, k_bend, arm_lift, sp_x in [
            (1, 0.35, 1.45, -0.12),
            (20, 0.45, 1.95, 0.14),
            (40, 0.35, 1.45, -0.12),
        ]:
            scene.frame_set(f)
            _set_bone_rot(pb["Thigh.L"], rx=k_bend)
            _set_bone_rot(pb["Thigh.R"], rx=k_bend)
            _set_bone_rot(pb["Shin.L"], rx=-k_bend * 1.4)
            _set_bone_rot(pb["Shin.R"], rx=-k_bend * 1.4)
            _set_bone_rot(pb["Spine"], rx=sp_x)
            _set_bone_rot(pb["Head"], rx=0.22)
            _set_bone_rot(pb["UpperArm.L"], rx=arm_lift, ry=0.35)
            _set_bone_rot(pb["UpperArm.R"], rx=arm_lift, ry=-0.35)

    def anim_magic(pb):
        for f, a_lift, sp_roll in [(1, 1.35, -0.08), (18, 2.05, 0.10), (36, 1.35, -0.08)]:
            scene.frame_set(f)
            _set_bone_rot(pb["Chest"], rx=0.14, ry=sp_roll)
            _set_bone_rot(pb["UpperArm.L"], rx=a_lift, ry=0.55)
            _set_bone_rot(pb["UpperArm.R"], rx=a_lift, ry=-0.55)
            _set_bone_rot(pb["Forearm.L"], rx=0.45)
            _set_bone_rot(pb["Forearm.R"], rx=0.45)

    def anim_sail(pb):
        for f, sway, oar in [(1, -0.05, 0.55), (16, 0.05, 0.95), (32, -0.05, 0.55)]:
            scene.frame_set(f)
            _set_bone_rot(pb["Spine"], ry=sway)
            _set_bone_rot(pb["UpperArm.L"], rx=oar)
            _set_bone_rot(pb["UpperArm.R"], rx=oar + 0.15)
            _set_bone_rot(pb["Forearm.L"], rx=0.55)
            _set_bone_rot(pb["Forearm.R"], rx=0.55)

    _push_nla_action(arm_obj, "Idle", 48, anim_idle)
    _push_nla_action(arm_obj, "Walk", 33, anim_walk)
    _push_nla_action(arm_obj, "Work", 29, anim_work)
    _push_nla_action(arm_obj, "Eat", 28, anim_eat)
    _push_nla_action(arm_obj, "Pray", 40, anim_pray)
    _push_nla_action(arm_obj, "Magic", 36, anim_magic)
    _push_nla_action(arm_obj, "Sail", 32, anim_sail)

    _export_glb([arm_obj, mesh_obj], f"evo_stage_{stage}.glb", anim_mode="NLA_TRACKS")


# =========================================================================
# PHOTOREALISTIC NATURE, ARCHITECTURE & OCEAN VESSEL PROPS
# =========================================================================

def _ensure_uv_triangulate(bm: bmesh.types.BMesh, do_triangulate: bool = True) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in f.loops:
            co = loop.vert.co
            uv = loop[uv_layer].uv
            if abs(uv[0]) < 1e-6 and abs(uv[1]) < 1e-6:
                if ax == 2:
                    loop[uv_layer].uv = (co.x * 0.8 + 0.5, co.y * 0.8 + 0.5)
                elif ax == 0:
                    loop[uv_layer].uv = (co.y * 0.8 + 0.5, co.z * 0.8 + 0.5)
                else:
                    loop[uv_layer].uv = (co.x * 0.8 + 0.5, co.z * 0.8 + 0.5)
    if do_triangulate:
        bmesh.ops.triangulate(bm, faces=bm.faces[:])


def _make_mesh_obj(name: str, bm: bmesh.types.BMesh, materials: List[bpy.types.Material]) -> bpy.types.Object:
    _ensure_uv_triangulate(bm, do_triangulate=True)
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for m in materials:
        obj.data.materials.append(m)
    bm.to_mesh(mesh)
    bm.free()
    return obj


def build_prop_tree() -> None:
    clear_scene()
    m_bark = make_pbr_material("Bark", (0.32, 0.22, 0.14), (0.16, 0.10, 0.06), roughness=0.90, normal_strength=2.2, seed=201, streak_vertical=True)
    m_leaf = make_pbr_material("Canopy", (0.14, 0.36, 0.17), (0.06, 0.20, 0.08), roughness=0.68, normal_strength=1.4, seed=202)
    bm = bmesh.new()

    # Flared root buttresses + curved organic oak trunk + 3 natural forked boughs
    _loft_tube(
        bm,
        [
            (Vector((0, 0, -0.02)), Vector((0, 0, 1)), 0.22, 0.20, 0),
            (Vector((0, 0, 0.18)), Vector((0, 0, 1)), 0.13, 0.12, 0),
            (Vector((0.03, 0.02, 0.55)), Vector((0.05, 0.02, 1)), 0.10, 0.095, 0),
            (Vector((0.05, -0.01, 0.96)), Vector((0.0, 0.0, 1)), 0.072, 0.072, 0),
        ],
        segs=10,
        mat_idx=0,
        noise_amp=0.08,
        seed=11,
    )
    branches = [
        [(0.04, 0.0, 0.72), (0.28, 0.22, 1.05), (0.44, 0.34, 1.24)],
        [(0.02, 0.0, 0.78), (-0.30, 0.18, 1.12), (-0.45, 0.28, 1.32)],
        [(0.04, -0.01, 0.84), (0.08, -0.32, 1.16), (0.12, -0.44, 1.38)],
    ]
    canopy_centers = [(0.05, 0.0, 1.48, 0.56), (0.42, 0.30, 1.24, 0.42), (-0.42, 0.26, 1.30, 0.44), (0.12, -0.40, 1.36, 0.40), (-0.12, -0.15, 1.62, 0.42)]
    for bi, pts in enumerate(branches):
        vecs = [Vector(p) for p in pts]
        d0 = (vecs[1] - vecs[0]).normalized()
        d1 = (vecs[2] - vecs[1]).normalized()
        _loft_tube(bm, [(vecs[0], d0, 0.065, 0.065, 0), (vecs[1], (d0 + d1).normalized(), 0.045, 0.045, 0), (vecs[2], d1, 0.024, 0.024, 0)], segs=7, mat_idx=0)

    rng = np.random.default_rng(77)
    uv_layer = bm.loops.layers.uv.verify()
    for cx, cy, cz, rad in canopy_centers:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in res["verts"]:
            v.co.x *= 1.15 * (1.0 + float(rng.uniform(-0.18, 0.18)))
            v.co.y *= 1.15 * (1.0 + float(rng.uniform(-0.18, 0.18)))
            v.co.z *= 0.72 * (1.0 + float(rng.uniform(-0.15, 0.15)))
            v.co += Vector((cx, cy, cz))
            for f in v.link_faces:
                f.material_index = 1
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = ((loop.vert.co.x + 1.0) * 0.5, (loop.vert.co.z + 0.5) * 0.5)

    obj = _make_mesh_obj("PropTree", bm, [m_bark, m_leaf])
    _export_glb([obj], "prop_tree.glb", anim_mode="NONE")


def build_prop_food_bush() -> None:
    clear_scene()
    m_shrub = make_pbr_material("Shrub", (0.16, 0.40, 0.18), (0.08, 0.22, 0.09), roughness=0.72, normal_strength=1.5, seed=210)
    m_fruit = make_pbr_material("Berry", (0.86, 0.24, 0.14), (0.55, 0.10, 0.06), roughness=0.22, normal_strength=0.3, seed=211)
    bm = bmesh.new()
    rng = np.random.default_rng(212)
    uv_layer = bm.loops.layers.uv.verify()
    for dx, dy, dz, r in [(0, 0, 0.22, 0.30), (0.18, 0.12, 0.20, 0.22), (-0.16, -0.10, 0.19, 0.21), (0.05, -0.18, 0.18, 0.19)]:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        for v in res["verts"]:
            v.co *= Vector((1.0 + float(rng.uniform(-0.15, 0.15)), 1.0 + float(rng.uniform(-0.15, 0.15)), 0.78))
            v.co += Vector((dx, dy, dz))
            for f in v.link_faces:
                f.material_index = 0
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = ((loop.vert.co.x + 0.5), (loop.vert.co.y + 0.5))
    for bx, by, bz in [(0.16, 0.20, 0.34), (-0.18, 0.14, 0.31), (0.04, -0.22, 0.29), (-0.06, 0.24, 0.33), (0.22, -0.05, 0.28)]:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.055)
        for v in res["verts"]:
            v.co += Vector((bx, by, bz))
            for f in v.link_faces:
                f.material_index = 1
                f.smooth = True
    obj = _make_mesh_obj("PropFoodBush", bm, [m_shrub, m_fruit])
    _export_glb([obj], "prop_food_bush.glb", anim_mode="NONE")


def build_prop_rock() -> None:
    clear_scene()
    m_stone = make_pbr_material("Granite", (0.42, 0.44, 0.46), (0.24, 0.26, 0.29), roughness=0.86, normal_strength=2.4, seed=220)
    bm = bmesh.new()
    rng = np.random.default_rng(221)
    uv_layer = bm.loops.layers.uv.verify()
    for dx, dy, dz, rad, sc in [
        (0, 0, 0.20, 0.38, (1.25, 0.95, 0.68)),
        (0.24, -0.14, 0.13, 0.24, (0.95, 1.10, 0.62)),
        (-0.22, 0.16, 0.11, 0.18, (1.10, 0.85, 0.58)),
    ]:
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in res["verts"]:
            v.co *= Vector((sc[0] * float(rng.uniform(0.84, 1.16)), sc[1] * float(rng.uniform(0.84, 1.16)), sc[2] * float(rng.uniform(0.86, 1.14))))
            v.co += Vector((dx, dy, dz))
            for f in v.link_faces:
                f.material_index = 0
                f.smooth = False
                for loop in f.loops:
                    loop[uv_layer].uv = (loop.vert.co.x + 0.5, loop.vert.co.y + 0.5)
    obj = _make_mesh_obj("PropRock", bm, [m_stone])
    _export_glb([obj], "prop_rock.glb", anim_mode="NONE")


def build_prop_crystal() -> None:
    clear_scene()
    m_slate = make_pbr_material("SlateBase", (0.24, 0.26, 0.30), (0.14, 0.16, 0.20), roughness=0.88, normal_strength=2.0, seed=230)
    m_quartz = make_pbr_material("MineralQuartz", (0.16, 0.78, 0.88), (0.08, 0.45, 0.60), roughness=0.14, metallic=0.15, normal_strength=0.4, seed=231, emission_rgb=(0.12, 0.72, 0.85), emission_strength=0.9)
    bm = bmesh.new()
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.28)
    for v in res["verts"]:
        v.co *= Vector((1.2, 1.1, 0.45))
        v.co.z += 0.10
        for f in v.link_faces:
            f.material_index = 0
            f.smooth = False
    for px, py, h_len, r_base, rx, ry in [(0, 0, 0.68, 0.11, 0.12, -0.08), (0.14, 0.08, 0.50, 0.08, -0.28, 0.30), (-0.12, -0.08, 0.44, 0.07, 0.32, -0.25)]:
        _loft_tube(
            bm,
            [
                (Vector((px, py, 0.12)), Vector((math.sin(ry), math.sin(rx), 1.0)).normalized(), r_base, r_base, 0),
                (Vector((px + math.sin(ry) * h_len * 0.75, py + math.sin(rx) * h_len * 0.75, 0.12 + h_len * 0.75)), Vector((math.sin(ry), math.sin(rx), 1.0)).normalized(), r_base * 0.85, r_base * 0.85, 0),
                (Vector((px + math.sin(ry) * h_len, py + math.sin(rx) * h_len, 0.12 + h_len)), Vector((math.sin(ry), math.sin(rx), 1.0)).normalized(), 0.008, 0.008, 0),
            ],
            segs=6,
            mat_idx=1,
        )
    obj = _make_mesh_obj("PropCrystal", bm, [m_slate, m_quartz])
    _export_glb([obj], "prop_crystal.glb", anim_mode="NONE")


def build_prop_organic() -> None:
    clear_scene()
    m_stem = make_pbr_material("MossStem", (0.72, 0.68, 0.60), (0.48, 0.44, 0.38), roughness=0.72, normal_strength=0.9, seed=240)
    m_cap = make_pbr_material("ForestCap", (0.28, 0.66, 0.45), (0.15, 0.42, 0.28), roughness=0.45, normal_strength=1.1, seed=241)
    bm = bmesh.new()
    for px, py, h_val, cap_r in [(0.0, 0.0, 0.28, 0.20), (0.16, 0.10, 0.19, 0.14), (-0.14, 0.08, 0.15, 0.11)]:
        _loft_tube(bm, [(Vector((px, py, 0)), Vector((0, 0, 1)), 0.045, 0.045, 0), (Vector((px, py, h_val)), Vector((0, 0, 1)), 0.032, 0.032, 0)], segs=8, mat_idx=0)
        _loft_tube(bm, [(Vector((px, py, h_val - 0.02)), Vector((0, 0, 1)), cap_r, cap_r, 0), (Vector((px, py, h_val + 0.07)), Vector((0, 0, 1)), cap_r * 0.55, cap_r * 0.55, 0), (Vector((px, py, h_val + 0.11)), Vector((0, 0, 1)), 0.015, 0.015, 0)], segs=10, mat_idx=1)
    obj = _make_mesh_obj("PropOrganic", bm, [m_stem, m_cap])
    _export_glb([obj], "prop_organic.glb", anim_mode="NONE")


def build_prop_shelter() -> None:
    clear_scene()
    m_stone = make_pbr_material("HearthStone", (0.42, 0.41, 0.39), (0.25, 0.24, 0.23), roughness=0.88, normal_strength=2.0, seed=250)
    m_timber = make_pbr_material("Timber", (0.44, 0.28, 0.16), (0.24, 0.14, 0.08), roughness=0.82, normal_strength=1.8, seed=251, streak_vertical=True)
    m_thatch = make_pbr_material("WovenThatch", (0.64, 0.52, 0.32), (0.42, 0.33, 0.19), roughness=0.85, normal_strength=1.6, seed=252, streak_vertical=True)
    m_hearth = make_pbr_material("EmberGlow", (0.98, 0.55, 0.18), (0.75, 0.25, 0.06), roughness=0.4, seed=253, emission_rgb=(1.0, 0.45, 0.12), emission_strength=3.2)

    bm = bmesh.new()
    # Stone plinth foundation
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co *= Vector((0.92, 0.92, 0.16))
        v.co.z += 0.08
        for f in v.link_faces:
            f.material_index = 0
            f.smooth = False
    # 4 corner timber posts + crossbeams
    for px, py in [(-0.36, -0.36), (0.36, -0.36), (-0.36, 0.36), (0.36, 0.36)]:
        _loft_tube(bm, [(Vector((px, py, 0.14)), Vector((0, 0, 1)), 0.055, 0.055, 0), (Vector((px, py, 0.72)), Vector((0, 0, 1)), 0.048, 0.048, 0)], segs=8, mat_idx=1)
    # Pitched woven thatch roof
    _loft_tube(
        bm,
        [
            (Vector((0, 0, 0.68)), Vector((0, 0, 1)), 0.66, 0.66, 0),
            (Vector((0, 0, 0.92)), Vector((0, 0, 1)), 0.38, 0.38, 0),
            (Vector((0, 0, 1.14)), Vector((0, 0, 1)), 0.04, 0.04, 0),
        ],
        segs=8,
        mat_idx=2,
    )
    # Interior warm campfire hearth ember core (illuminates night side!)
    res_e = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14)
    for v in res_e["verts"]:
        v.co += Vector((0.0, 0.0, 0.22))
        for f in v.link_faces:
            f.material_index = 3
            f.smooth = True

    obj = _make_mesh_obj("PropShelter", bm, [m_stone, m_timber, m_thatch, m_hearth])
    _export_glb([obj], "prop_shelter.glb", anim_mode="NONE")


def build_prop_temple() -> None:
    clear_scene()
    m_stone = make_pbr_material("TempleLimestone", (0.64, 0.60, 0.54), (0.38, 0.36, 0.33), roughness=0.78, normal_strength=2.0, seed=260)
    m_brass = make_pbr_material("SacredBrass", (0.88, 0.68, 0.28), (0.56, 0.42, 0.16), roughness=0.28, metallic=0.84, normal_strength=0.8, seed=261)
    m_brazier = make_pbr_material("AltarFlame", (1.0, 0.65, 0.20), (0.85, 0.35, 0.08), roughness=0.3, seed=262, emission_rgb=(1.0, 0.58, 0.16), emission_strength=3.6)

    bm = bmesh.new()
    # Stepped megalithic stone terraces
    for step_z, w in [(0.08, 1.68), (0.24, 1.28), (0.38, 0.92)]:
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co *= Vector((w, w, 0.16))
            v.co.z += step_z
            for f in v.link_faces:
                f.material_index = 0
                f.smooth = False

    # 4 fluted perimeter monolithic columns
    for px, py in [(-0.50, -0.50), (0.50, -0.50), (-0.50, 0.50), (0.50, 0.50)]:
        _loft_tube(
            bm,
            [
                (Vector((px, py, 0.28)), Vector((0, 0, 1)), 0.09, 0.09, 0),
                (Vector((px, py, 1.15)), Vector((0, 0, 1)), 0.068, 0.068, 0),
                (Vector((px, py, 1.24)), Vector((0, 0, 1)), 0.105, 0.105, 0),
            ],
            segs=10,
            mat_idx=0,
        )

    # Carved lintel crown & tiered bronze dome/pyramid roof
    res_l = bmesh.ops.create_cube(bm, size=1.0)
    for v in res_l["verts"]:
        v.co *= Vector((1.18, 1.18, 0.14))
        v.co.z += 1.30
        for f in v.link_faces:
            f.material_index = 0
            f.smooth = False
    _loft_tube(bm, [(Vector((0, 0, 1.38)), Vector((0, 0, 1)), 0.62, 0.62, 0), (Vector((0, 0, 1.76)), Vector((0, 0, 1)), 0.06, 0.06, 0)], segs=8, mat_idx=1)

    # Central glowing altar hearth
    res_b = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.18)
    for v in res_b["verts"]:
        v.co += Vector((0, 0, 0.60))
        for f in v.link_faces:
            f.material_index = 2
            f.smooth = True

    obj = _make_mesh_obj("PropTemple", bm, [m_stone, m_brass, m_brazier])
    _export_glb([obj], "prop_temple.glb", anim_mode="NONE")


def build_prop_boat() -> None:
    """Coastal ribbed wooden sailing vessel with mast, rigging boom, and woven canvas sail."""
    clear_scene()
    m_hull = make_pbr_material("HullOak", (0.42, 0.25, 0.13), (0.22, 0.12, 0.06), roughness=0.76, normal_strength=1.9, seed=270, streak_vertical=True)
    m_sail = make_pbr_material("WovenSail", (0.92, 0.88, 0.78), (0.76, 0.70, 0.58), roughness=0.82, normal_strength=1.0, seed=271)
    bm = bmesh.new()

    # Tapered carved wooden hull (+Y forward bow, -Y stern)
    _loft_tube(
        bm,
        [
            (Vector((0, -0.78, 0.20)), Vector((0, 1, 0)), 0.05, 0.08, 0),
            (Vector((0, -0.45, 0.14)), Vector((0, 1, 0)), 0.28, 0.15, 0),
            (Vector((0, 0.0, 0.12)), Vector((0, 1, 0)), 0.34, 0.16, 0),
            (Vector((0, 0.48, 0.15)), Vector((0, 1, 0)), 0.24, 0.14, 0),
            (Vector((0, 0.86, 0.24)), Vector((0, 1, 0)), 0.04, 0.08, 0),
        ],
        segs=10,
        mat_idx=0,
    )
    # Wooden mast
    _loft_tube(bm, [(Vector((0, 0.08, 0.18)), Vector((0, 0, 1)), 0.032, 0.032, 0), (Vector((0, 0.08, 1.38)), Vector((0, 0, 1)), 0.020, 0.020, 0)], segs=8, mat_idx=0)
    # Horizontal yardarm
    _loft_tube(bm, [(Vector((-0.44, 0.12, 1.16)), Vector((1, 0, 0)), 0.022, 0.022, 0), (Vector((0.44, 0.12, 1.16)), Vector((1, 0, 0)), 0.022, 0.022, 0)], segs=6, mat_idx=0)
    # Billowing woven sail
    v1 = bm.verts.new(Vector((-0.40, 0.14, 1.15)))
    v2 = bm.verts.new(Vector((0.40, 0.14, 1.15)))
    v3 = bm.verts.new(Vector((0.36, 0.26, 0.56)))
    v4 = bm.verts.new(Vector((-0.36, 0.26, 0.56)))
    f_sail = bm.faces.new((v1, v2, v3, v4))
    f_sail.material_index = 1
    f_sail.smooth = True

    obj = _make_mesh_obj("PropBoat", bm, [m_hull, m_sail])
    _export_glb([obj], "prop_boat.glb", anim_mode="NONE")


if __name__ == "__main__":
    for st in range(5):
        build_rigged_evo_stage(st)
    build_prop_tree()
    build_prop_food_bush()
    build_prop_rock()
    build_prop_crystal()
    build_prop_organic()
    build_prop_shelter()
    build_prop_temple()
    build_prop_boat()
    print("ALL RIGGED BLENDER 5.3 PBR ASSETS GENERATED.")
