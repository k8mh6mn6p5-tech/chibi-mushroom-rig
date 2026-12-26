"""
03_rig.py - Build the armature, controllers, skinning, mouth, shape keys and drivers.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b output/02_prepared.blend \
      --python scripts/03_rig.py

Output:
  output/03_rigged.blend
  output/03_rig.json
  output/03_rig.txt
  output/rig_rest_front.png
  output/rig_rest_34.png
  output/rig_pose_test.png

Design:
  - Source meshes are never joined or retopologised.
  - Controller bones (CTRL collection) drive hidden deform bones (DEF collection).
  - Body and cape use Blender automatic weights restricted to their local bone sets,
    then weights are cleaned/normalised. Rigid parts get weight 1.0 to one bone.
  - The source has no mouth, so one small additive mouth mesh is created for the
    requested mouth_open / mouth_o / expression shape keys. Existing meshes are untouched.
"""

import bpy
import bmesh
import json
import math
import os
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

PROJECT = "/Users/yonan/Downloads/chibi_mushroom_rig"
OUT_DIR = os.path.join(PROJECT, "output")
os.makedirs(OUT_DIR, exist_ok=True)
LOG = []
ARM_NAME = "ARM_ChibiMushroom"


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def rf(x, n=5):
    return round(float(x), n)


def vlist(v, n=5):
    return [rf(c, n) for c in v]


def obj_bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return mn, mx


def obj_center(o):
    mn, mx = obj_bbox(o)
    return (mn + mx) / 2


def ensure_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def deselect_all():
    for o in bpy.context.selected_objects:
        o.select_set(False)


def mesh_by_name(name):
    o = bpy.data.objects.get(name)
    if o is None or o.type != "MESH":
        raise RuntimeError(f"Required mesh not found: {name}")
    return o


# ---------------------------------------------------------------------------
# Bone layout
# ---------------------------------------------------------------------------

