# Chibi Mushroom — Rigged & Animated

A headless Blender pipeline that turns the static source scene into a complete,
animation-ready character. The source file is never modified.

- **Source:** `/Users/yonan/Downloads/Chibi mushroom.blend` (4,325,167 bytes, SHA-256 `507f1ae1…073dcf`)
- **Final scene:** `output/Chibi_mushroom_rigged.blend`
- **Portable export:** `output/Chibi_mushroom.glb`
- **Blender:** 5.2.2 LTS, 24 fps
- **Character:** 38 bones (20 deform + 18 controls), 35 skinned meshes, 132,130 vertices
- **Animations:** Idle, Walk, Run, Jump, Wave
- **Expressions:** 7 shape-key sliders on `CTRL_face`

![Rest pose](output/rig_rest_front.png)

---

## 1. Deliverables

| Path | Contents |
|---|---|
| `output/Chibi_mushroom_rigged.blend` | Final scene: rig, skinning, shape keys, 5 actions, NLA, preview camera and lights |
| `output/Chibi_mushroom.glb` | GLB with armature + 35 skinned meshes + 5 animations + 54 morph targets (12.22 MB) |
| `output/preview/Idle.mp4` | 60-frame idle loop, 480×480, 24 fps |
| `output/preview/Walk.mp4` | 24-frame walk loop |
| `output/preview/Run.mp4` | 16-frame run loop |
| `output/preview/Jump.mp4` | 30-frame one-shot jump |
| `output/preview/Wave.mp4` | 40-frame one-shot wave |
| `output/preview/*_poster.png` | One representative frame per action |
| `output/preview/*_sheet.png` | 3×2 contact sheets (720×480) |
| `output/preview/expressions.png` | Neutral + all 7 expression sliders |
| `output/rig_rest_front.png` | Rest-pose reference render |
| `output/01_*` … `output/06_*` | Inspection, preparation, rig, animation, export and verification logs |
| `output/02_prepared.blend`, `03_rigged.blend`, `04_animated.blend` | Intermediate stages for reruns/debugging |

The previews are EEVEE renders, not final production renders. They are intended
for checking deformation, contact, silhouette and timing.

---

## 2. Quick start

1. Open `output/Chibi_mushroom_rigged.blend`.
2. Select `ARM_ChibiMushroom` and enter **Pose Mode**.
3. The `CTRL` bone collection is visible; the `DEF` collection and the `WGT`
   widget collection are hidden.
4. The file opens with the **Idle** NLA track unmuted. The timeline is 1–60.
5. To preview another action, open the **NLA Editor** and unmute exactly one
   track at a time:

   | Track | Strip range | Notes |
   |---|---|---|
   | Idle | 1–60 | Unmuted by default |
   | Walk | 1–24 | Loop |
   | Run | 1–16 | Loop |
   | Jump | 1–30 | One-shot; set the timeline end to 30 |
   | Wave | 1–40 | One-shot; set the timeline end to 40 |

6. All five actions have fake users, so they survive save/reload even if the
   NLA tracks are edited.
7. For a clean single-action playback, mute every other track. The active
   action is intentionally `None`; playback comes from the NLA.

> The looping actions keep a duplicate **wrap key** one frame past the display
> range (Idle 61, Walk 25, Run 17). The NLA strips are trimmed to 60/24/16 so
> that frame is used only for interpolation, not played twice.

---

## 3. Rig

### 3.1 Bone tree

`CTRL` = control bone (no deformation), `DEF` = deform bone (hidden).

```text
root (CTRL)
└─ CTRL_hips (CTRL)
   ├─ hips (DEF)
   │  ├─ CTRL_spine (CTRL)
   │  │  └─ spine_01 (DEF)
   │  │     └─ CTRL_spine_02 (CTRL)
   │  │        └─ spine_02 (DEF)
   │  │           └─ CTRL_chest (CTRL)
   │  │              └─ chest (DEF)
   │  │                 ├─ neck (DEF)
   │  │                 │  └─ CTRL_head (CTRL)
   │  │                 │     └─ head (DEF)
   │  │                 │        ├─ CTRL_cap (CTRL)
   │  │                 │        │  └─ cap (DEF)
   │  │                 │        │     └─ cap_jiggle (DEF)
   │  │                 │        │        └─ curl (DEF)
   │  │                 │        ├─ CTRL_eye.L (CTRL)
   │  │                 │        │  └─ eye.L (DEF)
   │  │                 │        ├─ CTRL_eye.R (CTRL)
   │  │                 │        │  └─ eye.R (DEF)
   │  │                 │        ├─ CTRL_mouth (CTRL)
   │  │                 │        │  └─ mouth (DEF)
   │  │                 │        └─ CTRL_face (CTRL)
   │  │                 ├─ CTRL_arm.L (CTRL)
   │  │                 │  └─ arm.L (DEF)
   │  │                 ├─ CTRL_arm.R (CTRL)
   │  │                 │  └─ arm.R (DEF)
   │  │                 ├─ CTRL_cape (CTRL)
   │  │                 │  └─ cape_01 (DEF)
   │  │                 │     └─ cape_02 (DEF)
   │  │                 ├─ CTRL_cape_side.L (CTRL)
   │  │                 │  └─ cape_side.L (DEF)
   │  │                 └─ CTRL_cape_side.R (CTRL)
   │  │                    └─ cape_side.R (DEF)
   │  └─ CTRL_leg.L (CTRL)
   │     └─ leg.L (DEF)
   └─ CTRL_leg.R (CTRL)
      └─ leg.R (DEF)
```

