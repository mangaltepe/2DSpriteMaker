import asyncio
import json
from typing import Literal
from pydantic import Field
from collections.abc import Callable
from .render import Backend, PixelBackend, VIEWS
from .spec import DNA, Intent, Spec, Tone, Material, fixture
from ..pixels import uri, pack, palette
from ..providers import Mock


class AppearancePatch(Spec):
    colors: dict[Material, Tone] = Field(default_factory=dict)
    headwear: Literal["visor", "hood", "hat", "bare"] | None = None
    cloak: Literal["none", "split", "mantle"] | None = None
    light_yaw: float | None = Field(default=None, ge=-180, le=180)
    outline: float | None = Field(default=None, ge=0, le=1)
    rim: float | None = Field(default=None, ge=0, le=1)


class DesignReview(Spec):
    observation: str = Field(max_length=1000)
    patch: AppearancePatch | None = None


class MotionReview(Spec):
    observation: str = Field(max_length=1000)
    reach: float | None = Field(default=None, ge=0.3, le=1.25)
    anticipation: float | None = Field(default=None, ge=0.12, le=0.42)
    twist: float | None = Field(default=None, ge=0, le=1.3)


def revised(d, patch):
    values = patch.model_dump(exclude_none=True)
    if "colors" in values:
        values["colors"] = d.colors | values["colors"]
    return DNA.model_validate(d.model_dump() | values)


def design_sheet(d, size, backend=PixelBackend):
    renderer = backend(d)
    rest = Intent(action="Idle")
    views = [renderer.frame(rest, 0, size, a) for a in VIEWS.values()]
    bbox = views[0].getbbox()
    if not bbox or not all(im.getbbox() for im in views):
        raise ValueError("Empty character view")
    left, top, right, bottom = bbox
    portrait = views[0].crop((left, top, right, top + max(1, (bottom - top) // 3)))
    return dict(
        name=d.name,
        size=list(size),
        views=list(map(uri, views)),
        portrait=uri(portrait),
        palette=palette(views[0]),
        source=None,
        dna=d.model_dump(mode="json"),
        clay=uri(renderer.frame(rest, 0, size, 32, clay=True)),
    )


def local_dna(index, brief, profile):
    terms = brief.lower()
    archetype = next(
        (
            k
            for k, words in enumerate(
                [
                    ("knight", "sentinel", "şövalye"),
                    ("wizard", "mage", "büyücü"),
                    ("rogue", "scout", "haydut"),
                ]
            )
            if any(word in terms for word in words)
        ),
        None,
    )
    if archetype is None:
        return fixture(index, profile)
    base = fixture(archetype, profile)
    if index == 0:
        return base
    variant = fixture((archetype + index) % 5, profile)
    return DNA.model_validate(
        base.model_dump()
        | dict(
            name=f"{base.name} {index + 1}",
            seed=base.seed + index * 41,
            headwear=variant.headwear,
            cloak=["none", "mantle", "split", "mantle"][index - 1],
            breadth=[0.88, 1.17, 0.94, 1.06][index - 1],
            hair=variant.hair,
            colors=base.colors | variant.colors,
            weapon=variant.weapon,
        )
    )


async def sample_frames(renderer, intent, s, count):
    yaw = s.get("camera_yaw")
    if yaw is None:
        yaw = VIEWS[s["direction"]]
    frames = []
    for i in range(count):
        t = i / max(1, count - int(not s["loop"]))
        frames.append(
            await asyncio.to_thread(
                renderer.frame, intent, t, s["size"], yaw, s["intensity"]
            )
        )
    return frames


class Volumetric:
    def __init__(self, backend: Callable[[DNA], Backend] = PixelBackend):
        self.backend = backend

    async def design(self, p, index, brief, refs, s, others):
        profile = s.get("profile", "Stylized RPG")
        notes = []
        if isinstance(p, Mock):
            d = local_dna(index, brief, profile)
        else:
            d = DNA.model_validate(
                await p.structured(
                    f"Create distinct adult pixel character concept {index + 1}/5 for {brief}. Previous concepts: {others}. Describe silhouette, build, clothing and material choices as Character DNA JSON: "
                    + json.dumps(DNA.model_json_schema()),
                    refs,
                )
            )
            d = d.model_copy(update={"profile": profile})
        result = await asyncio.to_thread(design_sheet, d, s["size"], self.backend)
        if not isinstance(p, Mock):
            for _ in range(s["iterations"]):
                review = DesignReview.model_validate(
                    await p.structured(
                        "Evaluate volume, silhouette, clipping, face and material readability against "
                        + brief
                        + ". Provide a targeted patch only when needed. DNA "
                        + d.model_dump_json()
                        + " Schema "
                        + json.dumps(DesignReview.model_json_schema()),
                        result["views"],
                    )
                )
                notes.append(review.observation)
                if not review.patch:
                    break
                d = revised(d, review.patch)
                result = await asyncio.to_thread(
                    design_sheet, d, s["size"], self.backend
                )
        result["critique"] = notes
        return result

    async def resample(self, clip, s):
        dna = DNA.model_validate(clip["master"]["dna"])
        intent = Intent.model_validate(clip["motion"])
        renderer = await asyncio.to_thread(self.backend, dna)
        return (
            await sample_frames(renderer, intent, s, s["count"]),
            intent.model_dump(),
            [],
        )

    async def animate(self, p, master, brief, s):
        d = DNA.model_validate(master["dna"])
        preset = s["preset"]
        if isinstance(p, Mock):
            if preset == "Custom":
                raise ValueError("Local volume animation needs a preset")
            m = Intent(action=preset)
        else:
            m = Intent.model_validate(
                await p.structured(
                    "Map the requested movement to reusable rig intentions. Request "
                    + brief
                    + ". DNA "
                    + d.model_dump_json()
                    + " Respond as JSON: "
                    + json.dumps(Intent.model_json_schema())
                )
            )
        renderer = await asyncio.to_thread(self.backend, d)
        notes = []
        if not isinstance(p, Mock):
            for _ in range(s["iterations"]):
                contact = pack(await sample_frames(renderer, m, s, 8), 4)
                review = MotionReview.model_validate(
                    await p.structured(
                        "Inspect the pose sequence, stance, attachment and foot continuity. Suggest targeted timing or reach adjustments. "
                        + m.model_dump_json()
                        + " Schema: "
                        + json.dumps(MotionReview.model_json_schema()),
                        [uri(contact)],
                    )
                )
                notes.append(review.observation)
                patch = review.model_dump(exclude={"observation"}, exclude_none=True)
                if not patch:
                    break
                m = Intent.model_validate(m.model_dump() | patch)
        return await sample_frames(renderer, m, s, s["count"]), m.model_dump(), notes
