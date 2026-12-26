"""
04_animations.py - Author idle / walk / run / jump / wave actions, validate them,
render previews, and push everything onto NLA tracks.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b output/03_rigged.blend \
      --python scripts/04_animations.py

Output:
  output/04_animated.blend
  output/04_anim.json
  output/04_anim.txt
  output/preview/<action>.mp4
  output/preview/<action>_poster.png

Notes:
  - FPS 24. Idle 60f, walk 24f, run 16f, jump 30f, wave 40f.
  - Loop actions carry a duplicate wrap key one frame past the last rendered
    frame (idle key at 61, walk at 25, run at 17) so playback wraps cleanly.
  - The cap is protected by a +/-8 degree limit constraint; all cap keys stay
    inside it.
"""

import bpy
import json
import math
import os
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PROJECT = "/Users/yonan/Downloads/chibi_mushroom_rig"
OUT_DIR = os.path.join(PROJECT, "output")
PREVIEW_DIR = os.path.join(OUT_DIR, "preview")
os.makedirs(PREVIEW_DIR, exist_ok=True)
LOG = []
ARM_NAME = "ARM_ChibiMushroom"
FPS = 24
D = math.radians


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def rf(x, n=5):
    return round(float(x), n)


def vlist(v, n=5):
    return [rf(c, n) for c in v]


def scene_update():
    bpy.context.view_layer.update()


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    face = arm.pose.bones.get("CTRL_face")
    if face:
        for key in ("blink", "happy", "sad", "angry", "mouth_open", "mouth_o", "surprised"):
            face[key] = 0.0
    scene_update()


def key(pb, frame, rot=None, loc=None, scale=None):
    if rot is not None:
        pb.rotation_euler = tuple(D(a) for a in rot)
        pb.keyframe_insert("rotation_euler", frame=frame, group=pb.name)
    if loc is not None:
        pb.location = loc
        pb.keyframe_insert("location", frame=frame, group=pb.name)
    if scale is not None:
        pb.scale = scale
        pb.keyframe_insert("scale", frame=frame, group=pb.name)


def key_face(arm, frame, **props):
    pb = arm.pose.bones["CTRL_face"]
    for name, value in props.items():
        pb[name] = value
        pb.keyframe_insert(f'["{name}"]', frame=frame, group="CTRL_face")


def iter_fcurves(act):
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        for fc in act.fcurves:
            yield fc
        return
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    yield fc


def new_action(arm, name):
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = None
    reset_pose(arm)
    act = bpy.data.actions.new(name)
    ad.action = act
    return act


def finish_action(act, start, end):
    act.use_fake_user = True
    try:
        act.use_frame_range = True
        act.frame_start = start
        act.frame_end = end
    except Exception as exc:
        log(f"  (frame range fallback {act.name}: {exc})")
    for fc in iter_fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
    log(f"  action {act.name}: {len(list(iter_fcurves(act)))} curves, range {start}-{end}")


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