All 18 controls have custom bone-shape widgets. `CTRL_face` is a non-deforming
property holder attached to the head; it has no transform animation.

### 3.2 Control guide

The character faces **−Y**. `.L`/`.R` follow the source mesh naming; from the
front view, `.L` appears on the left side of the screen.

| Control | What it does | Notes |
|---|---|---|
| `root` | Whole-character offset | Parent of `CTRL_hips`; move/rotate/scale for placement |
| `CTRL_hips` | Body bob, pitch and squash | **`location.y` moves vertically in world Z**; `scale.y` is vertical squash; `rotation.x` pitches forward/back |
| `CTRL_spine` | Lower-torso bend | Child of `hips`; drives `spine_01` |
| `CTRL_spine_02` | Mid-torso bend | Drives `spine_02` |
| `CTRL_chest` | Chest/upper-body bend | Parent of the arms, cape and neck |
| `CTRL_head` | Head gesture | `rotation.x` = nod, `rotation.y` = yaw, `rotation.z` = side tilt |
| `CTRL_cap` | Cap tilt | Local X/Z clamped to **±8°** by `Cap_Tilt_Safety` |
| `CTRL_eye.L/R` | Eye offset/look | Shape keys handle blinks and expressions |
| `CTRL_mouth` | Mouth placement | Shape keys handle mouth shapes |
| `CTRL_face` | Expression sliders | Seven custom properties, 0–1; see below |
| `CTRL_arm.L/R` | Arm swing | `rotation.x` swings forward/back, `rotation.z` spreads/closes, `rotation.y` twists; `location` moves the arm in chest space |
| `CTRL_leg.L/R` | Leg swing | `rotation.x` swings forward/back; no IK, these are FK stubs |
| `CTRL_cape` | Cape trail | `rotation.x` swings the cape backward (+Y) |
| `CTRL_cape_side.L/R` | Side-panel flare | Rotates the cloak sides; used by Wave to clear the right arm |

### 3.3 Face controls

Select `CTRL_face` in Pose Mode, then open the **Bone** tab of the Properties
editor → **Custom Properties** (or use the N-panel). Every slider is 0–1 and
can be combined.

| Property | Effect | Drives |
|---|---|---|
| `blink` | Closes the eyes | Eyelid shape keys on 8 eye/highlight meshes |
| `happy` | Happy squint, blush, smile | Eye, blush and mouth keys |
| `sad` | Sad eyes, blush, downturned mouth | Eye, blush and mouth keys |
| `angry` | Angry eyes/brows, blush, mouth | Eye, blush and mouth keys |
| `mouth_open` | Open mouth | Mouth key |
| `mouth_o` | Round “O” mouth | Mouth key |
| `surprised` | Wide eyes, raised brows, small mouth | Eye, blush and mouth keys |

There are **54 shape keys on 11 meshes** and **54 drivers**. The eye highlights
are separate meshes and follow the eye bones, so they stay aligned when the
eyes move.

![Expression sheet](output/preview/expressions.png)

### 3.4 Skinning

- Body and cape use automatic weights restricted to local bone sets, then
  cleaned and normalized (max 4 influences).
- Head, hat, eyes, highlights, blush, bow, arms, legs and mouth are rigidly
  weighted 1.0 to their bone.
- 35 skinned meshes, 132,130 vertices, **0 unweighted vertices**, and every
  mesh has an armature modifier.
- Source meshes remain separate; nothing was joined, remeshed or retopologized.

### 3.5 Cap safety

`CTRL_cap` has a `LIMIT_ROTATION` constraint named `Cap_Tilt_Safety`:

- Local X: −8° … +8°
- Local Z: −8° … +8°

The constraint clamps the cap instead of letting it intersect the head. The rig
test sampled 0–10° on X and Z with zero outer-cap penetration, so the ±8° limit
keeps a 2° safety margin. If you raise it, re-run the cap-collision test in
`scripts/03_rig.py` and inspect the result before shipping.

---

## 4. Animations

