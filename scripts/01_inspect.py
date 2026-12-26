"""
01_inspect.py - Read-only inspection of Chibi_mushroom.blend.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b "/Users/yonan/Downloads/Chibi mushroom.blend" \
      --python "/Users/yonan/Downloads/chibi_mushroom_rig/scripts/01_inspect.py"

Writes:
  output/01_inspect.json   (machine-readable summary for later steps)
  output/01_inspect.txt    (human-readable log)
  output/01_preview.png    (optional quick preview, not saved into the .blend)

This script never saves the source .blend.
"""

import bpy
import json
import math
import os
from mathutils import Vector

OUT_DIR = "/Users/yonan/Downloads/chibi_mushroom_rig/output"
os.makedirs(OUT_DIR, exist_ok=True)

LOG_LINES = []


def log(*args):
    line = " ".join(str(a) for a in args)
    print(line)
    LOG_LINES.append(line)


def rf(x, n=5):
    try:
        return round(float(x), n)
    except Exception:
        return None


def vlist(v, n=5):
    return [rf(c, n) for c in v]


def world_bbox(obj):
    try:
        pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    except Exception:
        return None
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    return {"min": vlist(mn), "max": vlist(mx), "size": vlist(Vector(mx) - Vector(mn))}


def action_info(act):
    info = {
        "name": act.name,
        "frame_range": [rf(act.frame_range[0], 3), rf(act.frame_range[1], 3)],
        "use_fake_user": bool(act.use_fake_user),
        "fcurves": None,
        "slots": [],
        "layers": [],
    }
    try:
        info["fcurves"] = len(act.fcurves)
    except Exception:
        pass
    try:
        info["slots"] = [s.identifier for s in act.slots]
    except Exception:
        pass
    try:
        info["layers"] = [ly.name for ly in act.layers]
    except Exception:
        pass
    return info


def mesh_info(obj):
    me = obj.data
    info = {
        "verts": len(me.vertices),
        "edges": len(me.edges),
        "polys": len(me.polygons),
        "materials": [m.name if m else None for m in me.materials],
        "vertex_groups": [g.name for g in obj.vertex_groups],
        "uv_layers": [u.name for u in me.uv_layers],
        "color_attributes": [c.name for c in me.color_attributes],
        "shape_keys": [],
        "has_custom_normals": bool(getattr(me, "has_custom_normals", False)),
    }
    if me.shape_keys:
        info["shape_keys"] = [
            {"name": kb.name, "value": rf(kb.value, 4), "mute": bool(kb.mute)}
            for kb in me.shape_keys.key_blocks
        ]
    return info


def modifier_info(obj):
    out = []
    for m in obj.modifiers:
        d = {
            "name": m.name,
            "type": m.type,
            "show_viewport": bool(m.show_viewport),
            "show_render": bool(m.show_render),
        }
        for attr in ("levels", "render_levels", "thickness", "width", "ratio",
                     "subdivision_type", "operation", "object", "target"):
            try:
                val = getattr(m, attr)
                if isinstance(val, bpy.types.Object):
                    val = val.name
                if isinstance(val, (int, float, str, bool)):
                    d[attr] = val
            except Exception:
                pass
        out.append(d)
    return out


