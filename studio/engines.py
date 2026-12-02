import asyncio
import json
import math
from PIL import Image
from .designs import character, motion
from .geometry import Character, Motion, Renderer
from .pixels import align_sequence, DIRS, pack, uri, decode, palette, normalized
from .providers import Mock
from .volume.engine import Volumetric


def sheet(name, views, source=None):
    front = views[0]
    box = front.getbbox()
    if not box:
        raise ValueError("Empty design")
    x, y, r, b = box
    portrait = front.crop((x, y, r, y + max(1, (b - y) // 2)))
    return dict(
        name=name,
        size=list(front.size),
        views=[uri(v) for v in views],
        portrait=uri(portrait),
        palette=palette(front),
        source=source,
    )


def design_from_source(c, size):
    renderer = Renderer(c)
    return sheet(
        c.name, [renderer.frame(direction=d, size=size) for d in DIRS], c.model_dump()
    )


async def critique(provider, schema, data, images, goal, iterations, check):
    notes = []
    for _ in range(iterations):
        verdict = await provider.structured(
            "Inspect this pixel art contact sheet for silhouette, clipping, continuity, joints and palette. Goal: "
            + goal
            + ". Return JSON {issues:string,revision:null or complete corrected definition}. Schema: "
            + json.dumps(schema.model_json_schema())
            + " Current: "
            + data.model_dump_json(),
            images(data),
        )
        if (
            not isinstance(verdict, dict)
            or not isinstance(verdict.get("issues"), str)
            or "revision" not in verdict
        ):
            raise ValueError("Invalid visual critique")
        notes.append(verdict["issues"][:1000])
        if verdict["revision"] is None:
            break
        data = schema.model_validate(verdict["revision"])
        check(data)
    return data, notes


class Procedural:
    async def design(self, p, index, brief, refs, settings, others):
        c = character(index)
        notes = []
        if not isinstance(p, Mock):
            prompt = (
                f"Design original detailed pixel character concept {index + 1}/5: {brief}. Distinct silhouette, kit and proportions from {others}. Supply complete Character JSON matching this schema. Use dense pixel patches, named limb hierarchy, face, equipment, highlights and distinct direction views. Order bones parent-first. Use type patch with exactly one origin in points and equal-length rows. Use unique ids, local joint positions and z layering. Polygon and line points are local. All geometry colors must reference single-character palette keys, . is transparent in rows. "
                + json.dumps(Character.model_json_schema())
            )
            c = Character.model_validate(await p.structured(prompt, refs))
            c, notes = await critique(
                p,
                Character,
                c,
                lambda d: [
                    uri(
                        pack([Renderer(d).frame(direction=v) for v in DIRS], 4).resize(
                            (512, 128), Image.Resampling.NEAREST
                        )
                    )
                ],
                brief,
                settings["iterations"],
                lambda d: None,
            )
        concept = design_from_source(c, settings["size"])
        concept["critique"] = notes
        return concept

    async def animate(self, p, master, brief, s):
        c = Character.model_validate(master["source"])
        r = Renderer(c)

        def check(m):
            if set(m.tracks) - {b.id for b in c.bones}:
                raise ValueError("Planner referenced a missing joint")

        m = motion(s["preset"])
        notes = []
        if not isinstance(p, Mock):
            m = Motion.model_validate(
                await p.structured(
                    "Plan expressive keyframes for "
                    + brief
                    + f" for {s['count']} frames at {s['fps']} FPS, facing {s['direction']}, loop={s['loop']}. Sample in normalized time, and return to the initial pose for a loop. Use local rotation and translation. Return animation JSON. Character: "
                    + c.model_dump_json()
                    + " Schema: "
                    + json.dumps(Motion.model_json_schema())
                )
            )
            check(m)
            m, notes = await critique(
                p,
                Motion,
                m,
                lambda d: [
                    uri(
                        pack(
                            [
                                r.frame(d, t / 7, s["direction"], (96, 96))
                                for t in range(8)
                            ],
                            4,
                        )
                    )
                ],
                brief,
                s["iterations"],
                check,
            )
        frames = []
        for i in range(s["count"]):
            await asyncio.sleep(0)
            frames.append(
                r.frame(
                    m,
                    i / max(1, s["count"] - (not s["loop"])),
                    s["direction"],
                    s["size"],
                    s["intensity"],
                )
            )
        return frames, m.model_dump(), notes


class Generative:
    async def design(self, p, index, brief, refs, settings, others):
        if isinstance(p, Mock):
            result = design_from_source(character(index), settings["size"])
            result["source"] = None
            return result
        im = await p.image(
            f"Pixel art character turnaround, concept {index + 1}, {brief}. Different silhouette from {others}. Exact 2 by 2 grid, each equal square contains ONE centered full body on transparent background, baseline at 90%, same scale. Front, side, back, three-quarter in reading order. No text.",
            refs,
        )
        views = []
        for j in range(4):
            x = j % 2 * im.width // 2
            y = j // 2 * im.height // 2
            views.append(
                normalized(
                    im.crop((x, y, x + im.width // 2, y + im.height // 2)),
                    settings["size"],
                )
            )
        return sheet(f"Concept {index + 1}", views)

    async def frame(self, p, master, brief, s, i):
        guide = master["views"][DIRS.index(s["direction"])]
        if isinstance(p, Mock):
            im = decode(guide)
            out = Image.new("RGBA", im.size)
            out.alpha_composite(
                im, (0, round(-2 * math.sin(math.pi * i / s["count"]) ** 2))
            )
            return normalized(out, s["size"])
        im = await p.image(
            f"Generate ONLY frame {i + 1} of {s['count']} for this animation: {brief}. Intensity {s['intensity']}, direction {s['direction']}. Match the reference exactly in identity, colors, proportions, pixel grid, canvas framing, scale and ground plane. Single isolated sprite, transparent square, no captions.",
            [guide],
        )
        return normalized(im, s["size"])

    async def animate(self, p, master, brief, s):
        frames = [await self.frame(p, master, brief, s, i) for i in range(s["count"])]
        notes = []
        if not isinstance(p, Mock):
            for _ in range(s["iterations"]):
                stride = max(1, math.ceil(len(frames) / 16))
                verdict = await p.structured(
                    "Inspect identity, palette and motion continuity for "
                    + brief
                    + ". Return JSON {issues:string,frame:null or zero-based frame index to redraw,instruction:string}. Contact sheet samples every "
                    + str(stride)
                    + " frames. Master reference follows.",
                    [
                        uri(pack(frames[::stride], min(4, len(frames[::stride])))),
                        master["views"][0],
                    ],
                )
                if not isinstance(verdict, dict) or not isinstance(
                    verdict.get("issues"), str
                ):
                    raise ValueError("Invalid critique")
                notes.append(verdict["issues"][:1000])
                idx = verdict["frame"]
                if idx is None:
                    break
                if (
                    type(idx) != int
                    or not 0 <= idx < len(frames)
                    or not isinstance(verdict.get("instruction"), str)
                ):
                    raise ValueError("Invalid critique frame")
                frames[idx] = await self.frame(
                    p, master, brief + " " + verdict["instruction"][:1200], s, idx
                )
        return (
            align_sequence(
                frames, s["preset"] in ("Idle", "Defend"), s.get("colors", 0)
            ),
            None,
            notes,
        )


ENGINES = {
    "Rig engine": Procedural(),
    "Image engine": Generative(),
    "Volumetric engine": Volumetric(),
}