All actions are 24 fps, use Bezier/auto-clamped keys, and have fake users.
The table shows the **display range**; the action range includes the wrap key
for loops.

| Action | Display | Action range | Duration | Loop | Description |
|---|---|---|---|---|---|
| Idle | 1–60 | 1–61 | 2.50 s | Yes | Breathing bob, gentle head/cap sway, cape settle, blink at 36–44 |
| Walk | 1–24 | 1–25 | 1.00 s | Yes | Two steps: contact L at 1, contact R at 13, small leg swings, head bob, blink at 21–23 |
| Run | 1–16 | 1–17 | 0.67 s | Yes | Bouncy scamper: contacts at 1/9, airborne at 5/13, 6.5 cm hip bounce, cape trail, slightly open mouth |
| Jump | 1–30 | 1–30 | 1.25 s | No | Anticipation 5, launch 8, apex 14, fall 18, contact 22, squash 23–25, rebound 28, settle 30 |
| Wave | 1–40 | 1–40 | 1.67 s | No | Right arm comes forward of the cloak, three waves at 9/17/25, happy face, blink 34–36, right cape flare |

### 4.1 Preview videos

- [Idle](output/preview/Idle.mp4)
- [Walk](output/preview/Walk.mp4)
- [Run](output/preview/Run.mp4)
- [Jump](output/preview/Jump.mp4)
- [Wave](output/preview/Wave.mp4)

![Jump contact sheet](output/preview/Jump_sheet.png)

### 4.2 NLA layout

One track per action, all strips start at frame 1:

```text
Idle  [1–60]  unmuted
Walk  [1–24]  muted
Run   [1–16]  muted
Jump  [1–30]  muted
Wave  [1–40]  muted
```

The final scene frame range is 1–60, matching the Idle loop. For Jump or Wave,
set the scene end to 30 or 40, or use the NLA strip range.

---

## 5. Validation

Measured from the final scene and GLB (`output/06_verify.json`, `output/04_anim.json`):

| Check | Result |
|---|---|
| Skinning | 35 meshes, 132,130 verts, 0 unweighted, 0 missing armature modifiers |
| Loop seams | Matrix error **0.0** for Idle, Walk and Run (first vs. wrap frame) |
| Cap/head collision | **0** outer cap vertices inside the head on every frame of every action |
| Floor contact | Floor at z = 0.094; minima: Idle 0.0905, Walk 0.0911, Run 0.0905, Jump 0.0918, Wave 0.0945 |
| Rig | 38 bones: 20 deform, 18 controls, 18 custom shapes |
| Expressions | 54 shape keys / 54 drivers on 11 meshes |
| GLB structure | 74 nodes, 35 meshes, 1 skin, 8 materials, 54 morph targets |
| GLB animation | 5 animations, 125 channels each (38 translation + 38 rotation + 38 scale + 11 morph weights) |
| GLB round-trip | Re-imported into Blender: 38 bones, 5 actions, 5 NLA tracks, renders correctly |
| Source integrity | SHA-256 `507f1ae1fc7f1b877ca3f207f4b7fb9ed3f5ff0df658a681b595177b71073dcf`; source never saved by the pipeline |

The largest floor dip is 3.5 mm (Idle/Run), about 0.2% of character height; it is
not visible at the preview resolution and no ground plane clips through the
feet. The Jump’s deepest dip is 2.2 mm during the anticipation squat; the
landing is within 0.3 mm of the floor.

---

## 6. Rebuild

### 6.1 Requirements

- Blender **5.2.2 LTS** at `/Applications/Blender.app/Contents/MacOS/Blender`
- `ffmpeg` on `PATH` (or at `/opt/homebrew/bin/ffmpeg`) for MP4 previews
- The source file at `/Users/yonan/Downloads/Chibi mushroom.blend`

The scripts are idempotent: rerunning a stage overwrites its own outputs and
rebuilds its actions/tracks, but never writes the source file.

### 6.2 Full pipeline

```bash
cd /Users/yonan/Downloads/chibi_mushroom_rig
B=/Applications/Blender.app/Contents/MacOS/Blender
SRC="/Users/yonan/Downloads/Chibi mushroom.blend"

# 1. Read-only inspection
"$B" -b "$SRC" --python scripts/01_inspect.py

# 2. Bake transforms, fix normals, verify geometry is unchanged
"$B" -b "$SRC" --python scripts/02_prepare.py

# 3. Armature, controllers, skinning, mouth, shape keys, drivers
"$B" -b output/02_prepared.blend --python scripts/03_rig.py

# 4. Five actions, validation, previews, NLA (~2–3 min)
"$B" -b output/03_rigged.blend --python scripts/04_animations.py

# 5. Save final blend and export GLB
"$B" -b output/04_animated.blend --python scripts/05_export.py

# 6. Read-only final audit
"$B" -b output/Chibi_mushroom_rigged.blend --python scripts/06_verify.py

# 7. Contact sheets from the MP4s
bash scripts/07_sheets.sh
```

