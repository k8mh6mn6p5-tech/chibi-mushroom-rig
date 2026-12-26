"""
06_verify.py - Final integrity audit of the handoff blend and GLB.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b output/Chibi_mushroom_rigged.blend \
      --python scripts/06_verify.py

Output:
  output/06_verify.json
  output/06_verify.txt
"""

import bpy
import hashlib
import json
import os
import struct

PROJECT = "/Users/yonan/Downloads/chibi_mushroom_rig"
OUT_DIR = os.path.join(PROJECT, "output")
SRC = "/Users/yonan/Downloads/Chibi mushroom.blend"
LOG = []
ARM_NAME = "ARM_ChibiMushroom"


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_glb(path):
    with open(path, "rb") as fh:
        magic, version, length = struct.unpack("<4sII", fh.read(12))
        clen, ctype = struct.unpack("<II", fh.read(8))
        data = json.loads(fh.read(clen).decode("utf-8"))
        return data, version, length


def main():
    scene = bpy.context.scene
    arm = bpy.data.objects.get(ARM_NAME)
    report = {"source": {}, "rig": {}, "weights": {}, "shape_keys": {}, "actions": {}, "glb": {}}

    src_stat = os.stat(SRC)
    report["source"] = {
        "path": SRC,
        "bytes": src_stat.st_size,
        "mtime": src_stat.st_mtime,
        "sha256": sha256(SRC),
        "note": "source is never written by the pipeline",
    }
    log(f"Source: {SRC} ({src_stat.st_size} bytes) sha256={report['source']['sha256'][:16]}...")

    # Rig
    bones = list(arm.data.bones)
    def_col = arm.data.collections.get("DEF")
    ctrl_col = arm.data.collections.get("CTRL")
    report["rig"] = {
        "armature": ARM_NAME,
        "bones": len(bones),
        "deform_bones": sum(1 for b in bones if b.use_deform),
        "controllers": sum(1 for b in bones if not b.use_deform),
        "def_collection_hidden": (not def_col.is_visible) if def_col else None,
        "ctrl_collection_visible": ctrl_col.is_visible if ctrl_col else None,
        "wgt_collection_hidden": bpy.data.collections["WGT"].hide_viewport if "WGT" in bpy.data.collections else None,
        "custom_shapes": sum(1 for pb in arm.pose.bones if pb.custom_shape is not None),
        "cap_constraint": None,
        "face_props": [],
    }
    for c in arm.pose.bones["CTRL_cap"].constraints:
        if c.type == "LIMIT_ROTATION":
            report["rig"]["cap_constraint"] = {
                "name": c.name,
                "limit_x": [round(c.min_x, 4), round(c.max_x, 4)],
                "limit_z": [round(c.min_z, 4), round(c.max_z, 4)],
            }
    face = arm.pose.bones["CTRL_face"]
    for k in ("blink", "happy", "sad", "angry", "mouth_open", "mouth_o", "surprised"):
        report["rig"]["face_props"].append({"name": k, "value": round(face[k], 3)})
    log(f"Rig: {report['rig']['bones']} bones, {report['rig']['deform_bones']} deform, "
        f"{report['rig']['custom_shapes']} custom shapes, cap clamp {report['rig']['cap_constraint']}")

    # Weights + shape keys
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    total_verts = 0
    unweighted = 0
    bad_mod = []
    for o in meshes:
        total_verts += len(o.data.vertices)
        if not any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers):
            bad_mod.append(o.name)
        names = {vg.index for vg in o.vertex_groups}
        for v in o.data.vertices:
            s = sum(g.weight for g in v.groups if g.group in names and g.weight > 1e-8)
            if s <= 1e-8:
                unweighted += 1
    report["weights"] = {
        "skinned_meshes": len(meshes),
        "total_vertices": total_verts,
        "unweighted_vertices": unweighted,
        "meshes_missing_modifier": bad_mod,
    }
    log(f"Weights: {len(meshes)} meshes, {total_verts} verts, unweighted={unweighted}, missing modifiers={bad_mod}")

    keys = {}
    drivers = 0
    for o in meshes:
        if o.data.shape_keys:
            kb = o.data.shape_keys.key_blocks
            keys[o.name] = [k.name for k in kb]
            for k in kb:
                if k.name == "Basis":
                    continue
                if k.driver_add and k.id_data.animation_data:
                    pass
            drivers += len(o.data.shape_keys.animation_data.drivers) if o.data.shape_keys.animation_data else 0
    report["shape_keys"] = {"meshes": keys, "driver_count": drivers}
    log(f"Shape keys: {len(keys)} meshes, {drivers} drivers")

    # Actions / NLA
    ad = arm.animation_data
    acts = []
    for name in ("Idle", "Walk", "Run", "Jump", "Wave"):
        a = bpy.data.actions.get(name)
        acts.append({
            "name": name,
            "exists": a is not None,
            "fake_user": bool(a.use_fake_user) if a else None,
            "range": [round(a.frame_start, 1), round(a.frame_end, 1)] if a else None,
        })
    report["actions"] = {
        "actions": acts,
        "nla": [
            {
                "name": t.name,
                "mute": t.mute,
                "strips": [
                    {
                        "name": s.name,
                        "frames": [s.frame_start, s.frame_end],
                        "action_frames": [s.action_frame_start, s.action_frame_end],
                    }
                    for s in t.strips
                ],
            }
            for t in ad.nla_tracks
        ] if ad else [],
        "active_action": ad.action.name if ad and ad.action else None,
        "fps": scene.render.fps,
        "scene_range": [scene.frame_start, scene.frame_end],
    }
    log(f"Actions: {[a['name'] for a in acts]}, NLA tracks={len(report['actions']['nla'])}, fps={scene.render.fps}")

    # GLB
    glb_path = os.path.join(OUT_DIR, "Chibi_mushroom.glb")
    gltf, ver, length = read_glb(glb_path)
    anims = []
    for a in gltf.get("animations", []):
        paths = {}
        for c in a.get("channels", []):
            p = c.get("target", {}).get("path", "?")
            paths[p] = paths.get(p, 0) + 1
        anims.append({"name": a.get("name"), "channels": len(a.get("channels", [])), "paths": paths})
    report["glb"] = {
        "path": glb_path,
        "bytes": os.path.getsize(glb_path),
        "version": ver,
        "nodes": len(gltf.get("nodes", [])),
        "meshes": len(gltf.get("meshes", [])),
        "skins": len(gltf.get("skins", [])),
        "animations": anims,
        "extensions": gltf.get("extensionsUsed", []),
    }
    log(f"GLB: {report['glb']['bytes']/1024/1024:.2f} MB, {len(anims)} animations, "
        f"{report['glb']['meshes']} meshes, {report['glb']['skins']} skin")

    # Deliverables
    files = {}
    for name in ("Chibi_mushroom_rigged.blend", "Chibi_mushroom.glb", "03_rigged.blend", "04_animated.blend"):
        p = os.path.join(OUT_DIR, name)
        files[name] = os.path.getsize(p) if os.path.exists(p) else None
    for name in ("Idle", "Walk", "Run", "Jump", "Wave"):
        p = os.path.join(OUT_DIR, "preview", f"{name}.mp4")
        files[f"preview/{name}.mp4"] = os.path.getsize(p) if os.path.exists(p) else None
    report["files"] = files
    log(f"Files: {files}")

    with open(os.path.join(OUT_DIR, "06_verify.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    with open(os.path.join(OUT_DIR, "06_verify.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")


main()
