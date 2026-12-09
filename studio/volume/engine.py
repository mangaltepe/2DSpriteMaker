import asyncio
import json
from typing import Literal
from PIL import Image
from pydantic import Field
from collections.abc import Callable
from .render import Backend, PixelBackend, VIEWS
from .spec import read_dna, DNA, Intent, Spec, Tone, Material, fixture
from ..pixels import uri, pack, palette
from ..providers import Mock
from .motion.plan import Choreography, Direction, Controls, Beat, playback_plan
from .motion.presets import make_plan, PRESETS
from .motion.analysis import analyze, diagnostics


from .art.plan import Art, Performance, ArtReview, direct, playback


class ArtisticDirection(Direction):
    look: Art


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
    coverage = []
    if d.version == "character-dna/2" and isinstance(renderer, PixelBackend):
        views = []
        for yaw in VIEWS.values():
            counts = {}
            views.append(renderer.frame(rest, 0, size, yaw, coverage=counts))
            coverage.append(counts)
    else:
        views = [renderer.frame(rest, 0, size, a) for a in VIEWS.values()]
    bbox = views[0].getbbox()
    if not bbox or not all(im.getbbox() for im in views):
        raise ValueError("Empty character view")
    left, top, right, bottom = bbox
    portrait = views[0].crop((left, top, right, top + max(1, (bottom - top) // 3)))
    result = dict(
        name=d.name,
        size=list(size),
        views=list(map(uri, views)),
        portrait=uri(portrait),
        palette=palette(views[0]),
        source=None,
        dna=d.model_dump(mode="json"),
        clay=uri(renderer.frame(rest, 0, size, 32, clay=True)),
    )

    if coverage:
        result["pixel_review"] = dict(
            size=size,
            visible_pixels=coverage,
            touches_frame=[
                any(a == b for a, b in zip(view.getbbox(), (0, 0, *size)))
                for view in views
            ],
            unresolved=[
                c.id
                for c in d.components
                if c.visible
                and c.minimum_pixels <= min(size)
                and max(row.get(c.id, 0) for row in coverage) <= 1
            ],
        )
    return result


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
    if isinstance(intent, Performance):
        intent = playback(intent, s["loop"])
    elif isinstance(intent, Choreography):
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
        dna = read_dna(clip["master"]["dna"])
        if getattr(dna, "rig_type", None) == "static":
            raise ValueError("This skeleton supports static views only")
        saved = clip["motion"]
        original = (
            Performance.model_validate(saved)
            if saved.get("version") == "artistic-motion/1"
            else None
        )
        data = s.get("score") or (saved["base"] if original else saved)
        intent = (
            Choreography.model_validate(data)
            if data.get("version") == "organic/1"
            else Intent.model_validate(data)
        )
        if isinstance(intent, Choreography):
            if s.get("motion_controls"):
                intent = intent.model_copy(
                    update={
                        "controls": Controls.model_validate(
                            intent.controls.model_dump() | s["motion_controls"]
                        )
                    }
                )
            if s.get("artistic_enabled") is not False and (
                original or s.get("artistic") is not None
            ):
                look = original.art.model_dump() if original else {}
                intent = direct(
                    intent, Art.model_validate(look | (s.get("artistic") or {}))
                )
        renderer = await asyncio.to_thread(self.backend, dna)
        return (
            await sample_frames(renderer, intent, s, s["count"]),
            intent.model_dump(mode="json"),
            [],
        )

    async def animate(self, p, master, brief, s):
        d = read_dna(master["dna"])
        if getattr(d, "rig_type", None) == "static":
            raise ValueError("This skeleton supports static views only")
        preset = s["preset"]
        controls = Controls.model_validate(s.get("motion_controls") or {})
        artistic = (
            s.get("artistic") is not None and s.get("artistic_enabled") is not False
        )
        look = Art.model_validate(s.get("artistic") or {})
        if s.get("score"):
            m = Choreography.model_validate(s["score"])
        elif isinstance(p, Mock):
            if preset == "Custom":
                raise ValueError("Choose a local preset or a motion director")
            m = make_plan(preset, d, controls)
        else:
            schema = ArtisticDirection if artistic else Direction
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
                + json.dumps(schema.model_json_schema())
            )
            if artistic:
                instruction += (
                    " Direct the staging, rhythm, expression and event colours in look. Events use organic normalized phase. Set events to null for the built-in score cues. User preferences "
                    + json.dumps(s["artistic"])
                )
            direction = schema.model_validate(await p.structured(instruction))
            if artistic:
                look = Art.model_validate(direction.look.model_dump() | s["artistic"])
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
        if artistic:
            plan = direct(m, look)
            if not isinstance(p, Mock):
                for _ in range(s["iterations"]):
                    played = playback(plan, s["loop"])
                    yaw = s.get("camera_yaw")
                    if yaw is None:
                        yaw = VIEWS[s["direction"]]
                    times = set(i / 8 for i in range(9))
                    from .art.pose import Clock, actor_time
                    from .art.quality import silhouette_report
                    import numpy as np

                    clock = Clock(played.base, played.art)
                    times.update(
                        float(np.interp(actor_time(b.t, played.base), clock.y, clock.x))
                        for b in played.base.beats
                        if b.impact
                    )
                    frames, masks = [], []
                    for t in sorted(times):
                        parts = {}
                        args = (played, t, s["size"], yaw, s["intensity"])
                        if isinstance(renderer, PixelBackend):
                            frame = await asyncio.to_thread(
                                renderer.frame, *args, layer_maps=parts
                            )
                        else:
                            frame = await asyncio.to_thread(renderer.frame, *args)
                        frames.append(frame)
                        mask = parts.get("character", frame).getchannel("A")
                        tile = Image.new("RGBA", frame.size, (20, 20, 28, 0))
                        tile.putalpha(mask)
                        masks.append(tile)
                    sheet = pack(frames, 4)
                    silhouette = pack(masks, 4)
                    trace = await asyncio.to_thread(
                        analyze,
                        d,
                        getattr(getattr(renderer, "scene", None), "score", played.base),
                        [clock(t) for t in sorted(times)],
                        s["intensity"],
                    )
                    review = ArtReview.model_validate(
                        await p.structured(
                            "Critique silhouette, gesture, impact timing, colour harmony, lighting and temporal consistency. Return targeted art adjustments only. Normalized sample times "
                            + json.dumps(sorted(times))
                            + " Ground diagnostics "
                            + json.dumps(diagnostics(trace))
                            + " Image-space silhouette diagnostics (sample indices; repeated masks may be intentional holds; border contact is a clipping warning, not proof; samples may be nonuniform) "
                            + json.dumps(silhouette_report(masks))
                            + " Ordered phase, centre of mass and weapon tip "
                            + json.dumps(
                                [
                                    {
                                        key: row[key]
                                        for key in ("phase", "com", "weapon")
                                    }
                                    for row in trace
                                ]
                            )
                            + " Presentation "
                            + plan.model_dump_json()
                            + " Schema "
                            + json.dumps(ArtReview.model_json_schema()),
                            [master["views"][0], uri(sheet), uri(silhouette)],
                        )
                    )
                    notes.append(review.observation)
                    if (
                        not review.adjustments
                        and not review.accent
                        and not review.revised_event
                    ):
                        break
                    if review.accent:
                        if review.accent.phase not in {b.phase for b in m.beats}:
                            raise ValueError("Unknown pose accent")
                        existing = [
                            a
                            for a in plan.art.accents
                            if a.phase != review.accent.phase
                        ]
                        plan = plan.model_copy(
                            update={
                                "art": Art.model_validate(
                                    plan.art.model_dump()
                                    | {"accents": existing + [review.accent]}
                                )
                            }
                        )
                    if review.revised_event:
                        cues = list(plan.art.events)
                        if review.event_index is None or review.event_index >= len(
                            cues
                        ):
                            raise ValueError("Unknown art event")
                        cues[review.event_index] = review.revised_event
                        plan = plan.model_copy(
                            update={"art": plan.art.model_copy(update={"events": cues})}
                        )
                    plan = Performance(
                        base=m,
                        art=Art.model_validate(
                            plan.art.model_dump() | review.adjustments
                        ),
                    )
            return (
                await sample_frames(renderer, plan, s, s["count"]),
                plan.model_dump(mode="json"),
                notes,
            )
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