### 6.3 Stage outputs

| Step | Script | Input | Main output |
|---|---|---|---|
| 01 | `scripts/01_inspect.py` | source `.blend` | `01_inspect.json/.txt`, `01_preview.png` |
| 02 | `scripts/02_prepare.py` | source `.blend` | `02_prepared.blend`, `02_prepare.json/.txt` |
| 03 | `scripts/03_rig.py` | `02_prepared.blend` | `03_rigged.blend`, `03_rig.json/.txt`, rest renders |
| 04 | `scripts/04_animations.py` | `03_rigged.blend` | `04_animated.blend`, `04_anim.json/.txt`, `preview/*.mp4` |
| 05 | `scripts/05_export.py` | `04_animated.blend` | `Chibi_mushroom_rigged.blend`, `Chibi_mushroom.glb` |
| 06 | `scripts/06_verify.py` | final `.blend` | `06_verify.json/.txt` |
| 07 | `scripts/07_sheets.sh` | preview MP4s | `preview/*_sheet.png` |

`01`/`02` read the source but never call `save_as_mainfile` on it. `05` is the
only stage that writes the final `.blend` and `.glb`.

---

## 7. Design decisions and limitations

- **Additive mouth.** The source has no mouth. A small oval mouth mesh was added
  for the expression set; existing meshes were not modified or joined.
- **Wave comes forward, not up.** Raising an arm puts it inside the oversized
  cap. The wave translates `CTRL_arm.R` forward (`location.y/z`) and uses
  `CTRL_cape_side.R` to flare the cloak so the hand reads in front of the bow.
- **Cap tilt is clamped to ±8°.** This is a deliberate safety limit; the cap is
  wider than the body and intersects the head beyond roughly 10°.
- **No IK.** The legs are short FK stubs. Walk/Run use small leg angles and a
  bouncy hip motion because larger swings would drive the heels through the
  floor. If you need planted-foot IK, add IK targets and re-skin the legs.
- **Facial expressions are shape keys, not bones.** In the `.blend` they are
  driven by `CTRL_face` custom properties. In the GLB the drivers are baked into
  morph-weight animation channels (11 per action). Engines must support morph
  target animation to play the expressions; the `CTRL_face` property workflow
  itself is Blender-only.
- **GLB scope.** The GLB contains the armature and 35 skinned character meshes
  only. The preview camera, lights, ground plane and widget meshes are excluded.
  It is Y-up, meters, no Draco compression (for broad compatibility).
- **GLB size.** 12.22 MB is mostly the 132k vertices, 54 morph targets and
  per-frame baked animation. Draco or fewer morph targets would reduce it.
- **NLA workflow.** All five tracks overlap at frame 1 by design; only one is
  unmuted. This makes it obvious which action is active and avoids accidental
  blending. Unmute one track at a time.
- **`.L`/`.R` naming.** Names follow the source meshes. From the front view,
  `.L` is on the left side of the screen (the character’s anatomical right).
- **Target platform.** No engine was specified, so the default deliverable is a
  Blender-native rig plus a portable GLB. For Unity, Godot, Unreal or three.js,
  the GLB can be imported directly; engine-specific settings (scale, material
  conversion, avatar rig, animation compression) may need adjustment.

---

## 8. File map

```text
chibi_mushroom_rig/
├─ README.md
├─ scripts/
│  ├─ 01_inspect.py
│  ├─ 02_prepare.py
│  ├─ 03_rig.py
│  ├─ 04_animations.py
│  ├─ 05_export.py
│  ├─ 06_verify.py
│  └─ 07_sheets.sh
└─ output/
   ├─ Chibi_mushroom_rigged.blend
   ├─ Chibi_mushroom.glb
   ├─ 01_inspect.json / .txt / 01_preview.png
   ├─ 02_prepared.blend / 02_prepare.json / .txt
   ├─ 03_rigged.blend / 03_rig.json / .txt
   ├─ 04_animated.blend / 04_anim.json / .txt
   ├─ 05_export.json / .txt
   ├─ 06_verify.json / .txt
   ├─ rig_rest_front.png
   └─ preview/
      ├─ Idle.mp4 / Idle_poster.png / Idle_sheet.png
      ├─ Walk.mp4 / Walk_poster.png / Walk_sheet.png
      ├─ Run.mp4 / Run_poster.png / Run_sheet.png
      ├─ Jump.mp4 / Jump_poster.png / Jump_sheet.png
      ├─ Wave.mp4 / Wave_poster.png / Wave_sheet.png
      └─ expressions.png
```

The intermediate `.blend` files can be deleted if only the final deliverables
are needed, but keeping them makes each stage rerunnable without redoing the
whole pipeline.
