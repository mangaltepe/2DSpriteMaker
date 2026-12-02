import asyncio
import json
from typing import Literal
from pydantic import Field
from collections.abc import Callable
from .render import Backend, PixelBackend, VIEWS
from .spec import DNA, Intent, Spec, Tone, Material, fixture
from ..pixels import uri, pack, palette
from ..providers import Mock
from .motion.plan import Choreography, Direction, Controls, Beat, playback_plan
from .motion.presets import make_plan, PRESETS
from .motion.analysis import analyze, diagnostics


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
    controls: Controls | None = None
    beat_index: int | None = Field(default=None, ge=0, le=31)
    replacement: Beat | None = None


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
    if isinstance(intent, Choreography):
        intent = playback_plan(intent, s["loop"])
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
        data = s.get("score") or clip["motion"]
        intent = (
            Choreography.model_validate(data)
            if data.get("version") == "organic/1"
            else Intent.model_validate(data)
        )
        if isinstance(intent, Choreography) and s.get("motion_controls"):
            intent = intent.model_copy(
                update={
                    "controls": Controls.model_validate(
                        intent.controls.model_dump() | s["motion_controls"]
                    )
                }
            )
        renderer = await asyncio.to_thread(self.backend, dna)
        return (
            await sample_frames(renderer, intent, s, s["count"]),
            intent.model_dump(mode="json"),
            [],
        )

    async def animate(self, p, master, brief, s):
        d = DNA.model_validate(master["dna"])
        preset = s["preset"]
        controls = Controls.model_validate(s.get("motion_controls") or {})
        if s.get("score"):
            m = Choreography.model_validate(s["score"])
        elif isinstance(p, Mock):
            if preset == "Custom":
                raise ValueError("Choose a local preset or a motion director")
            m = make_plan(preset, d, controls)
        else:
            instruction = (
                "Direct a full-body performance for "
                + brief
                + ". Character "
                + d.model_dump_json()
                + ". Use a complete score for custom movement. Hands are offsets from the shoulder in chest space, x anatomical right, y up, z forward, in cm. Stage support changes, gaze, hand arcs and staggered recovery. Specify stance and swing. Root values are offsets from pelvis rest. Cyclic scores must match endpoints. Requested preset "
                + preset
                + ". For a preset-only direction choose an exact action from "
                + json.dumps(PRESETS)
                + ". For other actions include the authored score. Requested performance controls "
                + controls.model_dump_json()
                + ". Return JSON conforming to "
                + json.dumps(Direction.model_json_schema())
            )
            direction = Direction.model_validate(await p.structured(instruction))
            if controls.personality == "Natural":
                controls = controls.model_copy(
                    update={"personality": direction.personality}
                )
            m = direction.score or make_plan(direction.action, d, controls)
            if direction.personality != "Natural":
                m = m.model_copy(
                    update={
                        "controls": m.controls.model_copy(
                            update={"personality": direction.personality}
                        )
                    }
                )
        if s.get("motion_controls"):
            m = m.model_copy(
                update={
                    "controls": Controls.model_validate(
                        m.controls.model_dump() | s["motion_controls"]
                    )
                }
            )
        renderer = await asyncio.to_thread(self.backend, d)
        notes = []
        if not isinstance(p, Mock):
            for _ in range(s["iterations"]):
                played = playback_plan(m, s["loop"])
                times = sorted(
                    {round(i / 7, 4) for i in range(8)}
                    | {beat.t for beat in played.beats if beat.impact}
                )
                yaw = (
                    VIEWS[s["direction"]]
                    if s.get("camera_yaw") is None
                    else s["camera_yaw"]
                )
                frames = [
                    await asyncio.to_thread(
                        renderer.frame, played, t, s["size"], yaw, s["intensity"]
                    )
                    for t in times
                ]
                trajectory = await asyncio.to_thread(
                    analyze, d, played, times, s["intensity"]
                )
                measures = diagnostics(trajectory)
                for row in trajectory:
                    row["joints"] = {
                        k: v
                        for k, v in row["joints"].items()
                        if k in ("root", "chest", "Rhand", "Lknee")
                    }
                review = MotionReview.model_validate(
                    await p.structured(
                        "Evaluate timing, stiffness, silhouette, planted feet, weight and weapon follow-through. Images are the approved reference and chronological poses. Propose only an indicated pose or controls correction. Score "
                        + m.model_dump_json()
                        + " Diagnostics "
                        + json.dumps({"measurements": measures, "poses": trajectory})
                        + " Output schema "
                        + json.dumps(MotionReview.model_json_schema()),
                        [master["views"][0], uri(pack(frames, 4))],
                    )
                )
                notes.append(review.observation)
                if not review.controls and not review.replacement:
                    break
                data = m.model_dump()
                if review.controls:
                    data["controls"].update(
                        review.controls.model_dump(exclude_unset=True)
                    )
                if review.replacement:
                    idx = review.beat_index
                    if idx is None or idx >= len(m.beats):
                        raise ValueError("Invalid critique target")
                    data["beats"][idx] = review.replacement.model_dump()
                    if m.periodic and idx in (0, len(m.beats) - 1):
                        other = len(m.beats) - 1 if idx == 0 else 0
                        data["beats"][other] = data["beats"][idx] | {
                            "t": float(idx == 0)
                        }
                m = Choreography.model_validate(data)
        return (
            await sample_frames(renderer, m, s, s["count"]),
            m.model_dump(mode="json"),
            notes,
        )