def build_report():
    scn = bpy.context.scene
    report = {
        "blender_version": bpy.app.version_string,
        "filepath": bpy.data.filepath,
        "scene": {
            "name": scn.name,
            "fps": scn.render.fps,
            "fps_base": rf(scn.render.fps_base, 4),
            "frame_start": scn.frame_start,
            "frame_end": scn.frame_end,
            "unit_scale": rf(scn.unit_settings.scale_length, 5),
            "engine": scn.render.engine,
            "resolution": [scn.render.resolution_x, scn.render.resolution_y],
        },
        "collections": [],
        "objects": [],
        "armatures": [],
        "actions": [action_info(a) for a in bpy.data.actions],
        "materials": [],
        "images": [],
        "object_count": len(bpy.data.objects),
        "mesh_count": len(bpy.data.meshes),
        "armature_count": len(bpy.data.armatures),
    }

    def walk_collections(col, depth=0):
        entry = {
            "name": col.name,
            "depth": depth,
            "objects": [o.name for o in col.objects],
            "children": [c.name for c in col.children],
            "hide_viewport": bool(col.hide_viewport),
            "hide_render": bool(col.hide_render),
        }
        report["collections"].append(entry)
        for c in col.children:
            walk_collections(c, depth + 1)

    walk_collections(scn.collection)

    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        entry = {
            "name": obj.name,
            "type": obj.type,
            "parent": obj.parent.name if obj.parent else None,
            "parent_type": obj.parent_type if obj.parent else None,
            "collections": [c.name for c in obj.users_collection],
            "location": vlist(obj.location),
            "rotation_euler": vlist(obj.rotation_euler),
            "rotation_mode": obj.rotation_mode,
            "scale": vlist(obj.scale),
            "dimensions": vlist(obj.dimensions),
            "world_bbox": world_bbox(obj),
            "matrix_world_translation": vlist(obj.matrix_world.translation),
            "matrix_world_scale": vlist(obj.matrix_world.to_scale()),
            "matrix_parent_inverse_is_identity": obj.matrix_parent_inverse == obj.matrix_parent_inverse.Identity(4),
            "hide_viewport": bool(obj.hide_viewport),
            "hide_render": bool(obj.hide_render),
            "visible_get": bool(obj.visible_get()),
            "modifiers": modifier_info(obj),
            "custom_properties": {
                k: (v if isinstance(v, (int, float, str, bool)) else str(v))
                for k, v in obj.items()
                if k != "_RNA_UI"
            },
            "animation_data": None,
            "data_name": getattr(obj.data, "name", None) if obj.data else None,
        }
        # transform-applied heuristic (local, ignoring parent)
        entry["local_transform_identity"] = (
            max(abs(c) for c in obj.location) < 1e-6
            and max(abs(c) for c in obj.rotation_euler) < 1e-6
            and max(abs(c - 1.0) for c in obj.scale) < 1e-6
        )

        if obj.type == "MESH":
            entry["mesh"] = mesh_info(obj)

        if obj.type == "ARMATURE":
            arm = {
                "name": obj.name,
                "data": obj.data.name,
                "display_type": obj.data.display_type,
                "pose_position": obj.data.pose_position,
                "bones": [],
            }
            for b in obj.data.bones:
                arm["bones"].append({
                    "name": b.name,
                    "parent": b.parent.name if b.parent else None,
                    "use_connect": bool(b.use_connect),
                    "use_deform": bool(b.use_deform),
                    "head_local": vlist(b.head_local),
                    "tail_local": vlist(b.tail_local),
                    "length": rf(b.length),
                })
            report["armatures"].append(arm)

        ad = obj.animation_data
        if ad:
            entry["animation_data"] = {
                "action": ad.action.name if ad.action else None,
                "action_slot": getattr(ad.action_slot, "identifier", None) if getattr(ad, "action_slot", None) else None,
                "nla_tracks": [
                    {
                        "name": t.name,
                        "mute": bool(t.mute),
                        "strips": [
                            {
                                "name": s.name,
                                "action": s.action.name if s.action else None,
                                "frame_start": rf(s.frame_start, 3),
                                "frame_end": rf(s.frame_end, 3),
                                "repeat": rf(s.repeat, 3),
                                "scale": rf(s.scale, 3),
                            }
                            for s in t.strips
                        ],
                    }
                    for t in ad.nla_tracks
                ],
                "drivers": [
                    {"data_path": d.data_path, "array_index": d.array_index}
                    for d in ad.drivers
                ],
            }

        report["objects"].append(entry)

    for mat in sorted(bpy.data.materials, key=lambda m: m.name):
        m = {
            "name": mat.name,
            "users": mat.users,
            "use_nodes": bool(mat.use_nodes),
            "node_types": [],
            "base_color": None,
            "roughness": None,
            "subsurface": None,
            "alpha_mode": getattr(mat, "surface_render_method", None),
        }
        if mat.use_nodes and mat.node_tree:
            m["node_types"] = sorted({n.type for n in mat.node_tree.nodes})
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                try:
                    m["base_color"] = vlist(bsdf.inputs["Base Color"].default_value, 4)
                except Exception:
                    pass
                try:
                    m["roughness"] = rf(bsdf.inputs["Roughness"].default_value, 4)
                except Exception:
                    pass
                try:
                    m["subsurface"] = rf(bsdf.inputs["Subsurface Weight"].default_value, 4)
                except Exception:
                    pass
        report["materials"].append(m)

    for img in bpy.data.images:
        report["images"].append({
            "name": img.name,
            "filepath": img.filepath,
            "size": list(img.size),
            "packed": bool(img.packed_file),
        })

    return report


