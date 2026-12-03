"""Headless Blender 5.3 asset generator for EVOLIA articulated evolutionary creatures, items, and structures."""
import math
import os

import bmesh
import bpy
from mathutils import Euler

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "public", "models"))
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes) + list(bpy.data.materials):
        if block.users == 0:
            try:
                if isinstance(block, bpy.types.Mesh):
                    bpy.data.meshes.remove(block)
                else:
                    bpy.data.materials.remove(block)
            except Exception:
                pass


def make_material(name, base_color, roughness=0.45, metallic=0.1, emission_color=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission_color and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def export_objects(objects, filename, join_single_mesh=False):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        if obj and obj.name in bpy.data.objects:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if join_single_mesh and len(objects) > 1:
        bpy.ops.object.join()
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        active = bpy.context.view_layer.objects.active
        if active and active.type == "MESH":
            zs = [v.co.z for v in active.data.vertices]
            if zs:
                min_z = min(zs)
                for v in active.data.vertices:
                    v.co.z -= min_z
            active.data.update()
    out_path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
    )
    print(f"Exported {out_path}")


def add_part(bm_func, name, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), mat=None, smooth=True, parent=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bm_func(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = location
    obj.rotation_euler = Euler(rotation, "XYZ")
    obj.scale = scale
    if parent:
        obj.parent = parent
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def bm_sphere(segs=12, rings=8, radius=0.5):
    def _fn(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    return _fn


def bm_icosphere(subdivs=2, radius=0.5):
    def _fn(bm):
        bmesh.ops.create_icosphere(bm, subdivisions=subdivs, radius=radius)
    return _fn


def bm_cone(segs=10, r1=0.4, r2=0.08, depth=0.8):
    def _fn(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    return _fn


def bm_cube(size=1.0):
    def _fn(bm):
        bmesh.ops.create_cube(bm, size=size)
    return _fn


# =========================================================================
# 5 ARTICULATED EVOLUTIONARY POSTURE STAGES (Quadruped -> Hunched Primate -> Rising Hominid -> Upright -> Sapient)
# Exported as named articulated parts so Three.js animates legs, arms, head & posture smoothly!
# Blender coordinates: +Y is forward, +Z is up -> glTF converts +Y -> +Z forward, +Z -> +Y up!
# =========================================================================

def build_evo_stage(stage: int):
    clear_scene()
    m_skin = make_material("Body", (0.93, 0.94, 0.96), roughness=0.40, metallic=0.08)
    m_accent = make_material("Accent", (0.70, 0.76, 0.84), roughness=0.32, metallic=0.18)
    m_eye = make_material("Eye", (0.90, 0.98, 1.0), roughness=0.10, emission_color=(0.35, 0.92, 1.0), emission_strength=2.4)

    # Spine pitch from horizontal (stage 0) rising to fully upright (stage 4)
    # 0: 78 deg forward pitch (quadruped), 1: 52 deg (knuckle-walking primate),
    # 2: 28 deg (stooped rising hominid), 3: 6 deg (upright walker), 4: 0 deg (tall upright sapient)
    spine_pitches = {0: 1.35, 1: 0.92, 2: 0.48, 3: 0.10, 4: 0.0}
    hip_heights = {0: 0.36, 1: 0.48, 2: 0.62, 3: 0.78, 4: 0.86}
    torso_lengths = {0: 0.72, 1: 0.68, 2: 0.66, 3: 0.66, 4: 0.70}
    arm_lengths = {0: 0.42, 1: 0.60, 2: 0.56, 3: 0.54, 4: 0.56}
    leg_lengths = {0: 0.36, 1: 0.46, 2: 0.60, 3: 0.76, 4: 0.84}
    head_scales = {0: (0.20, 0.28, 0.19), 1: (0.21, 0.24, 0.21), 2: (0.21, 0.23, 0.22), 3: (0.21, 0.22, 0.24), 4: (0.22, 0.22, 0.26)}

    pitch = spine_pitches[stage]
    hip_z = hip_heights[stage]
    t_len = torso_lengths[stage]
    arm_l = arm_lengths[stage]
    leg_l = leg_lengths[stage]
    h_sc = head_scales[stage]

    # Torso center along tilted spine (+Y forward, +Z up)
    torso_y = math.sin(pitch) * (t_len * 0.45)
    torso_z = hip_z + math.cos(pitch) * (t_len * 0.45)

    shoulder_y = math.sin(pitch) * (t_len * 0.86)
    shoulder_z = hip_z + math.cos(pitch) * (t_len * 0.86)

    head_y = shoulder_y + math.sin(pitch) * 0.24 + (0.08 if stage <= 1 else 0.02)
    head_z = shoulder_z + math.cos(pitch) * 0.24 + 0.10

    parts = []

    # Pelvis / Hips
    parts.append(add_part(bm_icosphere(2, 0.22), "Pelvis", (0, 0, hip_z), scale=(0.95, 0.75, 0.72), mat=m_accent))

    # Torso
    parts.append(
        add_part(
            bm_icosphere(2, 0.34),
            "Torso",
            (0, torso_y, torso_z),
            rotation=(-pitch, 0, 0),
            scale=(0.76, 0.62, t_len / 0.62),
            mat=m_skin,
        )
    )

    # Tail on stages 0, 1, vestigial nub on stage 2
    if stage <= 2:
        tail_len = 0.56 if stage == 0 else (0.38 if stage == 1 else 0.16)
        parts.append(
            add_part(
                bm_cone(7, 0.08, 0.015, tail_len),
                "Tail",
                (0, -0.22, hip_z + 0.02),
                rotation=(1.15, 0, 0),
                mat=m_accent,
            )
        )

    # Head (kept upright/forward-facing even when spine is bent!)
    parts.append(
        add_part(
            bm_icosphere(2, 1.0),
            "Head",
            (0, head_y, head_z),
            scale=h_sc,
            mat=m_skin,
        )
    )
    # Eyes attached near front of head (+Y)
    eye_y = head_y + h_sc[1] * 0.82
    eye_z = head_z + h_sc[2] * 0.14
    parts.append(add_part(bm_sphere(7, 5, 0.045), "EyeL", (-h_sc[0] * 0.45, eye_y, eye_z), mat=m_eye))
    parts.append(add_part(bm_sphere(7, 5, 0.045), "EyeR", (h_sc[0] * 0.45, eye_y, eye_z), mat=m_eye))

    # Neural crown / crest on Stage 4 sapient
    if stage == 4:
        parts.append(
            add_part(
                bm_cone(8, 0.18, 0.14, 0.06),
                "SapientCrest",
                (0, head_y, head_z + 0.28),
                mat=m_eye,
                smooth=False,
            )
        )

    # Left & Right Arms (hang from shoulder, angled toward ground in Stage 0/1, hanging at sides in Stage 2-4)
    arm_pitch = 0.22 if stage == 0 else (0.38 if stage == 1 else (0.18 if stage == 2 else 0.05))
    for sx, side in ((-1, "L"), (1, "R")):
        parts.append(
            add_part(
                bm_cone(8, 0.075, 0.05, arm_l),
                f"Arm{side}",
                (sx * 0.28, shoulder_y + math.sin(arm_pitch) * (arm_l * 0.35), shoulder_z - math.cos(arm_pitch) * (arm_l * 0.45)),
                rotation=(-arm_pitch, 0, 0),
                mat=m_accent,
            )
        )
        # Hand / Forepaw
        parts.append(
            add_part(
                bm_sphere(7, 5, 0.058),
                f"Hand{side}",
                (sx * 0.29, shoulder_y + math.sin(arm_pitch) * (arm_l * 0.80), max(0.06, shoulder_z - math.cos(arm_pitch) * (arm_l * 0.90))),
                mat=m_skin,
            )
        )

    # Left & Right Legs (bent knees in Stage 0/1/2, straight upright stride in Stage 3/4)
    knee_bend = 0.42 if stage <= 1 else (0.22 if stage == 2 else 0.04)
    for sx, side in ((-1, "L"), (1, "R")):
        parts.append(
            add_part(
                bm_cone(8, 0.095, 0.06, leg_l),
                f"Leg{side}",
                (sx * 0.16, -0.02, hip_z * 0.52),
                rotation=(knee_bend, 0, 0),
                mat=m_skin,
            )
        )
        parts.append(
            add_part(
                bm_cone(6, 0.07, 0.05, 0.18),
                f"Foot{side}",
                (sx * 0.16, 0.05, 0.05),
                rotation=(1.57, 0, 0),
                mat=m_accent,
            )
        )

    export_objects(parts, f"evo_stage_{stage}.glb", join_single_mesh=False)


# =========================================================================
# 6 ENVIRONMENT & ITEM PROPS
# =========================================================================

def build_prop_tree():
    clear_scene()
    m_bark = make_material("Bark", (0.30, 0.20, 0.12), roughness=0.88)
    m_leaf1 = make_material("LeafDark", (0.10, 0.34, 0.19), roughness=0.72)
    m_leaf2 = make_material("LeafLight", (0.16, 0.46, 0.25), roughness=0.68)
    parts = [
        add_part(bm_cone(8, 0.14, 0.08, 0.85), "Trunk", (0, 0, 0.42), mat=m_bark),
        add_part(bm_cone(9, 0.56, 0.06, 0.72), "Canopy1", (0, 0, 0.92), mat=m_leaf1, smooth=False),
        add_part(bm_cone(9, 0.44, 0.05, 0.62), "Canopy2", (0, 0, 1.32), mat=m_leaf2, smooth=False),
        add_part(bm_cone(8, 0.28, 0.02, 0.48), "Canopy3", (0, 0, 1.65), mat=m_leaf2, smooth=False),
    ]
    export_objects(parts, "prop_tree.glb", join_single_mesh=True)


def build_prop_food_bush():
    clear_scene()
    m_bush = make_material("Bush", (0.14, 0.42, 0.22), roughness=0.75)
    m_fruit = make_material("Fruit", (0.98, 0.45, 0.20), roughness=0.30, emission_color=(0.98, 0.45, 0.15), emission_strength=0.9)
    parts = [
        add_part(bm_icosphere(1, 0.32), "Shrub1", (0, 0, 0.25), scale=(1.1, 1.0, 0.78), mat=m_bush),
        add_part(bm_icosphere(1, 0.24), "Shrub2", (0.18, 0.12, 0.22), mat=m_bush),
        add_part(bm_icosphere(1, 0.22), "Shrub3", (-0.16, -0.10, 0.20), mat=m_bush),
        add_part(bm_sphere(7, 5, 0.085), "Berry1", (0.18, 0.22, 0.36), mat=m_fruit),
        add_part(bm_sphere(7, 5, 0.085), "Berry2", (-0.18, 0.14, 0.34), mat=m_fruit),
        add_part(bm_sphere(7, 5, 0.08), "Berry3", (0.04, -0.22, 0.32), mat=m_fruit),
    ]
    export_objects(parts, "prop_food_bush.glb", join_single_mesh=True)


def build_prop_rock():
    clear_scene()
    m_stone = make_material("Stone", (0.44, 0.47, 0.52), roughness=0.86, metallic=0.06)
    m_stone2 = make_material("StoneDark", (0.32, 0.35, 0.40), roughness=0.90)
    parts = [
        add_part(bm_icosphere(1, 0.40), "Boulder1", (0, 0, 0.24), scale=(1.15, 0.92, 0.72), rotation=(0.2, 0.4, 0.1), mat=m_stone, smooth=False),
        add_part(bm_icosphere(1, 0.24), "Boulder2", (0.28, -0.14, 0.16), scale=(0.9, 1.1, 0.65), mat=m_stone2, smooth=False),
    ]
    export_objects(parts, "prop_rock.glb", join_single_mesh=True)


def build_prop_crystal():
    clear_scene()
    m_rock = make_material("Base", (0.28, 0.30, 0.36), roughness=0.85)
    m_cryst = make_material("Crystal", (0.12, 0.85, 0.95), roughness=0.18, metallic=0.2, emission_color=(0.08, 0.82, 0.95), emission_strength=1.6)
    parts = [
        add_part(bm_icosphere(1, 0.28), "BaseRock", (0, 0, 0.14), scale=(1.1, 1.1, 0.5), mat=m_rock, smooth=False),
        add_part(bm_cone(6, 0.14, 0.01, 0.72), "Shard1", (0, 0, 0.44), rotation=(0.15, -0.1, 0), mat=m_cryst, smooth=False),
        add_part(bm_cone(6, 0.11, 0.01, 0.54), "Shard2", (0.16, 0.08, 0.34), rotation=(-0.3, 0.35, 0), mat=m_cryst, smooth=False),
        add_part(bm_cone(6, 0.10, 0.01, 0.48), "Shard3", (-0.14, -0.10, 0.32), rotation=(0.35, -0.3, 0), mat=m_cryst, smooth=False),
    ]
    export_objects(parts, "prop_crystal.glb", join_single_mesh=True)


def build_prop_organic():
    clear_scene()
    m_stem = make_material("Stem", (0.78, 0.76, 0.70), roughness=0.65)
    m_cap = make_material("Cap", (0.20, 0.84, 0.62), roughness=0.35, emission_color=(0.12, 0.75, 0.55), emission_strength=0.75)
    parts = [
        add_part(bm_cone(8, 0.07, 0.05, 0.32), "Stem1", (0, 0, 0.16), mat=m_stem),
        add_part(bm_cone(10, 0.24, 0.06, 0.16), "Cap1", (0, 0, 0.34), mat=m_cap),
        add_part(bm_cone(7, 0.05, 0.035, 0.22), "Stem2", (0.18, 0.10, 0.11), mat=m_stem),
        add_part(bm_cone(9, 0.16, 0.04, 0.12), "Cap2", (0.18, 0.10, 0.23), mat=m_cap),
    ]
    export_objects(parts, "prop_organic.glb", join_single_mesh=True)


def build_prop_shelter():
    clear_scene()
    m_wood = make_material("Timber", (0.48, 0.32, 0.18), roughness=0.75)
    m_stone = make_material("Foundation", (0.42, 0.45, 0.50), roughness=0.82)
    m_roof = make_material("Canopy", (0.08, 0.68, 0.64), roughness=0.45, metallic=0.1)
    parts = [
        add_part(bm_cube(1.0), "Foundation", (0, 0, 0.08), scale=(0.86, 0.86, 0.16), mat=m_stone, smooth=False),
        add_part(bm_cone(6, 0.07, 0.06, 0.55), "Post1", (-0.34, -0.34, 0.42), mat=m_wood),
        add_part(bm_cone(6, 0.07, 0.06, 0.55), "Post2", (0.34, -0.34, 0.42), mat=m_wood),
        add_part(bm_cone(6, 0.07, 0.06, 0.55), "Post3", (-0.34, 0.34, 0.42), mat=m_wood),
        add_part(bm_cone(6, 0.07, 0.06, 0.55), "Post4", (0.34, 0.34, 0.42), mat=m_wood),
        add_part(bm_cone(4, 0.66, 0.05, 0.44), "Roof", (0, 0, 0.88), rotation=(0, 0, math.pi / 4), mat=m_roof, smooth=False),
    ]
    export_objects(parts, "prop_shelter.glb", join_single_mesh=True)


def build_prop_temple():
    """Sacred Temple / Shrine with stepped stone ziggurat, 4 pillars, altar, and glowing arcane obelisk."""
    clear_scene()
    m_stone = make_material("TempleStone", (0.46, 0.48, 0.54), roughness=0.78, metallic=0.12)
    m_gold = make_material("SacredGold", (0.94, 0.72, 0.22), roughness=0.25, metallic=0.75)
    m_glow = make_material("ShrineCrystal", (0.20, 0.92, 1.0), roughness=0.12, metallic=0.2, emission_color=(0.25, 0.92, 1.0), emission_strength=2.4)
    parts = [
        add_part(bm_cube(1.0), "Step1", (0, 0, 0.10), scale=(1.55, 1.55, 0.20), mat=m_stone, smooth=False),
        add_part(bm_cube(1.0), "Step2", (0, 0, 0.28), scale=(1.15, 1.15, 0.16), mat=m_stone, smooth=False),
        add_part(bm_cube(1.0), "Altar", (0, 0, 0.48), scale=(0.45, 0.45, 0.28), mat=m_gold, smooth=False),
        add_part(bm_cone(6, 0.18, 0.02, 0.75), "Obelisk", (0, 0, 0.96), mat=m_glow, smooth=False),
        add_part(bm_cone(8, 0.08, 0.065, 0.92), "Pillar1", (-0.48, -0.48, 0.76), mat=m_stone),
        add_part(bm_cone(8, 0.08, 0.065, 0.92), "Pillar2", (0.48, -0.48, 0.76), mat=m_stone),
        add_part(bm_cone(8, 0.08, 0.065, 0.92), "Pillar3", (-0.48, 0.48, 0.76), mat=m_stone),
        add_part(bm_cone(8, 0.08, 0.065, 0.92), "Pillar4", (0.48, 0.48, 0.76), mat=m_stone),
        add_part(bm_cone(4, 0.92, 0.04, 0.56), "SpireRoof", (0, 0, 1.48), rotation=(0, 0, math.pi / 4), mat=m_gold, smooth=False),
    ]
    export_objects(parts, "prop_temple.glb", join_single_mesh=True)


if __name__ == "__main__":
    for st in range(5):
        build_evo_stage(st)
    build_prop_tree()
    build_prop_food_bush()
    build_prop_rock()
    build_prop_crystal()
    build_prop_organic()
    build_prop_shelter()
    build_prop_temple()
    print("ALL ARTICULATED EVOLUTIONARY CREATURES & PROPS GENERATED.")
