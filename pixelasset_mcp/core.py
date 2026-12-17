"""Local, deterministic asset tools. No LLM credentials or network required."""
import io
import json
import math
import os
import random
import re
import uuid
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw
from studio.pixels import pack
from studio.volume.spec import DNA, Intent, read_dna
from studio.volume.render import PixelBackend
from studio.volume.motion.plan import Choreography, Controls
from studio.volume.motion.presets import PRESETS, make_plan
from studio.volume.motion.analysis import analyze, diagnostics
from studio.volume.art.plan import Art, direct, playback

SIZES = (64, 96, 128, 192, 256)
STYLES = ("Cinematic Pixel Art", "Dark Fantasy", "Stylized Action", "Retro", "Minimalist", "High Detail")
EFFECTS = ("fire", "lightning", "shield", "burst")
FILE_NAMES = ("preview.png", "sheet.png", "animation.json", "character.json", "motion.json", "effect.json", "design-sheet.png", "clay.png", "design-review.json", "motion-draft.json", "motion-review.json", "vfx-source.json", "scene.json")
ID_RE = re.compile(r"^[0-9a-f]{32}$")


class Workspace:
    """Only permit generated IDs and fixed filenames below one explicitly mounted root."""
    def __init__(self, root=None):
        self.root = Path(root or os.environ.get("PIXELASSET_OUTPUT", "./pixelasset-output")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def new(self):
        asset_id = uuid.uuid4().hex
        folder = self.root / asset_id
        folder.mkdir(exist_ok=False)
        return asset_id, folder

    def folder(self, asset_id):
        if not isinstance(asset_id, str) or not ID_RE.fullmatch(asset_id):
            raise ValueError("Invalid asset ID. Use the ID returned by a creation tool.")
        path = self.root / asset_id
        if path.is_symlink() or not path.is_dir() or path.resolve().parent != self.root:
            raise ValueError("Asset not found in this workspace.")
        return path

    def file(self, asset_id, name):
        if name not in FILE_NAMES:
            raise ValueError("Unsupported asset file.")
        path = self.folder(asset_id) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("File does not exist for this asset.")
        return path

    def dna(self, asset_id):
        p = self.file(asset_id, "character.json")
        if p.stat().st_size > 1_000_000:
            raise ValueError("Character file is too large.")
        return read_dna(json.loads(p.read_text(encoding="utf-8")))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def render_options(size, frames=1, yaw=90, fps=12):
    if size not in SIZES:
        raise ValueError("Size must be 64, 96, 128, 192 or 256.")
    if not 1 <= frames <= 32:
        raise ValueError("Frame count must be between 1 and 32.")
    if not math.isfinite(yaw) or not -180 <= yaw <= 180:
        raise ValueError("Camera yaw must be between -180 and 180 degrees.")
    if not 1 <= fps <= 60:
        raise ValueError("FPS must be between 1 and 60.")


def create_character(ws, *, name, seed=139, build="arcanist", headwear="hood",
                     weapon="staff", cloak="mantle", hair="swept", colors=None,
                     height=1.0, breadth=1.0, size=96, yaw=90):
    render_options(size, yaw=yaw)
    dna = DNA(name=name, seed=seed, build=build, headwear=headwear, weapon=weapon,
              cloak=cloak, hair=hair, colors=colors or {}, height=height, breadth=breadth)
    im = PixelBackend(dna).frame(Intent(action="Idle"), 0, (size, size), yaw)
    if not im.getbbox():
        raise ValueError("Character rendered empty.")
    asset_id, folder = ws.new()
    im.save(folder / "preview.png")
    write_json(folder / "character.json", dna.model_dump(mode="json"))
    return {"asset_id": asset_id, "kind": "character", "name": dna.name,
            "files": [f"{asset_id}/preview.png", f"{asset_id}/character.json"]}


def edit_character(ws, asset_id, changes, size=96, yaw=90):
    """Create a revision, preserving the original character."""
    original = ws.dna(asset_id)
    if original.version != "volume/1":
        raise ValueError("Only volume/1 character editing is supported in this release.")
    allowed = {"name", "build", "headwear", "weapon", "cloak", "hair", "colors", "height", "breadth"}
    if set(changes) - allowed:
        raise ValueError("Unsupported edit fields. Inspect the character and edit permitted fields.")
    data = original.model_dump(mode="json")
    changes = dict(changes)
    if "colors" in changes:
        changes["colors"] = {**data["colors"], **changes["colors"]}
    data.update(changes)
    dna = DNA.model_validate(data)
    return create_character(ws, **{key: getattr(dna, key) for key in
        ("name", "seed", "build", "headwear", "weapon", "cloak", "hair", "colors", "height", "breadth")},
        size=size, yaw=yaw)


def motion_plan(dna, preset, controls=None, score=None):
    if getattr(dna, "rig_type", None) == "static":
        raise ValueError("Static characters cannot be animated.")
    if score is not None:
        return Choreography.model_validate(score)
    if preset not in PRESETS:
        raise ValueError("Unknown motion preset. Call list_capabilities first.")
    return make_plan(preset, dna, Controls.model_validate(controls or {}))


def inspect_motion(ws, asset_id, preset, controls=None, score=None):
    dna = ws.dna(asset_id)
    plan = motion_plan(dna, preset, controls, score)
    rows = analyze(dna, plan, [i / 16 for i in range(17)])
    return {"action": plan.action, "periodic": plan.periodic, "samples": len(rows),
            "diagnostics": diagnostics(rows), "score": plan.model_dump(mode="json")}


def save_clip(ws, images, fps, loop, metadata_name, metadata, dna=None, motion=None):
    if not images or any(im.mode != "RGBA" for im in images):
        raise ValueError("Expected nonempty RGBA frames.")
    if not any(im.getbbox() for im in images):
        raise ValueError("All frames are empty.")
    size = images[0].width
    cols = min(8, len(images))
    sheet = pack(images, cols)
    asset_id, folder = ws.new()
    sheet.save(folder / "sheet.png")
    first = next(im for im in images if im.getbbox())
    first.save(folder / "preview.png")
    frame_dir = folder / "frames"
    frame_dir.mkdir()
    for i, im in enumerate(images):
        im.save(frame_dir / f"frame_{i:03}.png")
    write_json(folder / "animation.json", {"fps": fps, "loop": loop, "frame_count": len(images),
        "width": size, "height": size, "columns": cols,
        "frames": [{"x": i % cols * size, "y": i // cols * size, "width": size,
                    "height": size, "duration_ms": 1000 / fps,
                    "file": f"frames/frame_{i:03}.png"} for i in range(len(images))]})
    write_json(folder / metadata_name, metadata)
    if dna is not None:
        write_json(folder / "character.json", dna.model_dump(mode="json"))
    if motion is not None:
        write_json(folder / "motion.json", motion.model_dump(mode="json"))
    return {"asset_id": asset_id, "kind": "animation" if dna is not None else "effect",
            "frames": len(images), "size": size, "fps": fps, "loop": loop,
            "files": [f"{asset_id}/{p.name}" for p in sorted(folder.iterdir())]}


def render_animation(ws, asset_id, preset, frames=16, size=96, yaw=90, fps=12,
                     loop=False, style="Cinematic Pixel Art", controls=None, score=None):
    render_options(size, frames, yaw, fps)
    if frames < 2:
        raise ValueError("Animations require at least 2 frames.")
    if style not in STYLES:
        raise ValueError("Unknown art style. Call list_capabilities.")
    dna = ws.dna(asset_id)
    plan = motion_plan(dna, preset, controls, score)
    closed = bool(loop or plan.periodic)
    art = Art(profile=style, exposure="ones")
    performance = playback(direct(plan, art), closed)
    renderer = PixelBackend(dna)
    images = [renderer.frame(performance, i / max(1, frames - int(not closed)),
                             (size, size), yaw, 1).convert("RGBA") for i in range(frames)]
    if any(not im.getbbox() for im in images):
        raise ValueError("A rendered character frame is empty; inspect the motion or change the preset.")
    return save_clip(ws, images, fps, closed, "motion.json", performance.model_dump(mode="json"), dna=dna)


def effect_frames(kind, size, frames, color, seed, intensity):
    """Small standalone procedural VFX library; transparent, seeded, pixel-grid geometry."""
    if kind not in EFFECTS:
        raise ValueError("Unknown effect type.")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Use a six-digit hex color such as #FF9030.")
    if not 0.2 <= intensity <= 1.0:
        raise ValueError("Intensity must be between 0.2 and 1.")
    if not 0 <= seed <= 2**31 - 1:
        raise ValueError("Seed out of range.")
    # Render at a bounded low-resolution grid and upscale with nearest-neighbor.
    grid = min(size, 96)
    rgb = tuple(bytes.fromhex(color[1:]))
    bright = tuple(min(255, int(x * .55 + 115)) for x in rgb)
    rng = random.Random(seed)
    particles = [(rng.random() * math.tau, rng.uniform(.3, 1), rng.uniform(.1, 1)) for _ in range(48)]
    points = [rng.uniform(-.17, .17) for _ in range(9)]
    output = []
    for i in range(frames):
        t = i / max(1, frames - 1)
        env = max(0, math.sin(math.pi * t)) ** .7
        cx, cy = grid // 2, grid // 2
        im = Image.new("RGBA", (grid, grid))
        draw = ImageDraw.Draw(im)
        alpha = int(255 * env * intensity)
        if alpha:
            if kind == "shield":
                r = int(grid * (.26 + .07 * t))
                for k in range(3):
                    draw.ellipse((cx-r+k, cy-r+k, cx+r-k, cy+r-k),
                                 outline=(*rgb, alpha // (k+1)))
                for a, _, phase in particles[:18]:
                    angle = a + t * 4
                    x, y = int(cx+r*math.cos(angle)), int(cy+r*math.sin(angle))
                    draw.point((x, y), fill=(*bright, int(alpha * phase)))
            elif kind == "lightning":
                line = [(int(cx + grid * x * math.sin(math.pi*j/8)), int(grid*(.13+.74*j/8)))
                        for j,x in enumerate(points)]
                draw.line(line, fill=(*rgb, alpha//2), width=max(3, grid//20))
                draw.line(line, fill=(*bright, alpha), width=1+grid//64)
            else:
                for a, speed, phase in particles:
                    r = grid * (.07 + .33*t) * speed
                    x = cx + math.cos(a)*r
                    y = cy + math.sin(a)*r
                    if kind == "fire":
                        y = cy + grid*.18 - grid*.55*t*speed
                        x = cx + math.cos(a)*grid*.14*(1-.6*t)*speed
                    radius = max(1, int(grid*.035*(1-t)*phase))
                    opacity = int(alpha * phase)
                    draw.rectangle((int(x)-radius,int(y)-radius,int(x)+radius,int(y)+radius),
                                   fill=(*rgb, opacity))
                    draw.point((int(x),int(y)), fill=(*bright, min(255, opacity+30)))
                r = int(grid*.10*env)
                if r:
                    draw.ellipse((cx-r,cy-r,cx+r,cy+r), fill=(*bright,alpha))
        output.append(im.resize((size,size), Image.Resampling.NEAREST))
    return output


def render_effect(ws, kind, frames=16, size=96, fps=12, color="#FF8030", seed=139, intensity=1.0):
    render_options(size, frames, fps=fps)
    if frames < 3:
        raise ValueError("Effects require at least 3 frames.")
    images = effect_frames(kind, size, frames, color, seed, intensity)
    return save_clip(ws, images, fps, False, "effect.json",
                     {"kind":kind,"color":color,"seed":seed,"intensity":intensity})
