"""
05_export.py - Save the final rigged blend and export a GLB with the body actions.

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b output/04_animated.blend \
      --python scripts/05_export.py

Output:
  output/Chibi_mushroom_rigged.blend
  output/Chibi_mushroom.glb
  output/05_export.json
  output/05_export.txt
"""

import bpy
import json
import os
import struct

PROJECT = "/Users/yonan/Downloads/chibi_mushroom_rig"
OUT_DIR = os.path.join(PROJECT, "output")
LOG = []
ARM_NAME = "ARM_ChibiMushroom"


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def read_glb_json(path):
    with open(path, "rb") as fh:
        magic, version, length = struct.unpack("<4sII", fh.read(12))
        if magic != b"glTF":
            raise RuntimeError("not a GLB")
        chunk_len, chunk_type = struct.unpack("<II", fh.read(8))
        data = fh.read(chunk_len)
        return json.loads(data.decode("utf-8")), version, length


def main():
    scene = bpy.context.scene
    arm = bpy.data.objects[ARM_NAME]

    scene.name = "Chibi_Mushroom_Rig"
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)

    # Tidy the file for handoff.
    wgt = bpy.data.collections.get("WGT")
    if wgt:
        wgt.hide_viewport = True
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm

    notes = bpy.data.texts.get("RIG_NOTES") or bpy.data.texts.new("RIG_NOTES")
    notes.clear()
    notes.write(
        "CHIBI MUSHROOM RIG\n"
        "==================\n"
        "Armature: ARM_ChibiMushroom\n"
        "Controls live in the CTRL bone collection; deform bones (DEF) are hidden.\n\n"
        "Body: root > CTRL_hips > CTRL_spine > CTRL_spine_02 > CTRL_chest > CTRL_head\n"
        "Cap:  CTRL_cap (limited to +/-8 deg) > cap_jiggle (curl follow-through)\n"
        "Arms: CTRL_arm.L / CTRL_arm.R\n"
        "Legs: CTRL_leg.L / CTRL_leg.R\n"
        "Eyes: CTRL_eye.L / CTRL_eye.R\n"
        "Mouth: CTRL_mouth\n"
        "Cape: CTRL_cape, CTRL_cape_side.L, CTRL_cape_side.R\n\n"
        "Face controls on CTRL_face (custom properties, 0-1):\n"
        "  blink, happy, sad, angry, mouth_open, mouth_o, surprised\n\n"
        "Actions (NLA tracks): Idle 60f, Walk 24f, Run 16f, Jump 30f, Wave 40f.\n"
        "Idle is unmuted by default; unmute one track at a time to preview.\n"
        "24 fps. Cap tilt is clamped by the Cap_Tilt_Safety limit constraint.\n"
    )

    final_blend = os.path.join(OUT_DIR, "Chibi_mushroom_rigged.blend")
    bpy.ops.wm.save_as_mainfile(filepath=final_blend)
    log(f"Saved final blend: {final_blend}")

    # Select only the character (armature + skinned meshes) for the GLB.
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    log(f"Exporting {len(meshes)} skinned meshes + armature")

    glb = os.path.join(OUT_DIR, "Chibi_mushroom.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_frame_range=False,
        export_anim_slide_to_zero=True,
        export_anim_single_armature=True,
        export_reset_pose_bones=True,
        export_morph=True,
        export_morph_animation=True,
        export_optimize_animation_size=False,
        export_cameras=False,
        export_lights=False,
        export_extras=True,
    )
    log(f"Exported GLB: {glb} ({os.path.getsize(glb)/1024/1024:.2f} MB)")

    gltf, version, length = read_glb_json(glb)
    anims = []
    for a in gltf.get("animations", []):
        chans = a.get("channels", [])
        paths = {}
        for c in chans:
            p = c.get("target", {}).get("path", "?")
            paths[p] = paths.get(p, 0) + 1
        anims.append({"name": a.get("name"), "channels": len(chans), "paths": paths})
    report = {
        "glb_version": version,
        "glb_bytes": length,
        "nodes": len(gltf.get("nodes", [])),
        "meshes": len(gltf.get("meshes", [])),
        "skins": len(gltf.get("skins", [])),
        "materials": len(gltf.get("materials", [])),
        "animations": anims,
        "morph_targets": sum(len(m.get("primitives", [{}])[0].get("targets", [])) for m in gltf.get("meshes", []) if m.get("primitives")),
        "extensions": gltf.get("extensionsUsed", []),
    }
    log("GLB contents:")
    for k, v in report.items():
        log(f"  {k}: {v}")

    with open(os.path.join(OUT_DIR, "05_export.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    with open(os.path.join(OUT_DIR, "05_export.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")


main()