def build_layout():
    body = mesh_by_name("Body")
    head = mesh_by_name("Head")
    eye_l = mesh_by_name("Eye_L")
    eye_r = mesh_by_name("Eye_R")
    arm_l = mesh_by_name("Arm_L")
    arm_r = mesh_by_name("Arm_R")
    leg_l = mesh_by_name("Leg_L")
    leg_r = mesh_by_name("Leg_R")
    cape = mesh_by_name("Cape")

    bmin, bmax = obj_bbox(body)
    hmin, hmax = obj_bbox(head)
    head_c = obj_center(head)
    head_r = max((hmax - hmin)) / 2.0

    # vertical body landmarks
    hips_h = bmin.z + 0.02
    hips_t = bmin.z + 0.12
    sp1_h, sp1_t = hips_t, bmin.z + 0.24
    sp2_h, sp2_t = sp1_t, bmin.z + 0.36
    ch_h, ch_t = sp2_t, bmin.z + 0.48
    nk_h, nk_t = ch_t, ch_t + 0.10
    hd_h, hd_t = nk_t, hmax.z - 0.17
    cap_h, cap_t = hmax.z - 0.14, hmax.z + 0.13
    jig_h, jig_t = cap_t, cap_t + 0.17

    # eyes
    elc, erc = obj_center(eye_l), obj_center(eye_r)

    # arms: inner-top shoulder to outer-bottom hand
    al_min, al_max = obj_bbox(arm_l)
    ar_min, ar_max = obj_bbox(arm_r)
    arm_l_h = Vector((al_max.x - 0.012, 0.0, al_max.z - 0.022))
    arm_l_t = Vector((al_min.x + 0.012, 0.0, al_min.z + 0.018))
    arm_r_h = Vector((ar_min.x + 0.012, 0.0, ar_max.z - 0.022))
    arm_r_t = Vector((ar_max.x - 0.012, 0.0, ar_min.z + 0.018))

    # legs
    ll_min, ll_max = obj_bbox(leg_l)
    lr_min, lr_max = obj_bbox(leg_r)
    leg_l_h = Vector(((ll_min.x + ll_max.x) / 2, 0.0, ll_max.z - 0.02))
    leg_l_t = Vector(((ll_min.x + ll_max.x) / 2, 0.0, ll_min.z + 0.02))
    leg_r_h = Vector(((lr_min.x + lr_max.x) / 2, 0.0, lr_max.z - 0.02))
    leg_r_t = Vector(((lr_min.x + lr_max.x) / 2, 0.0, lr_min.z + 0.02))

    # cape chain at the back
    cmin, cmax = obj_bbox(cape)
    cape_h = Vector((0.0, cmax.y - 0.22, cmax.z - 0.05))
    cape_m = Vector((0.0, cmax.y - 0.08, cmin.z + 0.30))
    cape_t = Vector((0.0, cmax.y + 0.02, cmin.z + 0.06))
    cape_side_l_h = Vector((-0.28, 0.10, cmax.z - 0.04))
    cape_side_l_t = Vector((-0.52, 0.12, cmin.z + 0.17))
    cape_side_r_h = Vector((0.28, 0.10, cmax.z - 0.04))
    cape_side_r_t = Vector((0.52, 0.12, cmin.z + 0.17))

    # mouth anchor: analytic point on the lower front of the head sphere.
    # Keep the mouth below the eyes and above the blush, not at the eye line.
    desired_z = head_c.z - 0.24
    dz = desired_z - head_c.z
    y_front = -math.sqrt(max(head_r * head_r - dz * dz, 1e-6))
    normal = Vector((0.0, y_front, dz)).normalized()
    surface = head_c + normal * head_r
    mouth_center = surface + normal * 0.006
    mouth_tail = mouth_center + normal * 0.08

    layout = {
        "body_min": bmin, "body_max": bmax,
        "head_center": head_c, "head_radius": head_r,
        "mouth_center": mouth_center, "mouth_normal": normal,
        "bones": [
            # name, head, tail, parent, deform, roll_axis, controller_of
            ("root", Vector((0, 0, 0)), Vector((0, 0, 0.25)), None, False, Vector((0, -1, 0)), None),
            ("CTRL_hips", Vector((0, 0, hips_h)), Vector((0, 0, hips_t)), "root", False, Vector((0, -1, 0)), None),
            ("hips", Vector((0, 0, hips_h)), Vector((0, 0, hips_t)), "CTRL_hips", True, Vector((0, -1, 0)), "CTRL_hips"),
            ("CTRL_spine", Vector((0, 0, sp1_h)), Vector((0, 0, sp1_t)), "hips", False, Vector((0, -1, 0)), None),
            ("spine_01", Vector((0, 0, sp1_h)), Vector((0, 0, sp1_t)), "CTRL_spine", True, Vector((0, -1, 0)), "CTRL_spine"),
            ("CTRL_spine_02", Vector((0, 0, sp2_h)), Vector((0, 0, sp2_t)), "spine_01", False, Vector((0, -1, 0)), None),
            ("spine_02", Vector((0, 0, sp2_h)), Vector((0, 0, sp2_t)), "CTRL_spine_02", True, Vector((0, -1, 0)), "CTRL_spine_02"),
            ("CTRL_chest", Vector((0, 0, ch_h)), Vector((0, 0, ch_t)), "spine_02", False, Vector((0, -1, 0)), None),
            ("chest", Vector((0, 0, ch_h)), Vector((0, 0, ch_t)), "CTRL_chest", True, Vector((0, -1, 0)), "CTRL_chest"),
            ("neck", Vector((0, 0, nk_h)), Vector((0, 0, nk_t)), "chest", True, Vector((0, -1, 0)), None),
            ("CTRL_head", Vector((0, 0, hd_h)), Vector((0, 0, hd_t)), "neck", False, Vector((0, -1, 0)), None),
            ("head", Vector((0, 0, hd_h)), Vector((0, 0, hd_t)), "CTRL_head", True, Vector((0, -1, 0)), "CTRL_head"),
            ("CTRL_cap", Vector((0, 0, cap_h)), Vector((0, 0, cap_t)), "head", False, Vector((0, -1, 0)), None),
            ("cap", Vector((0, 0, cap_h)), Vector((0, 0, cap_t)), "CTRL_cap", True, Vector((0, -1, 0)), "CTRL_cap"),
            ("cap_jiggle", Vector((0, 0, jig_h)), Vector((0, 0, jig_t)), "cap", True, Vector((0, -1, 0)), None),
            ("curl", Vector((0, 0.05, jig_t - 0.07)), Vector((0, 0.45, jig_t + 0.13)), "cap_jiggle", True, Vector((0, 0, 1)), None),
            ("CTRL_arm.L", arm_l_h, arm_l_t, "chest", False, Vector((0, -1, 0)), None),
            ("arm.L", arm_l_h, arm_l_t, "CTRL_arm.L", True, Vector((0, -1, 0)), "CTRL_arm.L"),
            ("CTRL_arm.R", arm_r_h, arm_r_t, "chest", False, Vector((0, -1, 0)), None),
            ("arm.R", arm_r_h, arm_r_t, "CTRL_arm.R", True, Vector((0, -1, 0)), "CTRL_arm.R"),
            ("CTRL_leg.L", leg_l_h, leg_l_t, "hips", False, Vector((0, -1, 0)), None),
            ("leg.L", leg_l_h, leg_l_t, "CTRL_leg.L", True, Vector((0, -1, 0)), "CTRL_leg.L"),
            ("CTRL_leg.R", leg_r_h, leg_r_t, "hips", False, Vector((0, -1, 0)), None),
            ("leg.R", leg_r_h, leg_r_t, "CTRL_leg.R", True, Vector((0, -1, 0)), "CTRL_leg.R"),
            ("CTRL_eye.L", elc + Vector((0, -0.03, 0)), elc + Vector((0, -0.12, 0)), "head", False, Vector((0, 0, 1)), None),
            ("eye.L", elc + Vector((0, -0.03, 0)), elc + Vector((0, -0.12, 0)), "CTRL_eye.L", True, Vector((0, 0, 1)), "CTRL_eye.L"),
            ("CTRL_eye.R", erc + Vector((0, -0.03, 0)), erc + Vector((0, -0.12, 0)), "head", False, Vector((0, 0, 1)), None),
            ("eye.R", erc + Vector((0, -0.03, 0)), erc + Vector((0, -0.12, 0)), "CTRL_eye.R", True, Vector((0, 0, 1)), "CTRL_eye.R"),
            ("CTRL_mouth", mouth_center + Vector((0, 0.01, 0)), mouth_tail, "head", False, Vector((0, 0, 1)), None),
            ("mouth", mouth_center + Vector((0, 0.01, 0)), mouth_tail, "CTRL_mouth", True, Vector((0, 0, 1)), "CTRL_mouth"),
            ("CTRL_cape", cape_h, cape_m, "chest", False, Vector((0, 0, 1)), None),
            ("cape_01", cape_h, cape_m, "CTRL_cape", True, Vector((0, 0, 1)), "CTRL_cape"),
            ("cape_02", cape_m, cape_t, "cape_01", True, Vector((0, 0, 1)), None),
            ("CTRL_cape_side.L", cape_side_l_h, cape_side_l_t, "chest", False, Vector((0, 0, 1)), None),
            ("cape_side.L", cape_side_l_h, cape_side_l_t, "CTRL_cape_side.L", True, Vector((0, 0, 1)), "CTRL_cape_side.L"),
            ("CTRL_cape_side.R", cape_side_r_h, cape_side_r_t, "chest", False, Vector((0, 0, 1)), None),
            ("cape_side.R", cape_side_r_h, cape_side_r_t, "CTRL_cape_side.R", True, Vector((0, 0, 1)), "CTRL_cape_side.R"),
            ("CTRL_face", Vector((0, -0.28, elc.z)), Vector((0, -0.40, elc.z)), "head", False, Vector((0, 0, 1)), None),
        ],
        "eye_centers": {"L": elc, "R": erc},
        "arm_bones": {"L": (arm_l_h, arm_l_t), "R": (arm_r_h, arm_r_t)},
        "leg_bones": {"L": (leg_l_h, leg_l_t), "R": (leg_r_h, leg_r_t)},
        "cape": (cape_h, cape_m, cape_t),
        "cape_sides": {
            "L": (cape_side_l_h, cape_side_l_t),
            "R": (cape_side_r_h, cape_side_r_t),
        },
        "head_min": hmin, "head_max": hmax,
    }
    return layout


