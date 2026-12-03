import io
import zipfile
import json
import re
from pathlib import Path
from PIL import GifImagePlugin
from .pixels import decode, pack, png


def bundle(
    anim,
    master,
    layout="Grid",
    columns=4,
    target="Sprite pack",
    modular=False,
    artistic_passes=False,
):
    frames = [decode(f) for f in anim["frames"]]
    n = len(frames)
    w, h = frames[0].size
    cols = {"Horizontal": n, "Vertical": 1, "Grid": max(1, min(columns, n))}[layout]
    name = re.sub("[^a-zA-Z0-9_-]", "_", anim["name"])[:48] or "animation"
    fps = anim["fps"]
    loop = anim["loop"]
    meta = dict(
        name=name,
        frame_count=n,
        width=w,
        height=h,
        canvas_size=[w, h],
        fps=fps,
        loop=loop,
        direction=anim["direction"],
        frames=[
            dict(
                x=i % cols * w,
                y=i // cols * h,
                w=w,
                h=h,
                pivot=[0.5, 0],
                duration=1 / fps,
                bounds=im.getbbox(),
            )
            for i, im in enumerate(frames)
        ],
    )
    if master.get("dna"):
        meta["camera_yaw"] = anim.get("camera_yaw")
        meta["engine"] = "Volumetric engine"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("animation.json", json.dumps(meta, indent=2))
        z.writestr("sheet.png", png(pack(frames, cols)))
        for i, im in enumerate(frames):
            z.writestr(f"frames/{name}_{i:03}.png", png(im))
        z.writestr("preview.gif", animated_gif(frames, fps, loop))
        if master.get("dna"):
            if artistic_passes and anim["motion"].get("version") == "artistic-motion/1":
                from .volume.art.export import export_plates

                export_plates(z, anim)
            if modular:
                from .volume.assets import modular_assets

                modular_assets(z, master["dna"], (w, h))
            for file, obj in [
                ("character-dna", master["dna"]),
                ("motion", anim["motion"]),
                (
                    "sampling",
                    {
                        "frame_count": anim.get("count", n),
                        "timeline": anim.get("timeline", list(range(n))),
                        "intensity": anim.get("intensity", 1),
                        "overrides": anim.get("overrides", {}),
                        "replacements": anim.get("replacements", []),
                    },
                ),
            ]:
                z.writestr("source/" + file + ".json", json.dumps(obj, indent=2))
        if master["source"]:
            for file, obj in [
                ("character", master["source"]),
                ("animation", anim["motion"]),
                (
                    "timeline",
                    {
                        "indices": anim.get("timeline", []),
                        "original_count": anim.get("count", n),
                        "resolution": [w, h],
                        "direction": anim["direction"],
                        "intensity": anim.get("intensity", 1),
                        "frame_motion_overrides": anim.get("overrides", {}),
                        "replacement_frames": anim.get("replacements", []),
                    },
                ),
                ("palette", master["source"]["palette"]),
                (
                    "skeleton",
                    [
                        {k: v for k, v in b.items() if k not in ("geometry", "views")}
                        for b in master["source"]["bones"]
                    ],
                ),
                ("layers", master["source"]["bones"]),
            ]:
                z.writestr("source/" + file + ".json", json.dumps(obj, indent=2))
        if target == "Unity":
            z.write(
                Path(__file__).resolve().parents[1] / "templates/SpriteMakerImport.cs",
                "Editor/SpriteMakerImport.cs",
            )
            z.writestr(
                "IMPORT.txt",
                "Unity 2022.3 LTS: Extract into a new Assets subfolder. Keep one copy of Editor/SpriteMakerImport.cs per project. Select animation.json and choose Assets > Import Sprite Maker Animation. Add the clip to a GameObject with a SpriteRenderer and Animator.",
            )
        if target == "Godot":
            entries = [
                '[gd_resource type="SpriteFrames" format=3]',
                "",
                '[ext_resource type="Texture2D" path="sheet.png" id="1"]',
                "",
            ]
            for i, f in enumerate(meta["frames"]):
                entries += [
                    f'[sub_resource type="AtlasTexture" id="F{i}"]',
                    'atlas = ExtResource("1")',
                    f"region = Rect2({f['x']}, {f['y']}, {w}, {h})",
                    "",
                ]
            refs = ", ".join(
                '{"duration": 1.0, "texture": SubResource("F%d")}' % i for i in range(n)
            )
            entries += [
                "[resource]",
                f'animations = [{{"frames": [{refs}], "loop": {str(loop).lower()}, "name": &"{name}", "speed": {float(fps)}}}]',
            ]
            z.writestr("animation.tres", "\n".join(entries))
            z.writestr(
                "IMPORT.txt",
                "Godot 4: extract files together inside your project. Assign animation.tres to AnimatedSprite2D.sprite_frames. Set Texture Filter to Nearest.",
            )
    return out.getvalue()


def animated_gif(frames, fps, loop):
    # Writing each full frame preserves intentionally identical exposures.
    result = io.BytesIO()
    for i, im in enumerate(frames):
        indexed = im.convert("RGB").quantize(255)
        indexed.putpalette((indexed.getpalette() + [0] * 768)[:768])
        indexed.paste(255, mask=im.getchannel("A").point(lambda a: 255 if not a else 0))
        if i == 0:
            info = {"transparency": 255, "background": 255, "optimize": False}
            if loop:
                info["loop"] = 0
            header, _ = GifImagePlugin.getheader(indexed, info=info)
            result.writelines(header)
        duration = 10 * (round(100 * (i + 1) / fps) - round(100 * i / fps))
        result.writelines(
            GifImagePlugin.getdata(
                indexed,
                include_color_table=i > 0,
                transparency=255,
                disposal=2,
                duration=duration,
            )
        )
    result.write(b";")
    return result.getvalue()


def design_bundle(concept):
    """Export a single saved V5 design, including static rigs and unfinished stages."""
    from .volume.assets import glb
    from .volume.design.spec import DesignDNA

    dna = DesignDNA.model_validate(concept["dna"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("source/character-dna.json", dna.model_dump_json(indent=2))
        z.writestr("model/character.glb", glb(dna))
        for name, view in zip(
            ("front", "side", "back", "three-quarter"), concept["views"]
        ):
            z.writestr("views/" + name + ".png", png(decode(view)))
        z.writestr("views/clay.png", png(decode(concept["clay"])))
        z.writestr("views/portrait.png", png(decode(concept["portrait"])))
        z.writestr(
            "design.json",
            json.dumps(
                {
                    key: concept[key]
                    for key in ("size", "stage", "revision", "pixel_review")
                    if key in concept
                },
                indent=2,
            ),
        )
    return buf.getvalue()