def build_idle(arm):
    act = new_action(arm, "Idle")
    hips = arm.pose.bones["CTRL_hips"]
    head = arm.pose.bones["CTRL_head"]
    cap = arm.pose.bones["CTRL_cap"]
    jig = arm.pose.bones["cap_jiggle"]
    cape = arm.pose.bones["CTRL_cape"]
    cape2 = arm.pose.bones["cape_02"]
    arm_l = arm.pose.bones["CTRL_arm.L"]
    arm_r = arm.pose.bones["CTRL_arm.R"]

    # 60-frame breathing cycle; wrap key at 61.
    for f, dz, nod, tilt, capx, jigx, capex, cape2x in (
        (1, 0.000, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        (16, -0.004, 1.0, -0.7, -0.5, 0.7, 1.4, 2.2),
        (31, 0.007, -0.9, 0.5, 0.4, -0.6, -0.6, -1.0),
        (46, -0.003, 1.1, -0.6, -0.5, 0.8, 1.5, 2.4),
        (61, 0.000, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    ):
        key(hips, f, loc=(0.0, dz, 0.0))
        key(head, f, rot=(nod, 0.0, tilt))
        key(cap, f, rot=(capx, 0.0, -tilt * 0.5))
        key(jig, f, rot=(jigx, 0.0, 0.0))
        key(cape, f, rot=(capex, 0.0, 0.0))
        key(cape2, f, rot=(cape2x, 0.0, 0.0))
        key(arm_l, f, rot=(0.0, 0.0, 1.2 if f in (16, 46) else 0.0))
        key(arm_r, f, rot=(0.0, 0.0, -1.2 if f in (16, 46) else 0.0))

    # blink at 36-44, then open
    key_face(arm, 1, blink=0.0)
    key_face(arm, 35, blink=0.0)
    key_face(arm, 38, blink=1.0)
    key_face(arm, 41, blink=1.0)
    key_face(arm, 44, blink=0.0)
    key_face(arm, 61, blink=0.0)
    finish_action(act, 1, 61)
    return act, 60


def build_walk(arm):
    act = new_action(arm, "Walk")
    hips = arm.pose.bones["CTRL_hips"]
    head = arm.pose.bones["CTRL_head"]
    cap = arm.pose.bones["CTRL_cap"]
    jig = arm.pose.bones["cap_jiggle"]
    cape = arm.pose.bones["CTRL_cape"]
    cape2 = arm.pose.bones["cape_02"]
    leg_l = arm.pose.bones["CTRL_leg.L"]
    leg_r = arm.pose.bones["CTRL_leg.R"]
    arm_l = arm.pose.bones["CTRL_arm.L"]
    arm_r = arm.pose.bones["CTRL_arm.R"]

    # Contact L at 1, contact R at 13, wrap at 25. The swing angles are kept
    # small because the legs are straight stubs and larger angles dig the heels
    # into the floor.
    for f, lz, rz, dz, tilt, headz, armx in (
        (1, 16.0, -10.0, 0.000, 2.6, -1.6, -13.0),
        (7, 0.0, 0.0, 0.010, -2.8, 0.0, 0.0),
        (13, -10.0, 16.0, 0.000, -2.6, 1.6, 13.0),
        (19, 0.0, 0.0, 0.010, 2.8, 0.0, 0.0),
        (25, 16.0, -10.0, 0.000, 2.6, -1.6, -13.0),
    ):
        key(leg_l, f, rot=(lz, 0.0, 0.0))
        key(leg_r, f, rot=(rz, 0.0, 0.0))
        key(hips, f, loc=(0.0, dz, 0.0), rot=(3.0, 0.0, tilt))
        key(head, f, rot=(-2.0, 1.5 if f in (1, 25) else -1.5, headz))
        key(cap, f, rot=(-1.0 if f in (1, 13, 25) else 1.0, 0.0, 0.0))
        key(jig, f, rot=(1.8 if f in (1, 13, 25) else -1.2, 0.0, 0.0))
        key(cape, f, rot=(3.0 if f in (1, 13, 25) else 5.5, 0.0, 0.0))
        key(cape2, f, rot=(2.0 if f in (1, 13, 25) else 4.5, 0.0, 0.0))
        key(arm_l, f, rot=(armx, 0.0, 0.0))
        key(arm_r, f, rot=(-armx, 0.0, 0.0))

    # one blink per cycle
    key_face(arm, 1, blink=0.0)
    key_face(arm, 19, blink=0.0)
    key_face(arm, 21, blink=1.0)
    key_face(arm, 23, blink=1.0)
    key_face(arm, 25, blink=0.0)
    finish_action(act, 1, 25)
    return act, 24


def build_run(arm):
    act = new_action(arm, "Run")
    hips = arm.pose.bones["CTRL_hips"]
    head = arm.pose.bones["CTRL_head"]
    cap = arm.pose.bones["CTRL_cap"]
    jig = arm.pose.bones["cap_jiggle"]
    cape = arm.pose.bones["CTRL_cape"]
    cape2 = arm.pose.bones["cape_02"]
    leg_l = arm.pose.bones["CTRL_leg.L"]
    leg_r = arm.pose.bones["CTRL_leg.R"]
    arm_l = arm.pose.bones["CTRL_arm.L"]
    arm_r = arm.pose.bones["CTRL_arm.R"]

    # Bouncy scamper: contact at 1/9, airborne at 5/13, wrap 17. A straight-leg
    # stride would either float the front foot or bury the back heel, so the
    # contact pose keeps the legs near vertical and the bounce does the work.
    for f, lz, rz, dz, tilt, headz, armx, squash in (
        (1, 14.0, -14.0, 0.000, 1.8, -1.5, -30.0, 0.970),
        (5, 24.0, -24.0, 0.065, 0.0, 0.0, 0.0, 1.000),
        (9, -14.0, 14.0, 0.000, -1.8, 1.5, 30.0, 0.970),
        (13, -24.0, 24.0, 0.065, 0.0, 0.0, 0.0, 1.000),
        (17, 14.0, -14.0, 0.000, 1.8, -1.5, -30.0, 0.970),
    ):
        key(leg_l, f, rot=(lz, 0.0, 0.0))
        key(leg_r, f, rot=(rz, 0.0, 0.0))
        key(hips, f, loc=(0.0, dz, 0.0), rot=(9.0, 0.0, tilt), scale=(1.0, squash, 1.0))
        key(head, f, rot=(-7.0, 1.2 if f in (1, 17) else -1.2, headz))
        key(cap, f, rot=(-2.0 if f in (1, 9, 17) else 2.0, 0.0, 0.0))
        key(jig, f, rot=(3.0 if f in (1, 9, 17) else -2.0, 0.0, 0.0))
        key(cape, f, rot=(11.0 if f in (1, 9, 17) else 14.0, 0.0, 0.0))
        key(cape2, f, rot=(8.0 if f in (1, 9, 17) else 12.0, 0.0, 0.0))
        key(arm_l, f, rot=(armx, 0.0, 4.0))
        key(arm_r, f, rot=(-armx, 0.0, -4.0))

    key_face(arm, 1, mouth_open=0.12)
    key_face(arm, 9, mouth_open=0.12)
    key_face(arm, 17, mouth_open=0.12)
    finish_action(act, 1, 17)
    return act, 16


def build_jump(arm):
    act = new_action(arm, "Jump")
    hips = arm.pose.bones["CTRL_hips"]
    head = arm.pose.bones["CTRL_head"]
    cap = arm.pose.bones["CTRL_cap"]
    jig = arm.pose.bones["cap_jiggle"]
    cape = arm.pose.bones["CTRL_cape"]
    cape2 = arm.pose.bones["cape_02"]
    leg_l = arm.pose.bones["CTRL_leg.L"]
    leg_r = arm.pose.bones["CTRL_leg.R"]
    arm_l = arm.pose.bones["CTRL_arm.L"]
    arm_r = arm.pose.bones["CTRL_arm.R"]
    spine = arm.pose.bones["spine_01"]

    # f, hips dz, squash, hips pitch, legs, arms, head pitch, cape, face
    poses = [
        (1, 0.000, 1.000, 0.0, 0.0, 0.0, 0.0, 0.0),
        (5, -0.020, 0.920, 7.0, 6.0, -26.0, 6.0, 5.0),      # anticipation squat
        (8, 0.090, 1.060, -2.0, -18.0, 32.0, -7.0, 12.0),   # launch stretch
        (14, 0.360, 1.000, -1.0, 16.0, 22.0, -4.0, 18.0),   # apex tuck
        (18, 0.190, 1.010, 2.0, 2.0, 12.0, 1.0, 22.0),      # fall
        (22, -0.002, 0.960, 5.0, -6.0, -14.0, 5.0, 4.0),    # contact
        (23, -0.009, 0.930, 7.5, -4.0, -17.0, 6.5, 0.0),    # compress
        (25, -0.015, 0.900, 9.0, -2.0, -20.0, 8.0, -5.0),   # squash
        (28, 0.006, 1.015, -2.0, 2.0, 5.0, -2.0, 2.0),      # rebound
        (30, 0.000, 1.000, 0.0, 0.0, 0.0, 0.0, 0.0),
    ]
    for f, dz, sz, pitch, legs, arms, headp, capex in poses:
        # Local Y is world Z for this bone, so vertical squash/stretch goes in
        # the Y slot; X/Z carry the widening.
        widen = 1.0 + (1.0 - sz) * 0.75
        key(hips, f, loc=(0.0, dz, 0.0), rot=(pitch, 0.0, 0.0), scale=(widen, sz, widen))
        key(spine, f, rot=(pitch * 0.45, 0.0, 0.0))
        key(head, f, rot=(headp, 0.0, 0.0))
        key(cap, f, rot=(-headp * 0.35, 0.0, 0.0))
        key(jig, f, rot=(headp * 0.6, 0.0, 0.0))
        key(leg_l, f, rot=(legs, 0.0, 0.0))
        key(leg_r, f, rot=(legs * 0.85, 0.0, 0.0))
        key(arm_l, f, rot=(arms, 0.0, 6.0))
        key(arm_r, f, rot=(arms, 0.0, -6.0))
        key(cape, f, rot=(capex, 0.0, 0.0))
        key(cape2, f, rot=(capex * 0.75, 0.0, 0.0))

    # face: focused -> surprised at apex -> happy landing -> neutral
    key_face(arm, 1, blink=0.0, happy=0.0, surprised=0.0, mouth_open=0.0, mouth_o=0.0)
    key_face(arm, 5, surprised=0.0, mouth_open=0.0)
    key_face(arm, 9, surprised=0.75, mouth_o=0.55, mouth_open=0.0)
    key_face(arm, 15, surprised=0.65, mouth_o=0.65, mouth_open=0.0)
    key_face(arm, 22, surprised=0.15, mouth_o=0.1, mouth_open=0.3, happy=0.4)
    key_face(arm, 26, surprised=0.0, mouth_o=0.0, mouth_open=0.45, happy=0.9)
    key_face(arm, 30, surprised=0.0, mouth_o=0.0, mouth_open=0.0, happy=0.0)
    finish_action(act, 1, 30)
    return act, 30


def build_wave(arm):
    act = new_action(arm, "Wave")
    hips = arm.pose.bones["CTRL_hips"]
    head = arm.pose.bones["CTRL_head"]
    cap = arm.pose.bones["CTRL_cap"]
    jig = arm.pose.bones["cap_jiggle"]
    cape = arm.pose.bones["CTRL_cape"]
    cape2 = arm.pose.bones["cape_02"]
    arm_r = arm.pose.bones["CTRL_arm.R"]
    arm_l = arm.pose.bones["CTRL_arm.L"]
    csr = arm.pose.bones["CTRL_cape_side.R"]
    csl = arm.pose.bones["CTRL_cape_side.L"]

    # The hand comes forward of the cloak, then rocks out/in three times.
    # f, hips dz, cap x, head y, head z, arm loc, arm rot, cape side, happy, mouth open
    beats = [
        (1, 0.000, 0.00, 0.0, 0.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0.0, 0.0, 0.0),
        (5, 0.006, -1.0, 6.0, -2.0, (0.05, 0.16, 0.0), (45.0, 0.0, 45.0), 30.0, 0.45, 0.0),
        (9, 0.012, 1.2, 8.0, -3.0, (0.08, 0.22, 0.0), (60.0, 0.0, 55.0), 55.0, 1.00, 0.35),
        (13, 0.002, -0.6, 7.0, -2.0, (0.08, 0.22, 0.0), (60.0, 0.0, 22.0), 50.0, 0.95, 0.18),
        (17, 0.012, 1.2, 8.0, -3.0, (0.08, 0.22, 0.0), (60.0, 0.0, 55.0), 55.0, 1.00, 0.35),
        (21, 0.002, -0.6, 7.0, -2.0, (0.08, 0.22, 0.0), (60.0, 0.0, 22.0), 50.0, 0.95, 0.18),
        (25, 0.012, 1.2, 8.0, -3.0, (0.08, 0.22, 0.0), (60.0, 0.0, 50.0), 55.0, 1.00, 0.35),
        (30, 0.004, 0.2, 7.0, -1.5, (0.07, 0.20, 0.0), (58.0, 0.0, 38.0), 45.0, 0.95, 0.15),
        (35, 0.000, 0.0, 4.0, 0.0, (0.02, 0.06, 0.0), (20.0, 0.0, 12.0), 15.0, 0.55, 0.0),
        (40, 0.000, 0.0, 0.0, 0.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0.0, 0.0, 0.0),
    ]
    for f, dz, capx, heady, headz, (ly, lz, _), (rx, ry, rz), cs, happy, mo in beats:
        key(hips, f, loc=(0.0, dz, 0.0), rot=(0.0, 0.0, -headz * 0.4))
        key(head, f, rot=(-0.5, heady, headz))
        key(cap, f, rot=(capx, 0.0, -headz * 0.6))
        key(jig, f, rot=(-capx * 1.4, 0.0, 0.0))
        key(cape, f, rot=(2.0 if f in (9, 17, 25) else 0.5, 0.0, 0.0))
        key(cape2, f, rot=(3.0 if f in (9, 17, 25) else 1.0, 0.0, 0.0))
        key(csr, f, rot=(cs, 0.0, 0.0))
        key(csl, f, rot=(cs * 0.15, 0.0, 0.0))
        key(arm_r, f, loc=(0.0, ly, lz), rot=(rx, ry, rz))
        key(arm_l, f, rot=(0.0, 0.0, -2.0 if f in (9, 17, 25) else 0.0))
        key_face(arm, f, happy=happy, mouth_open=mo)

    key_face(arm, 31, blink=0.0)
    key_face(arm, 34, blink=1.0)
    key_face(arm, 36, blink=1.0)
    key_face(arm, 38, blink=0.0)
    finish_action(act, 1, 40)
    return act, 40


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def eval_world_verts(obj, dg):
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    vs = [ev.matrix_world @ v.co for v in me.vertices]
    ps = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return vs, ps


def bbox_center(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return (mn + mx) / 2.0


def validate_action(arm, name, act, start, end, loop):
    scene = bpy.context.scene
    ad = arm.animation_data
    ad.action = act
    head = bpy.data.objects["Head"]
    cap_objs = [bpy.data.objects[n] for n in (
        "Hat_Cap", "Hat_Rim", "Hat_Front_Patch", "Hat_Spot_Large",
        "Hat_Spot_Medium", "Hat_Spot_Small", "Hat_Bump", "Hat_Bump_Curl", "Hat_Curl",
    )]
    legs = [bpy.data.objects["Leg_L"], bpy.data.objects["Leg_R"]]

    max_inside = 0
    bad_frames = []
    foot_min = 1e9
    foot_max = -1e9
    foot_min_frame = None
    for f in range(start, end + 1):
        scene.frame_set(f)
        scene_update()
        dg = bpy.context.evaluated_depsgraph_get()
        hv, hp = eval_world_verts(head, dg)
        # Head center/radius must be measured per frame: the jump translates and
        # scales the whole character, so a rest-pose center gives false hits.
        hmn = Vector((min(v[i] for v in hv) for i in range(3)))
        hmx = Vector((max(v[i] for v in hv) for i in range(3)))
        head_c = (hmn + hmx) / 2.0
        outer_r = max(hmx - hmn) / 2.0 * 1.15
        bvh = BVHTree.FromPolygons(hv, hp)
        inside = 0
        for obj in cap_objs:
            cv, _ = eval_world_verts(obj, dg)
            for co in cv:
                loc, nrm, idx, dist = bvh.find_nearest(co)
                if loc is None:
                    continue
                if (co - loc).dot(nrm) < -0.001 and (co - head_c).length > outer_r:
                    inside += 1
        max_inside = max(max_inside, inside)
        if inside:
            bad_frames.append((f, inside))
        zs = []
        for obj in legs:
            lv, _ = eval_world_verts(obj, dg)
            zs.extend(v.z for v in lv)
        if zs:
            zmin = min(zs)
            if zmin < foot_min:
                foot_min = zmin
                foot_min_frame = f
            foot_max = max(foot_max, zmin)

    loop_err = None
    if loop:
        scene.frame_set(start)
        scene_update()
        a = {pb.name: pb.matrix.copy() for pb in arm.pose.bones}
        scene.frame_set(end)
        scene_update()
        b = {pb.name: pb.matrix.copy() for pb in arm.pose.bones}
        err = 0.0
        for n in a:
            for i in range(4):
                for j in range(4):
                    err = max(err, abs(a[n][i][j] - b[n][i][j]))
        loop_err = rf(err, 7)

    stats = {
        "action": name,
        "frames": [start, end],
        "loop": loop,
        "loop_matrix_error": loop_err,
        "cap_outer_inside_max": max_inside,
        "cap_bad_frames": bad_frames[:10],
        "foot_min_z": rf(foot_min, 4),
        "foot_min_frame": foot_min_frame,
        "foot_max_of_frame_min_z": rf(foot_max, 4),
    }
    log(f"  validate {name}: {stats}")
    return stats


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------

def setup_preview():
    scene = bpy.context.scene
    cam = bpy.data.objects["Preview_Cam"]
    scene.camera = cam
    cam.data.lens = 58
    cam.location = (3.3, -4.5, 1.75)
    target = Vector((0.0, 0.0, 1.02))
    cam.rotation_euler = (target - cam.location).normalized().to_track_quat("-Z", "Y").to_euler()

    scene.render.resolution_x = 480
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    try:
        scene.eevee.taa_render_samples = 24
    except Exception:
        pass
    # This Blender build ships without FFMPEG output, so frames are rendered as
    # PNG and encoded with the system ffmpeg afterwards.
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    scene.render.use_file_extension = True
    log(f"Preview: 480x480, {scene.render.engine}, {FPS} fps, PNG -> ffmpeg")


def render_preview(arm, name, act, start, end, poster_frame):
    import shutil
    import subprocess

    scene = bpy.context.scene
    reset_pose(arm)
    arm.animation_data.action = act
    scene.frame_start = start
    scene.frame_end = end
    scene.frame_set(start)
    scene_update()

    # poster first (PNG), then the frame sequence
    scene.render.filepath = os.path.join(PREVIEW_DIR, f"{name}_poster.png")
    scene.frame_set(poster_frame)
    scene_update()
    bpy.ops.render.render(write_still=True)

    frames_dir = os.path.join(PREVIEW_DIR, "frames", name)
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.filepath = os.path.join(frames_dir, name)
    scene.frame_set(start)
    bpy.ops.render.render(animation=True)

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    mp4 = os.path.join(PREVIEW_DIR, f"{name}.mp4")
    cmd = [
        ffmpeg, "-y", "-framerate", str(FPS),
        "-i", os.path.join(frames_dir, f"{name}%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-movflags", "+faststart", mp4,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        shutil.rmtree(frames_dir, ignore_errors=True)
        log(f"  encoded {name}.mp4 ({end - start + 1} frames) + poster")
    else:
        log(f"  ffmpeg FAILED for {name}: {proc.stderr[-400:]}")
        log(f"  PNG frames kept in {frames_dir}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    scene = bpy.context.scene
    scene.render.fps = FPS
    arm = bpy.data.objects[ARM_NAME]
    arm.animation_data_create()

    # remove any prior test actions/tracks so reruns are idempotent
    for tr in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(tr)
    for act in list(bpy.data.actions):
        if act.name in {"Idle", "Walk", "Run", "Jump", "Wave"}:
            bpy.data.actions.remove(act)
    arm.animation_data.action = None
    reset_pose(arm)

    log("Building actions at 24 fps")
    builders = [
        ("Idle", build_idle, 60, 31),
        ("Walk", build_walk, 24, 7),
        ("Run", build_run, 16, 5),
        ("Jump", build_jump, 30, 14),
        ("Wave", build_wave, 40, 9),
    ]
    built = {}
    for name, fn, display_len, poster in builders:
        act, _ = fn(arm)
        built[name] = (act, display_len, poster)

    log("Validating actions")
    stats = []
    for name, fn, display_len, poster in builders:
        act = built[name][0]
        loop = name in {"Idle", "Walk", "Run"}
        stats.append(validate_action(arm, name, act, 1, 1 + display_len if loop else display_len, loop))

    setup_preview()
    log("Rendering previews")
    for name, fn, display_len, poster in builders:
        act = built[name][0]
        end = display_len + 1 if name in {"Idle", "Walk", "Run"} else display_len
        render_preview(arm, name, act, 1, display_len, poster)

    # NLA: one track per action, only Idle audible by default.
    ad = arm.animation_data
    ad.action = None
    reset_pose(arm)
    for name, fn, display_len, poster in builders:
        act = built[name][0]
        tr = ad.nla_tracks.new()
        tr.name = name
        strip = tr.strips.new(name, 1, act)
        strip.name = name
        if name in {"Idle", "Walk", "Run"}:
            # The action keeps a wrap key one frame past the display range so
            # the last displayed frame interpolates cleanly. Trim the NLA strip
            # to the display length so the duplicate frame is not played twice.
            strip.action_frame_end = display_len
        tr.mute = name != "Idle"
        log(f"  NLA track {name}: strip {strip.frame_start:.0f}-{strip.frame_end:.0f}, mute={tr.mute}")

    scene.frame_start = 1
    scene.frame_end = 61
    scene.frame_set(1)
    scene_update()

    out_blend = os.path.join(OUT_DIR, "04_animated.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    log(f"Saved: {out_blend}")

    report = {
        "fps": FPS,
        "armature": ARM_NAME,
        "actions": [
            {
                "name": name,
                "display_frames": built[name][1],
                "action_range": [rf(built[name][0].frame_start), rf(built[name][0].frame_end)],
                "fake_user": bool(built[name][0].use_fake_user),
            }
            for name, fn, dl, p in builders
        ],
        "validation": stats,
        "nla_tracks": [
            {"name": tr.name, "mute": tr.mute, "strips": [s.name for s in tr.strips]}
            for tr in ad.nla_tracks
        ],
        "cap_limit_degrees": 8,
    }
    with open(os.path.join(OUT_DIR, "04_anim.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    with open(os.path.join(OUT_DIR, "04_anim.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
    log("Done")


main()
