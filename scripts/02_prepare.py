"""
02_prepare.py - Bake transforms, recalculate normals, verify geometry is unchanged.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b "/Users/yonan/Downloads/Chibi mushroom.blend" \
      --python "/Users/yonan/Downloads/chibi_mushroom_rig/scripts/02_prepare.py"

Output:
  output/02_prepared.blend
  output/02_prepare.json
  output/02_prepare.txt

Rules:
  - Source file is never overwritten.
  - No mesh topology is changed (no join, no delete, no remesh).
  - World-space vertex checksums are compared before/after to prove shape is intact.
  - Object origins are baked to the world origin (feet level) for a clean rig pivot.
"""

import bpy
import bmesh
import hashlib
import json
import os
from mathutils import Vector

PROJECT = "/Users/yonan/Downloads/chibi_mushroom_rig"
OUT_DIR = os.path.join(PROJECT, "output")
os.makedirs(OUT_DIR, exist_ok=True)
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def rf(x, n=5):
    return round(float(x), n)


def vlist(v, n=5):
    return [rf(c, n) for c in v]


def world_bounds(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return mn, mx


def vertex_checksum(obj):
    """Order-independent-ish geometric fingerprint in world space."""
    h = hashlib.sha256()
    coords = []
    mw = obj.matrix_world
    for v in obj.data.vertices:
        p = mw @ v.co
        coords.append((p.x, p.y, p.z))
    for p in sorted(coords):
        h.update(("%.6f,%.6f,%.6f;" % p).encode())
    return h.hexdigest(), len(coords)


def world_coords(obj):
    mw = obj.matrix_world
    return [(mw @ v.co).copy() for v in obj.data.vertices]


def max_displacement(a, b):
    if len(a) != len(b):
        return None
    return max((a[i] - b[i]).length for i in range(len(a)))


def recalc_normals(obj):
    # Preserve the source smooth/flat shading. Only make face winding consistent.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def main():
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    log(f"Meshes found: {len(meshes)}")

    before = {}
    for o in meshes:
        mn, mx = world_bounds(o)
        digest, count = vertex_checksum(o)
        before[o.name] = {
            "bbox_min": mn.copy(),
            "bbox_max": mx.copy(),
            "checksum": digest,
            "verts": count,
            "coords": world_coords(o),
            "materials": [m.name if m else None for m in o.data.materials],
            "polys": len(o.data.polygons),
            "smooth_faces": sum(1 for p in o.data.polygons if p.use_smooth),
        }

    # 1) Clear parent, keep world transform
    for o in meshes:
        if o.parent:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            log(f"unparented (keep transform): {o.name}")

    # 2) Bake rotation, scale, and location. Character pivot becomes world origin.
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    log("Baked location + rotation + scale on all meshes (origins at world origin)")

    # 3) Recalculate normals (winding only; shading flags preserved)
    for o in meshes:
        recalc_normals(o)
    log("Recalculated outward normals on all meshes (smooth/flat flags preserved)")

    # 4) Verify geometry and transforms
    report = {"meshes": [], "warnings": []}
    for o in meshes:
        mn, mx = world_bounds(o)
        b = before[o.name]
        digest, count = vertex_checksum(o)
        after_coords = world_coords(o)
        disp = max_displacement(b["coords"], after_coords)
        bmn, bmx = b["bbox_min"], b["bbox_max"]
        bbox_delta = max(
            max(abs(mn[i] - bmn[i]) for i in range(3)),
            max(abs(mx[i] - bmx[i]) for i in range(3)),
        )
        entry = {
            "name": o.name,
            "scale": vlist(o.scale),
            "rotation_euler": vlist(o.rotation_euler),
            "location": vlist(o.location),
            "bbox_before_min": vlist(bmn),
            "bbox_before_max": vlist(bmx),
            "bbox_after_min": vlist(mn),
            "bbox_after_max": vlist(mx),
            "bbox_delta_max": rf(bbox_delta, 6),
            "max_vertex_displacement": rf(disp, 9) if disp is not None else None,
            "geometry_checksum_before": b["checksum"],
            "geometry_checksum_after": digest,
            "geometry_unchanged": (disp is not None and disp < 1e-5),
            "verts_before": b["verts"],
            "verts_after": count,
            "polys_before": b["polys"],
            "polys_after": len(o.data.polygons),
            "smooth_faces_before": b["smooth_faces"],
            "smooth_faces_after": sum(1 for p in o.data.polygons if p.use_smooth),
            "materials": [m.name if m else None for m in o.data.materials],
        }
        report["meshes"].append(entry)
        if not entry["geometry_unchanged"]:
            report["warnings"].append(
                f"{o.name}: world-space geometry moved by {disp:.9f}"
            )
        if entry["verts_before"] != entry["verts_after"]:
            report["warnings"].append(f"{o.name}: vertex count changed")
        if entry["polys_before"] != entry["polys_after"]:
            report["warnings"].append(f"{o.name}: polygon count changed")
        if entry["smooth_faces_before"] != entry["smooth_faces_after"]:
            report["warnings"].append(f"{o.name}: smooth-shading flags changed")
        if any(abs(s - 1.0) > 1e-6 for s in o.scale):
            report["warnings"].append(f"{o.name}: scale not identity {vlist(o.scale)}")
        if any(abs(r) > 1e-6 for r in o.rotation_euler):
            report["warnings"].append(f"{o.name}: rotation not identity {vlist(o.rotation_euler)}")
        if any(abs(l) > 1e-6 for l in o.location):
            report["warnings"].append(f"{o.name}: location not identity {vlist(o.location)}")
        log(
            f"  {o.name:<26} v={len(o.data.vertices):>6} f={len(o.data.polygons):>6} "
            f"geom_ok={entry['geometry_unchanged']} bbox_delta={bbox_delta:.6f} "
            f"smooth={entry['smooth_faces_after']}/{len(o.data.polygons)}"
        )

    # 5) Save
    out_blend = os.path.join(OUT_DIR, "02_prepared.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    log(f"Saved: {out_blend}")

    with open(os.path.join(OUT_DIR, "02_prepare.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    with open(os.path.join(OUT_DIR, "02_prepare.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")

    log(f"Warnings: {len(report['warnings'])}")
    for w in report["warnings"]:
        log("  WARNING:", w)


main()