def print_summary(rep):
    log("=" * 78)
    log("CHIBI MUSHROOM - INSPECTION")
    log("=" * 78)
    log(f"Blender      : {rep['blender_version']}")
    log(f"File         : {rep['filepath']}")
    log(f"Scene        : {rep['scene']['name']}  fps={rep['scene']['fps']}  "
        f"frames={rep['scene']['frame_start']}..{rep['scene']['frame_end']}  "
        f"engine={rep['scene']['engine']}")
    log(f"Counts       : {rep['object_count']} objects, {rep['mesh_count']} meshes, "
        f"{rep['armature_count']} armatures, {len(rep['actions'])} actions")
    log("")

    log("-" * 78)
    log("OBJECTS")
    log("-" * 78)
    for o in rep["objects"]:
        parent = o["parent"] or "-"
        line = (f"{o['name']:<28} {o['type']:<9} parent={parent:<20} "
                f"loc={o['location']} rot={o['rotation_euler']} scale={o['scale']}")
        log(line)
        if o["world_bbox"]:
            log(f"    world bbox min={o['world_bbox']['min']} max={o['world_bbox']['max']} "
                f"size={o['world_bbox']['size']}")
        if o["type"] == "MESH":
            m = o["mesh"]
            log(f"    mesh: v={m['verts']} f={m['polys']} mats={m['materials']} "
                f"vgroups={m['vertex_groups']}")
            if m["shape_keys"]:
                log(f"    shape keys: {m['shape_keys']}")
            if m["color_attributes"]:
                log(f"    color attrs: {m['color_attributes']}")
            if m["uv_layers"]:
                log(f"    uv layers: {m['uv_layers']}")
        if o["modifiers"]:
            log(f"    modifiers: {o['modifiers']}")
        if o["custom_properties"]:
            log(f"    custom props: {o['custom_properties']}")
        if o["animation_data"]:
            log(f"    anim: {o['animation_data']}")
        log("")

    log("-" * 78)
    log("ARMATURES / ANIMATION")
    log("-" * 78)
    if not rep["armatures"]:
        log("No armature found.")
    for a in rep["armatures"]:
        log(f"Armature {a['name']} ({len(a['bones'])} bones)")
        for b in a["bones"]:
            log(f"    {b['name']:<24} parent={str(b['parent']):<20} "
                f"deform={b['use_deform']} len={b['length']}")
    if not rep["actions"]:
        log("No actions found.")
    for a in rep["actions"]:
        log(f"Action {a['name']} range={a['frame_range']} fcurves={a['fcurves']} "
            f"fake_user={a['use_fake_user']} slots={a['slots']}")

    log("")
    log("-" * 78)
    log("TRANSFORM STATUS (local, ignoring parent)")
    log("-" * 78)
    not_applied = [o["name"] for o in rep["objects"]
                   if o["type"] == "MESH" and not o["local_transform_identity"]]
    log(f"Meshes with non-identity local transform: {not_applied if not_applied else 'none'}")

    log("")
    log("-" * 78)
    log("PART GROUPING (by collection / name prefix)")
    log("-" * 78)
    groups = {}
    for o in rep["objects"]:
        if o["type"] != "MESH":
            continue
        colls = o["collections"] or ["<none>"]
        groups.setdefault(colls[0], []).append(o["name"])
    for g, names in sorted(groups.items()):
        log(f"{g}: {names}")