# ---------------------------------------------------------------------------
# Armature creation
# ---------------------------------------------------------------------------

def create_armature(layout):
    arm_data = bpy.data.armatures.new(ARM_NAME + "_Data")
    arm = bpy.data.objects.new(ARM_NAME, arm_data)
    rig_col = ensure_collection("RIG")
    rig_col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    arm.show_in_front = True
    arm_data.display_type = "STICK"

    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for name, h, t, parent, deform, roll_axis, ctrl_of in layout["bones"]:
        eb = arm_data.edit_bones.new(name)
        eb.head = h
        eb.tail = t
        eb.use_deform = deform
        eb.use_connect = False
        if (t - h).length > 1e-6:
            eb.align_roll(roll_axis)
        made[name] = eb
    for name, h, t, parent, deform, roll_axis, ctrl_of in layout["bones"]:
        if parent:
            made[name].parent = made[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bone collections
    def_col = arm_data.collections.new("DEF")
    ctrl_col = arm_data.collections.new("CTRL")
    for name, h, t, parent, deform, roll_axis, ctrl_of in layout["bones"]:
        b = arm_data.bones[name]
        (def_col if deform else ctrl_col).assign(b)
    try:
        def_col.is_visible = False
    except Exception as exc:
        log(f"  (DEF collection visibility fallback: {exc})")
        for name, h, t, parent, deform, roll_axis, ctrl_of in layout["bones"]:
            if deform:
                arm_data.bones[name].hide = True
    ctrl_col.is_visible = True
    arm_data.collections.active = ctrl_col

    # Pose rotation modes
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"

    log(f"Armature created: {len(arm_data.bones)} bones "
        f"({sum(1 for b in arm_data.bones if b.use_deform)} deform)")
    return arm


# ---------------------------------------------------------------------------
# Custom shapes
# ---------------------------------------------------------------------------

def make_widget(name, kind, col):
    me = bpy.data.meshes.new(name + "_Mesh")
    unit = 0.01
    if kind == "circle":
        n = 48
        verts = [(unit * math.cos(2 * math.pi * i / n), 0.0, unit * math.sin(2 * math.pi * i / n)) for i in range(n)]
        edges = [(i, (i + 1) % n) for i in range(n)]
    else:
        verts = [(-unit, 0, -unit), (unit, 0, -unit), (unit, 0, unit), (-unit, 0, unit)]
        edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
    me.from_pydata(verts, edges, [])
    me.update()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.hide_render = True
    obj.hide_viewport = False
    return obj


def setup_widgets(arm):
    wgt_col = ensure_collection("WGT")
    circle = make_widget("WGT_Circle", "circle", wgt_col)
    square = make_widget("WGT_Square", "square", wgt_col)

    scales = {
        "root": (0.16, "circle"),
        "CTRL_hips": (0.13, "circle"),
        "CTRL_spine": (0.09, "square"),
        "CTRL_spine_02": (0.08, "square"),
        "CTRL_chest": (0.08, "square"),
        "CTRL_head": (0.11, "circle"),
        "CTRL_cap": (0.11, "circle"),
        "CTRL_arm.L": (0.055, "circle"),
        "CTRL_arm.R": (0.055, "circle"),
        "CTRL_leg.L": (0.06, "circle"),
        "CTRL_leg.R": (0.06, "circle"),
        "CTRL_eye.L": (0.035, "circle"),
        "CTRL_eye.R": (0.035, "circle"),
        "CTRL_mouth": (0.03, "square"),
        "CTRL_cape": (0.07, "square"),
        "CTRL_cape_side.L": (0.07, "square"),
        "CTRL_cape_side.R": (0.07, "square"),
        "CTRL_face": (0.055, "circle"),
    }
    for name, (s, kind) in scales.items():
        pb = arm.pose.bones.get(name)
        if not pb:
            continue
        pb.custom_shape = circle if kind == "circle" else square
        pb.custom_shape_scale_xyz = (s / 0.01, s / 0.01, s / 0.01)
        pb.use_custom_shape_bone_size = False
        pb.custom_shape_wire_width = 1.2
        try:
            pb.color.palette = "THEME04"
        except Exception:
            pass
    log(f"Custom shapes assigned to {len(scales)} controllers")


# ---------------------------------------------------------------------------
# Custom properties
# ---------------------------------------------------------------------------

def setup_face_props(arm):
    pb = arm.pose.bones["CTRL_face"]
    props = {
        "blink": "Blink amount (0-1)",
        "happy": "Happy expression (0-1)",
        "sad": "Sad expression (0-1)",
        "angry": "Angry expression (0-1)",
        "mouth_open": "Open mouth (0-1)",
        "mouth_o": "Round O mouth (0-1)",
        "surprised": "Surprised expression (0-1)",
    }
    for name, desc in props.items():
        pb[name] = 0.0
        try:
            pb.id_properties_ui(name).update(
                min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description=desc
            )
        except Exception as exc:
            log(f"  (prop UI fallback {name}: {exc})")
    arm["rig_version"] = "1.0"
    arm["fps"] = 24
    log("Face controls created: " + ", ".join(props))


# ---------------------------------------------------------------------------
# Mouth mesh + material
# ---------------------------------------------------------------------------

def create_mouth(layout):
    center = layout["mouth_center"]
    normal = layout["mouth_normal"].normalized()
    quat = normal.to_track_quat("Y", "Z")
    rot = quat.to_matrix().to_4x4()
    sx, sy, sz = 0.062, 0.012, 0.011

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    mat = Matrix.Translation(center) @ rot @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bm.transform(mat)
    me = bpy.data.meshes.new("Mouth_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()

    mat_m = bpy.data.materials.get("M_Mouth")
    if mat_m is None:
        mat_m = bpy.data.materials.new("M_Mouth")
        mat_m.use_nodes = True
        bsdf = next((n for n in mat_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.10, 0.028, 0.020, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.52
            try:
                bsdf.inputs["Specular IOR Level"].default_value = 0.25
            except Exception:
                pass
        mat_m.diffuse_color = (0.10, 0.028, 0.020, 1.0)
    me.materials.append(mat_m)

    obj = bpy.data.objects.new("Mouth", me)
    body_col = bpy.data.collections.get("Body") or bpy.context.scene.collection
    body_col.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True

    axes = {
        "center": center.copy(),
        "width": (quat @ Vector((1, 0, 0))).normalized(),
        "height": (quat @ Vector((0, 0, 1))).normalized(),
        "normal": normal.copy(),
    }
    log(f"Mouth mesh created at {vlist(center)} normal={vlist(normal)}")
    return obj, axes


def mouth_key(obj, axes, name, sx=1.0, sz=1.0, curve=0.0, offz=0.0, offx=0.0):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name=name, from_mix=False)
    basis = obj.data.shape_keys.key_blocks["Basis"]
    c = axes["center"]
    ax_w, ax_h, ax_n = axes["width"], axes["height"], axes["normal"]
    for i, kp in enumerate(key.data):
        co = basis.data[i].co.copy()
        d = co - c
        u = d.dot(ax_w)
        v = d.dot(ax_h)
        w = d.dot(ax_n)
        u2 = u * sx + offx
        v2 = v * sz + offz + curve * (u / 0.055) ** 2
        key.data[i].co = c + ax_w * u2 + ax_h * v2 + ax_n * w
    key.slider_min = 0.0
    key.slider_max = 1.0
    key.value = 0.0
    return key


# ---------------------------------------------------------------------------
# Skinning
# ---------------------------------------------------------------------------

def add_armature_modifier(obj, arm):
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm
    mod.use_vertex_groups = True
    obj.parent = arm
    obj.matrix_parent_inverse = Matrix.Identity(4)


def assign_rigid(obj, arm, bone):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    add_armature_modifier(obj, arm)


def normalize_and_check(obj, allowed):
    """Remove non-allowed groups, normalise, fill unweighted vertices."""
    for name in allowed:
        if obj.vertex_groups.get(name) is None:
            obj.vertex_groups.new(name=name)
    names = {vg.index: vg.name for vg in obj.vertex_groups}
    # remove groups not allowed
    for vg in list(obj.vertex_groups):
        if vg.name not in allowed:
            obj.vertex_groups.remove(vg)
    names = {vg.index: vg.name for vg in obj.vertex_groups}
    fallback = allowed[0]
    missing = 0
    max_influences = 0
    min_total, max_total = 1e9, 0.0
    for v in obj.data.vertices:
        ws = [(names[g.group], g.weight) for g in v.groups if g.group in names and g.weight > 1e-8]
        max_influences = max(max_influences, len(ws))
        total = sum(w for _, w in ws)
        if total <= 1e-8:
            missing += 1
            obj.vertex_groups[fallback].add([v.index], 1.0, "REPLACE")
            total = 1.0
            ws = [(fallback, 1.0)]
        min_total = min(min_total, total)
        max_total = max(max_total, total)
        if abs(total - 1.0) > 1e-6:
            for name, w in ws:
                obj.vertex_groups[name].add([v.index], w / total, "REPLACE")
    return {
        "missing_filled": missing,
        "max_influences": max_influences,
        "min_total_before": rf(min_total, 6),
        "max_total_before": rf(max_total, 6),
        "groups": [vg.name for vg in obj.vertex_groups],
    }


def gradient_weights(obj, control_points, allowed):
    obj.vertex_groups.clear()
    for name in allowed:
        obj.vertex_groups.new(name=name)
    cps = sorted(control_points, key=lambda x: x[0])
    for v in obj.data.vertices:
        z = v.co.z
        if z <= cps[0][0]:
            pairs = [(cps[0][1], 1.0)]
        elif z >= cps[-1][0]:
            pairs = [(cps[-1][1], 1.0)]
        else:
            pairs = None
            for i in range(len(cps) - 1):
                z0, b0 = cps[i]
                z1, b1 = cps[i + 1]
                if z0 <= z <= z1:
                    t = (z - z0) / max(z1 - z0, 1e-9)
                    if b0 == b1:
                        pairs = [(b0, 1.0)]
                    else:
                        pairs = [(b0, 1.0 - t), (b1, t)]
                    break
            if pairs is None:
                pairs = [(cps[-1][1], 1.0)]
        for name, w in pairs:
            if w > 1e-8:
                obj.vertex_groups[name].add([v.index], w, "REPLACE")


def auto_weights(obj, arm, allowed):
    """Blender bone-heat restricted to the allowed deform bones, then cleanup."""
    previous = {}
    for b in arm.data.bones:
        previous[b.name] = b.use_deform
        b.use_deform = b.name in allowed
    try:
        deselect_all()
        obj.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        ok = True
        err = None
    except Exception as exc:
        ok = False
        err = str(exc)
    finally:
        for b in arm.data.bones:
            b.use_deform = previous[b.name]
    if not ok:
        log(f"  auto weights failed for {obj.name}: {err}")
        return False, err
    # ensure a modifier exists and parent is the armature
    add_armature_modifier(obj, arm)
    stats = normalize_and_check(obj, allowed)
    log(f"  auto weights {obj.name}: {stats}")
    return True, stats


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def add_cape_side_weights(obj, fallback="chest"):
    """Blend side panels toward cape_side.L/R so the cloak can flare open."""
    for side in ("L", "R"):
        name = f"cape_side.{side}"
        if obj.vertex_groups.get(name) is None:
            obj.vertex_groups.new(name=name)
    names = {vg.index: vg.name for vg in obj.vertex_groups}
    for v in obj.data.vertices:
        x, y, z = v.co
        side = "R" if x > 0 else "L"
        fx = smoothstep((abs(x) - 0.12) / 0.28)
        fz = smoothstep((z - 0.18) / 0.30)
        factor = 0.90 * fx * fz
        if factor <= 1e-4:
            continue
        ws = {names[g.group]: g.weight for g in v.groups if g.group in names}
        for n, w in ws.items():
            obj.vertex_groups[n].add([v.index], w * (1.0 - factor), "REPLACE")
        obj.vertex_groups[f"cape_side.{side}"].add([v.index], factor, "REPLACE")
    # normalize
    names = {vg.index: vg.name for vg in obj.vertex_groups}
    missing = 0
    for v in obj.data.vertices:
        ws = [(names[g.group], g.weight) for g in v.groups if g.group in names and g.weight > 1e-8]
        total = sum(w for _, w in ws)
        if total <= 1e-8:
            missing += 1
            obj.vertex_groups[fallback].add([v.index], 1.0, "REPLACE")
        elif abs(total - 1.0) > 1e-6:
            for n, w in ws:
                obj.vertex_groups[n].add([v.index], w / total, "REPLACE")
    return {"missing_filled": missing, "groups": [vg.name for vg in obj.vertex_groups]}


# ---------------------------------------------------------------------------
# Shape keys + drivers
# ---------------------------------------------------------------------------

def eye_key(obj, center, name, sz, offz=0.0, sx=1.0, forward=0.0):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name=name, from_mix=False)
    basis = obj.data.shape_keys.key_blocks["Basis"]
    for i, kp in enumerate(key.data):
        co = basis.data[i].co.copy()
        key.data[i].co = Vector((
            center.x + (co.x - center.x) * sx,
            center.y + (co.y - center.y) + forward,
            center.z + (co.z - center.z) * sz + offz,
        ))
    key.slider_min = 0.0
    key.slider_max = 1.0
    key.value = 0.0
    return key


def blush_key(obj, center, name, scale):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name=name, from_mix=False)
    basis = obj.data.shape_keys.key_blocks["Basis"]
    for i, kp in enumerate(key.data):
        co = basis.data[i].co.copy()
        key.data[i].co = Vector((
            center.x + (co.x - center.x) * scale,
            co.y,
            center.z + (co.z - center.z) * scale,
        ))
    key.slider_min = 0.0
    key.slider_max = 1.0
    key.value = 0.0
    return key


def add_driver(key, arm, prop):
    fc = key.driver_add("value")
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    t = var.targets[0]
    t.id = arm
    t.data_path = f'pose.bones["CTRL_face"]["{prop}"]'
    drv.expression = "v"
    return drv


def build_face_shape_keys(arm, layout, mouth, mouth_axes):
    report = {}
    eye_centers = layout["eye_centers"]
    eye_objs = {
        "Eye_L": ("L", False),
        "Eye_R": ("R", False),
        "Eye_Highlight_Arc_L": ("L", True),
        "Eye_Highlight_Arc_R": ("R", True),
        "Eye_Highlight_Large_L": ("L", True),
        "Eye_Highlight_Large_R": ("R", True),
        "Eye_Highlight_Small_L": ("L", True),
        "Eye_Highlight_Small_R": ("R", True),
    }
    eye_keys = {
        "blink": dict(sz=0.06),
        "happy": dict(sz=0.42, offz=0.004, sx=1.03),
        "sad": dict(sz=0.78, offz=-0.012),
        "angry": dict(sz=0.40, offz=-0.004, sx=0.98),
        "surprised": dict(sz=1.18, sx=1.06),
    }
    for obj_name, (side, is_highlight) in eye_objs.items():
        obj = bpy.data.objects[obj_name]
        c = eye_centers[side]
        made = []
        for key_name, kw in eye_keys.items():
            fwd = -0.003 if is_highlight else 0.0
            key = eye_key(obj, c, key_name, forward=fwd, **kw)
            add_driver(key, arm, key_name)
            made.append(key_name)
        report[obj_name] = made

    for obj_name, side in (("Blush_L", "L"), ("Blush_R", "R")):
        obj = bpy.data.objects[obj_name]
        c = obj_center(obj)
        made = []
        for key_name, scale in (("happy", 1.12), ("sad", 0.90), ("angry", 1.04), ("surprised", 1.16)):
            key = blush_key(obj, c, key_name, scale)
            add_driver(key, arm, key_name)
            made.append(key_name)
        report[obj_name] = made

    # mouth keys
    mouth_keys = {
        "happy": dict(sx=1.45, sz=2.2, curve=0.012, offz=0.001),
        "sad": dict(sx=0.92, sz=1.6, curve=-0.012, offz=-0.002),
        "angry": dict(sx=0.85, sz=1.0, curve=-0.004, offz=-0.003),
        "mouth_open": dict(sx=1.10, sz=5.0),
        "mouth_o": dict(sx=0.62, sz=5.5),
        "surprised": dict(sx=0.78, sz=6.5, offz=0.002),
    }
    made = []
    for key_name, kw in mouth_keys.items():
        key = mouth_key(mouth, mouth_axes, key_name, **kw)
        add_driver(key, arm, key_name)
        made.append(key_name)
    report["Mouth"] = made

    log("Shape keys/drivers built:")
    for k, v in report.items():
        log(f"  {k}: {v}")
    return report


# ---------------------------------------------------------------------------
# Cap collision diagnostics
# ---------------------------------------------------------------------------

def eval_mesh_world(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    verts = [ev.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return verts, polys


def cap_penetration(arm, head, cap_objs, angle_x=0.0, angle_z=0.0):
    """Return count of cap vertices inside the head for a given cap controller tilt."""
    ctrl = arm.pose.bones["CTRL_cap"]
    ctrl.rotation_euler = (math.radians(angle_x), 0.0, math.radians(angle_z))
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    hv, hp = eval_mesh_world(head, depsgraph)
    if not hv:
        return {"error": "no head"}
    bvh = BVHTree.FromPolygons(hv, hp)
    total_inside = 0
    outer_inside = 0
    min_signed = 1e9
    for obj in cap_objs:
        cv, cp = eval_mesh_world(obj, depsgraph)
        for co in cv:
            loc, nrm, idx, dist = bvh.find_nearest(co)
            if loc is None:
                continue
            signed = (co - loc).dot(nrm)
            min_signed = min(min_signed, signed)
            if signed < -0.001:
                total_inside += 1
                radial = (Vector((co.x, co.y, co.z)) - layout_head_center).length
                if radial > 0.56:
                    outer_inside += 1
    ctrl.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    return {
        "angle_x": angle_x, "angle_z": angle_z,
        "inside": total_inside, "outer_inside": outer_inside,
        "min_signed": rf(min_signed, 6),
    }


# ---------------------------------------------------------------------------
# Preview scene / render
# ---------------------------------------------------------------------------

def setup_preview_scene():
    col = ensure_collection("PREVIEW")
    scene = bpy.context.scene

    # ground
    if "Preview_Ground" not in bpy.data.objects:
        me = bpy.data.meshes.new("Preview_Ground_Mesh")
        me.from_pydata([(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0)], [], [(0, 1, 2, 3)])
        me.update()
        g = bpy.data.objects.new("Preview_Ground", me)
        col.objects.link(g)
        g.location.z = 0.094
        mat = bpy.data.materials.get("M_Preview_Ground")
        if mat is None:
            mat = bpy.data.materials.new("M_Preview_Ground")
            mat.use_nodes = True
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (0.32, 0.33, 0.36, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.88
            mat.diffuse_color = (0.32, 0.33, 0.36, 1.0)
        me.materials.append(mat)

    # world
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.018, 0.022, 0.030, 1.0)
        bg.inputs[1].default_value = 1.0

    # lights
    def add_area(name, loc, energy, size, color):
        if name in bpy.data.objects:
            return bpy.data.objects[name]
        ld = bpy.data.lights.new(name + "_Data", type="AREA")
        ld.energy = energy
        ld.shape = "DISK"
        ld.size = size
        ld.color = color
        o = bpy.data.objects.new(name, ld)
        col.objects.link(o)
        o.location = loc
        d = (Vector((0, 0, 1.05)) - o.location).normalized()
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return o

    add_area("Preview_Key", Vector((3.6, -4.6, 5.0)), 700, 3.0, (1.0, 0.95, 0.88))
    add_area("Preview_Fill", Vector((-4.5, -2.0, 2.5)), 240, 4.0, (0.78, 0.88, 1.0))
    add_area("Preview_Rim", Vector((0.0, 4.5, 4.0)), 420, 2.2, (1.0, 1.0, 1.0))

    # camera
    cam = bpy.data.objects.get("Preview_Cam")
    if cam is None:
        cd = bpy.data.cameras.new("Preview_Cam_Data")
        cd.lens = 60
        cam = bpy.data.objects.new("Preview_Cam", cd)
        col.objects.link(cam)
    scene.camera = cam

    # render settings
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            scene.render.engine = eng
            break
        except Exception:
            continue
    log(f"Render engine: {scene.render.engine}")
    try:
        scene.eevee.taa_render_samples = 32
    except Exception:
        pass
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = 24
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    return cam


def aim_camera(cam, loc, target=Vector((0, 0, 1.05))):
    cam.location = loc
    d = (target - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def render_still(path, cam, loc, target=Vector((0, 0, 1.05))):
    aim_camera(cam, loc, target)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    log(f"Rendered: {path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_set(1)

    layout = build_layout()
    arm = create_armature(layout)
    setup_widgets(arm)
    setup_face_props(arm)

    # Mouth (additive)
    mouth, mouth_axes = create_mouth(layout)

    # Skinning
    log("Skinning:")
    auto_ok_body, body_stats = auto_weights(mesh_by_name("Body"), arm, ["hips", "spine_01", "spine_02", "chest"])
    if not auto_ok_body:
        gradient_weights(mesh_by_name("Body"), [
            (0.32, "hips"), (0.44, "hips"), (0.56, "spine_01"),
            (0.68, "spine_02"), (0.80, "chest"), (0.88, "chest"),
        ], ["hips", "spine_01", "spine_02", "chest"])
        add_armature_modifier(mesh_by_name("Body"), arm)
        body_stats = normalize_and_check(mesh_by_name("Body"), ["hips", "spine_01", "spine_02", "chest"])
        log(f"  fallback gradient Body: {body_stats}")

    auto_ok_cape, cape_stats = auto_weights(mesh_by_name("Cape"), arm, ["chest", "cape_01", "cape_02"])
    if not auto_ok_cape:
        gradient_weights(mesh_by_name("Cape"), [
            (0.20, "cape_02"), (0.34, "cape_02"), (0.50, "cape_01"),
            (0.64, "chest"), (0.76, "chest"),
        ], ["chest", "cape_01", "cape_02"])
        add_armature_modifier(mesh_by_name("Cape"), arm)
        cape_stats = normalize_and_check(mesh_by_name("Cape"), ["chest", "cape_01", "cape_02"])
        log(f"  fallback gradient Cape: {cape_stats}")
    side_stats = add_cape_side_weights(mesh_by_name("Cape"))
    log(f"  cape side weights: {side_stats}")

    rigid = {
        "Head": "head",
        "Arm_L": "arm.L", "Arm_R": "arm.R",
        "Leg_L": "leg.L", "Leg_R": "leg.R",
        "Eye_L": "eye.L", "Eye_R": "eye.R",
        "Eye_Highlight_Arc_L": "eye.L", "Eye_Highlight_Arc_R": "eye.R",
        "Eye_Highlight_Large_L": "eye.L", "Eye_Highlight_Large_R": "eye.R",
        "Eye_Highlight_Small_L": "eye.L", "Eye_Highlight_Small_R": "eye.R",
        "Blush_L": "head", "Blush_R": "head",
        "Hat_Cap": "cap", "Hat_Rim": "cap", "Hat_Front_Patch": "cap",
        "Hat_Spot_Large": "cap", "Hat_Spot_Medium": "cap", "Hat_Spot_Small": "cap",
        "Hat_Bump": "cap", "Hat_Bump_Curl": "cap", "Hat_Curl": "curl",
        "Bow_Button": "chest", "Bow_Knot_L": "chest", "Bow_Knot_R": "chest",
        "Bow_Lobe_L": "chest", "Bow_Lobe_R": "chest",
        "Bow_Tail_L": "chest", "Bow_Tail_R": "chest",
        "Mouth": "mouth",
    }
    for name, bone in rigid.items():
        obj = bpy.data.objects.get(name)
        if obj is None:
            log(f"  WARNING missing rigid mesh {name}")
            continue
        assign_rigid(obj, arm, bone)
    log(f"Rigid weights assigned to {len(rigid)} meshes")

    # The hem trim follows cape_02 plus the same side falloff as the cape.
    trim = bpy.data.objects.get("Cape_Hem_Trim")
    if trim:
        trim.vertex_groups.clear()
        vg = trim.vertex_groups.new(name="cape_02")
        vg.add(list(range(len(trim.data.vertices))), 1.0, "REPLACE")
        add_armature_modifier(trim, arm)
        trim_side_stats = add_cape_side_weights(trim, fallback="cape_02")
        log(f"  hem trim side weights: {trim_side_stats}")

    # Shape keys + drivers
    shape_report = build_face_shape_keys(arm, layout, mouth, mouth_axes)

    # Cap collision diagnostics
    global layout_head_center
    layout_head_center = layout["head_center"]
    cap_objs = [bpy.data.objects[n] for n in (
        "Hat_Cap", "Hat_Rim", "Hat_Front_Patch", "Hat_Spot_Large",
        "Hat_Spot_Medium", "Hat_Spot_Small", "Hat_Bump", "Hat_Bump_Curl", "Hat_Curl",
    )]
    cap_report = []
    for ang in (0, 2, 4, 6, 8, 10):
        cap_report.append(cap_penetration(arm, mesh_by_name("Head"), cap_objs, angle_x=ang))
    for ang in (0, 2, 4, 6, 8, 10):
        cap_report.append(cap_penetration(arm, mesh_by_name("Head"), cap_objs, angle_z=ang))
    log("Cap/head collision (inside vertex counts):")
    for r in cap_report:
        log(f"  {r}")

    # Safety clamp: the outer cap surface stays clear at 10 degrees; limit to 8.
    cap_ctrl = arm.pose.bones["CTRL_cap"]
    con = cap_ctrl.constraints.new("LIMIT_ROTATION")
    con.name = "Cap_Tilt_Safety"
    con.owner_space = "LOCAL"
    con.use_limit_x = True
    con.min_x = math.radians(-8)
    con.max_x = math.radians(8)
    con.use_limit_y = False
    con.use_limit_z = True
    con.min_z = math.radians(-8)
    con.max_z = math.radians(8)
    log("Added cap tilt safety limit: +/-8 degrees local X/Z")

    # Weight audit
    audit = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name.startswith("WGT_") or obj.name.startswith("Preview_"):
            continue
        if not any(m.type == "ARMATURE" for m in obj.modifiers):
            audit[obj.name] = {"error": "no armature modifier"}
            continue
        names = {vg.index: vg.name for vg in obj.vertex_groups}
        missing = 0
        max_inf = 0
        total_min, total_max = 1e9, 0.0
        for v in obj.data.vertices:
            ws = [g.weight for g in v.groups if g.group in names and g.weight > 1e-8]
            max_inf = max(max_inf, len(ws))
            s = sum(ws)
            if s <= 1e-8:
                missing += 1
            total_min = min(total_min, s)
            total_max = max(total_max, s)
        audit[obj.name] = {
            "verts": len(obj.data.vertices),
            "missing": missing,
            "max_influences": max_inf,
            "total_min": rf(total_min, 6),
            "total_max": rf(total_max, 6),
            "groups": [vg.name for vg in obj.vertex_groups],
        }
    bad = {k: v for k, v in audit.items() if v.get("missing", 0) > 0 or "error" in v}
    log(f"Weight audit: {len(audit)} meshes, {len(bad)} problems")
    for k, v in bad.items():
        log(f"  PROBLEM {k}: {v}")

    # Preview scene + rest renders
    cam = setup_preview_scene()
    render_still(os.path.join(OUT_DIR, "rig_rest_front.png"), cam, Vector((0.0, -5.2, 1.12)))
    render_still(os.path.join(OUT_DIR, "rig_rest_34.png"), cam, Vector((3.4, -4.0, 2.05)))
    render_still(os.path.join(OUT_DIR, "rig_rest_side.png"), cam, Vector((5.2, 0.0, 1.12)))

    # Stress pose 1: cap tilt, arm raise, leg forward, head turn, happy face
    arm.pose.bones["CTRL_cap"].rotation_euler = (math.radians(4), 0, math.radians(2))
    arm.pose.bones["CTRL_arm.R"].rotation_euler = (0, 0, math.radians(-55))
    arm.pose.bones["CTRL_arm.L"].rotation_euler = (math.radians(10), 0, math.radians(8))
    arm.pose.bones["CTRL_leg.L"].rotation_euler = (math.radians(18), 0, 0)
    arm.pose.bones["CTRL_head"].rotation_euler = (0, math.radians(10), 0)
    arm.pose.bones["CTRL_face"]["happy"] = 1.0
    bpy.context.view_layer.update()
    render_still(os.path.join(OUT_DIR, "rig_pose_test.png"), cam, Vector((3.4, -4.0, 2.05)))
    # reset
    for name in ("CTRL_cap", "CTRL_arm.R", "CTRL_arm.L", "CTRL_leg.L", "CTRL_head"):
        arm.pose.bones[name].rotation_euler = (0, 0, 0)
    arm.pose.bones["CTRL_face"]["happy"] = 0.0
    bpy.context.view_layer.update()

    # Stress pose 2: wave. The head is so large that a raised arm would vanish
    # inside it, so the hand comes forward in front of the cloak instead.
    arm.pose.bones["CTRL_arm.R"].location = (0.0, 0.08, 0.22)
    arm.pose.bones["CTRL_arm.R"].rotation_euler = (math.radians(60), 0, math.radians(40))
    arm.pose.bones["CTRL_arm.L"].rotation_euler = (math.radians(5), 0, math.radians(-8))
    arm.pose.bones["CTRL_cape"].rotation_euler = (math.radians(10), 0, 0)
    arm.pose.bones["CTRL_cape_side.R"].rotation_euler = (math.radians(55), 0, 0)
    arm.pose.bones["CTRL_head"].rotation_euler = (math.radians(-3), math.radians(-12), 0)
    arm.pose.bones["CTRL_cap"].rotation_euler = (math.radians(3), 0, math.radians(-3))
    arm.pose.bones["CTRL_face"]["happy"] = 1.0
    arm.pose.bones["CTRL_face"]["mouth_open"] = 0.35
    bpy.context.view_layer.update()
    render_still(os.path.join(OUT_DIR, "rig_arm_test.png"), cam, Vector((3.4, -4.0, 2.05)))
    for name in ("CTRL_arm.R", "CTRL_arm.L", "CTRL_cape", "CTRL_cape_side.R", "CTRL_head", "CTRL_cap"):
        arm.pose.bones[name].rotation_euler = (0, 0, 0)
    arm.pose.bones["CTRL_arm.R"].location = (0.0, 0.0, 0.0)
    arm.pose.bones["CTRL_face"]["happy"] = 0.0
    arm.pose.bones["CTRL_face"]["mouth_open"] = 0.0
    bpy.context.view_layer.update()

    # Save
    out_blend = os.path.join(OUT_DIR, "03_rigged.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    log(f"Saved: {out_blend}")

    report = {
        "armature": ARM_NAME,
        "bones": [
            {
                "name": b.name,
                "parent": b.parent.name if b.parent else None,
                "deform": bool(b.use_deform),
                "head": vlist(b.head_local),
                "tail": vlist(b.tail_local),
            }
            for b in arm.data.bones
        ],
        "controllers": [b.name for b in arm.data.bones if not b.use_deform],
        "deform_bones": [b.name for b in arm.data.bones if b.use_deform],
        "body_weights": body_stats,
        "cape_weights": cape_stats,
        "cape_side_weights": side_stats,
        "hem_trim_side_weights": trim_side_stats,
        "shape_keys": shape_report,
        "cap_collision": cap_report,
        "weight_audit": audit,
        "weight_problems": list(bad.keys()),
        "mouth_center": vlist(layout["mouth_center"]),
        "eye_centers": {k: vlist(v) for k, v in layout["eye_centers"].items()},
    }
    with open(os.path.join(OUT_DIR, "03_rig.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    with open(os.path.join(OUT_DIR, "03_rig.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")


main()