def render_preview():
    """Temporary camera/lights; nothing is saved back to the source file."""
    try:
        scn = bpy.context.scene
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
        if not meshes:
            log("Preview: no renderable meshes.")
            return None
        mn = Vector((1e9, 1e9, 1e9))
        mx = Vector((-1e9, -1e9, -1e9))
        for o in meshes:
            for c in o.bound_box:
                p = o.matrix_world @ Vector(c)
                for i in range(3):
                    mn[i] = min(mn[i], p[i])
                    mx[i] = max(mx[i], p[i])
        center = (mn + mx) / 2
        size = (mx - mn)
        radius = max(size) * 1.1 + 0.5

        cam_data = bpy.data.cameras.new("__InspectCam")
        cam = bpy.data.objects.new("__InspectCam", cam_data)
        scn.collection.objects.link(cam)
        cam.location = center + Vector((radius * 0.75, -radius * 1.6, radius * 0.55))
        direction = (center - cam.location).normalized()
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = 55
        scn.camera = cam

        key_data = bpy.data.lights.new("__InspectKey", type="AREA")
        key_data.energy = 900
        key_data.size = radius * 2
        key = bpy.data.objects.new("__InspectKey", key_data)
        scn.collection.objects.link(key)
        key.location = center + Vector((radius * 1.2, -radius * 1.2, radius * 1.8))
        key.rotation_euler = (center - key.location).normalized().to_track_quat("-Z", "Y").to_euler()

        fill_data = bpy.data.lights.new("__InspectFill", type="AREA")
        fill_data.energy = 350
        fill_data.size = radius * 3
        fill = bpy.data.objects.new("__InspectFill", fill_data)
        scn.collection.objects.link(fill)
        fill.location = center + Vector((-radius * 1.4, -radius * 0.6, radius * 0.8))
        fill.rotation_euler = (center - fill.location).normalized().to_track_quat("-Z", "Y").to_euler()

        world = scn.world
        if world is None:
            world = bpy.data.worlds.new("__InspectWorld")
            scn.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.05, 0.05, 0.06, 1.0)
            bg.inputs[1].default_value = 1.0

        engines = ["BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"]
        for eng in engines:
            try:
                scn.render.engine = eng
                break
            except Exception:
                continue

        scn.render.resolution_x = 800
        scn.render.resolution_y = 800
        scn.render.resolution_percentage = 100
        scn.render.film_transparent = False
        scn.render.image_settings.file_format = "PNG"
        out = os.path.join(OUT_DIR, "01_preview.png")
        scn.render.filepath = out
        bpy.ops.render.render(write_still=True)

        # cleanup temp objects
        for o in (cam, key, fill):
            bpy.data.objects.remove(o, do_unlink=True)
        log(f"Preview written: {out}")
        return out
    except Exception as exc:
        log(f"Preview render failed (non-fatal): {exc}")
        return None


def main():
    rep = build_report()
    print_summary(rep)
    json_path = os.path.join(OUT_DIR, "01_inspect.json")
    with open(json_path, "w") as fh:
        json.dump(rep, fh, indent=2)
    log("")
    log(f"JSON written: {json_path}")
    render_preview()
    txt_path = os.path.join(OUT_DIR, "01_inspect.txt")
    with open(txt_path, "w") as fh:
        fh.write("\n".join(LOG_LINES) + "\n")
    log(f"Log written : {txt_path}")


main()
