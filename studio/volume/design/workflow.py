"""One inexpensive lineup, then checkpointed design work on the selected concept."""

import asyncio
import json
from typing import Literal
import numpy as np
from PIL import Image
from pydantic import Field
from ..engine import design_sheet
from ..spec import Spec
from ...providers import Mock, ProviderError
from ...pixels import decode, uri, pack
from .spec import DesignDNA, Component, Pigment, Name, Node, Socket, limit
from .atelier import Draft, Five, construct, local_draft, local_layers, seed_for

STAGES = (
    "anatomy",
    "wardrobe",
    "equipment",
    "features",
    "surface",
    "materials",
    "pixel",
    "review",
)
GUIDES = {
    "anatomy": "Refine anatomical volumes, landmarks, posture and any additional joint chains from the clay preview.",
    "wardrobe": "Construct fitted, layered clothing with its own volume. Follow the actual named body dimensions.",
    "equipment": "Design original equipment with sockets and equipment silhouette. For a right-hand prop define weapon_tip in Rhand coordinates.",
    "features": "Shape the face and hair for the blueprint's age and personality. Preserve signature features.",
    "surface": "Attach engraving, hems and ornaments relative to an existing component; set minimum_pixels to budget fine details.",
    "materials": "Author pigment ramps and compact object-space binary tiles. Keep the palette coherent.",
    "pixel": "Compare native-size views; revise only details that merge or disappear at the target size.",
    "review": "Compare reference, brief and four views for originality, anatomy and legibility. Give an observation and at most one targeted component correction.",
}


class Patch(Spec):
    observation: str = Field(default="", max_length=600)
    proportions: dict[
        Literal["height", "breadth", "arm_length", "leg_length"], float
    ] = Field(default_factory=dict)
    upsert: list[Component] = Field(default_factory=list, max_length=32)
    remove: list[Name] = Field(default_factory=list, max_length=16)
    materials: dict[Name, Pigment] = Field(default_factory=dict, max_length=12)
    joints: list[Node] = Field(default_factory=list, max_length=12)
    sockets: dict[Name, Socket] = Field(default_factory=dict, max_length=12)


def locked_subtree(d):
    family = set()
    for c in d.components:
        if c.locked or c.parent in family:
            family.add(c.id)
    return family


def protected(d):
    """Locks cover descendants and the ancestors that determine their placement."""
    family = locked_subtree(d)
    parents = {c.id: c.parent for c in d.components}
    for key in tuple(family):
        while parents[key]:
            key = parents[key]
            family.add(key)
    return family


def apply_patch(d, patch, target=None):
    parts = {c.id: c for c in d.components}
    locked = protected(d)
    keys = [c.id for c in patch.upsert] + patch.remove
    if (
        len(keys) != len(set(keys))
        or locked.intersection(keys)
        or any(k not in parts for k in patch.remove)
    ):
        raise ValueError(
            "Patch conflicts with a locked, duplicate or missing component"
        )
    if target and (
        keys != [target]
        or patch.proportions
        or patch.materials
        or patch.remove
        or patch.joints
        or patch.sockets
    ):
        raise ValueError("Regeneration must replace only the selected component")
    if locked and patch.proportions:
        raise ValueError("Proportion changes would move locked components")
    subtree = locked_subtree(d)
    for c in patch.upsert:
        if (
            c.locked
            or c.parent in subtree
            and (c.id not in parts or parts[c.id].parent != c.parent)
        ):
            raise ValueError("Cannot author locked subtrees")
    if {parts[k].material for k in locked}.intersection(patch.materials) or {
        parts[k].attachment for k in locked
    }.intersection(patch.sockets):
        raise ValueError("A locked component uses that material or socket")
    for k in patch.remove:
        del parts[k]
    parts.update({c.id: c for c in patch.upsert})
    ordered = {}

    def include(c, path):
        if c.id in ordered:
            return
        if c.id in path or (c.parent and c.parent not in parts):
            raise ValueError(
                "A component needs an existing parent and an acyclic hierarchy"
            )
        if c.parent:
            include(parts[c.parent], path | {c.id})
        ordered[c.id] = c

    for c in parts.values():
        include(c, set())
    return DesignDNA.model_validate(
        d.model_dump()
        | patch.proportions
        | dict(
            components=list(ordered.values()),
            materials=d.materials | patch.materials,
            joints=d.joints + patch.joints,
            sockets=d.sockets | patch.sockets,
        )
    )


def snapshot(d, stage, provider, note, size):
    return dict(
        dna=d.model_dump(mode="json"),
        stage=stage,
        provider=provider,
        note=note,
        size=list(size),
    )


def revise(concept, d, stage, provider, note, size, *, record_stage=True):
    sheet = design_sheet(d, size)
    entry = snapshot(d, stage, provider, note, size)
    old = {c["id"]: c for c in concept["dna"]["components"]}
    new = {c.id: c.model_dump(mode="json") for c in d.components}
    entry["changed"] = [
        key for key in old.keys() | new.keys() if old.get(key) != new.get(key)
    ]
    entry["changed"].sort()
    log = concept["history"][: concept["cursor"] + 1] + [entry]
    log = log[-20:]
    checkpoints = dict(concept.get("checkpoints", {}))
    if record_stage and stage > concept["stage"]:
        checkpoints[str(stage)] = entry
    return (
        concept
        | sheet
        | dict(
            checkpoints=checkpoints,
            history=log,
            cursor=len(log) - 1,
            stage=stage,
            revision=concept["revision"] + 1,
        )
    )


def restore(concept, delta):
    cursor = concept["cursor"] + delta
    if not 0 <= cursor < len(concept["history"]):
        raise ValueError("No revision in that direction")
    state = concept["history"][cursor]
    return (
        concept
        | design_sheet(
            DesignDNA.model_validate(state["dna"]), state.get("size", concept["size"])
        )
        | dict(cursor=cursor, stage=state["stage"], revision=concept["revision"] + 1)
    )


def check_silhouettes(sheets):
    masks = []
    for sheet in sheets:
        views = np.stack(
            [
                np.asarray(
                    decode(im)
                    .getchannel("A")
                    .resize((48, 48), Image.Resampling.NEAREST)
                )
                > 0
                for im in sheet["views"][:2]
            ]
        )
        for prior in masks:
            if (
                np.count_nonzero(views & prior)
                / max(1, np.count_nonzero(views | prior))
                > 0.975
            ):
                raise ValueError(
                    "Concept silhouettes are too similar in front and side views"
                )
        masks.append(views)


async def concepts(
    provider, brief, refs, size, profile, index=None, previous=(), revision=0
):
    n = 5 if index is None else 1
    slots = range(5) if index is None else [index]
    if isinstance(provider, Mock):
        terms = brief.lower()
        family = next(
            (
                j
                for j, word in enumerate(("moth", "bell", "reed", "meridian", "coral"))
                if word in terms
            ),
            0,
        )
        variants = [(family + i) % 5 for i in slots]
        drafts = [local_draft(j, min(size), profile) for j in variants]
        if index is not None and revision:
            draft = drafts[0]
            angle = [-16, 12, 21, -9][(revision - 1) % 4]
            silhouette = [
                c.model_copy(
                    update={
                        "transform": c.transform.model_copy(
                            update={
                                "rotate": (angle, angle / 2, angle * 0.7),
                                "scale": (1.13, 0.92, 1),
                            }
                        )
                    }
                )
                for c in draft.silhouette
            ]
            drafts = [
                draft.model_copy(
                    update={
                        "name": draft.name + " · " + str(revision + 1),
                        "silhouette": silhouette,
                    }
                )
            ]
    else:
        variants = [None] * n
        schema = Five if n == 5 else Draft
        prompt = (
            f"Art-direct {n} distinct inexpensive character concept(s) for {brief}. Target {size}, {profile}. "
            "Interpret any reference images. Each blueprint needs recognizable personality, proportions, palette and shape language. "
            "Supply 1-4 original silhouette solids per sketch. Set scaffold=false to author the anatomy entirely from solids, or start with the neutral humanoid scaffold; joint attachments root at pelvis, spine at chest base, head, Larm/Rarm and Rhand etc. Use a static skeleton with authored joints for other anatomies. "
            "Coordinates in cm, y up, z forward, x anatomical right. Loft sections [y,rx,rz,cx,cz,twistDegrees]. Profiles convex. Standard pigments textile,hem,enamel,brass,skin,mane,sole,glint,pupil. "
            "Limit detail until selection. Avoid duplicating these concepts: "
            + json.dumps(list(previous))
            + " Schema "
            + json.dumps(schema.model_json_schema())
        )
        answer = schema.model_validate(await provider.structured(prompt, refs))
        drafts = answer.concepts if n == 5 else [answer]
    if len({d.name for d in drafts}) != n:
        raise ValueError("Concepts need distinct identities")
    result = []
    for slot, draft, variant in zip(slots, drafts, variants):
        draft = draft.model_copy(
            update={
                "blueprint": draft.blueprint.model_copy(update={"target": min(size)})
            }
        )
        dna = construct(draft, seed_for(brief, slot, revision), profile)
        preview = tuple(max(16, round(v * min(1, 64 / max(size)))) for v in size)
        sheet = await asyncio.to_thread(design_sheet, dna, preview)
        initial = snapshot(dna, 0, type(provider).__name__, "Foundation", preview)
        initial["changed"] = [c.id for c in dna.components]
        result.append(
            sheet
            | dict(
                checkpoints={"0": initial},
                target_size=list(size),
                variant=variant,
                stage=0,
                revision=revision,
                cursor=0,
                history=[initial],
            )
        )
    check_silhouettes(result)
    return result


def local_patch(d, variant, stage, target=None, revision=0, report=None):
    if target:
        old = next(c for c in d.components if c.id == target)
        trans = old.transform.model_dump()
        # Rotate or reshape only the selected component in its original coordinate frame.
        rot = list(trans["rotate"])
        rot[2] = (rot[2] + (11 if revision % 2 else -7) + 180) % 360 - 180
        scale = list(trans["scale"])
        scale[0] = max(0.08, min(5, scale[0] * 1.12))
        trans.update(rotate=rot, scale=scale)
        return Patch(
            upsert=[Component.model_validate(old.model_dump() | {"transform": trans})],
            observation="Adjusted local width and silhouette angle.",
        )
    if variant is None:
        raise ValueError(
            "Use the design provider or the component editor for this authored concept"
        )
    rows = local_layers(d, variant, stage)
    present = {c.id for c in d.components}
    immutable = protected(d)
    subtree = locked_subtree(d)
    available = present - subtree
    editable = []
    for c in rows:
        if c.id not in immutable and (not c.parent or c.parent in available):
            editable.append(c)
            available.add(c.id)
    rows = editable
    mats = {}
    sockets = {}
    if stage == "anatomy":
        head = next((c for c in d.components if c.id == "jaw"), None)
        if head and head.id not in immutable:
            trans = head.transform.model_dump()
            trans["rotate"] = (3 + variant, -2 * variant, variant - 2)
            rows.append(
                Component.model_validate(head.model_dump() | {"transform": trans})
            )
    if stage == "equipment" and not any(
        c.attachment == "weapon_tip" and c.id in immutable for c in d.components
    ):
        sockets["weapon_tip"] = Socket(
            joint="Rhand",
            offset=[(5, 69, 4), (9, 38, 3), (27, 65, 4), (-3, 61, 4), (25, 38, 4)][
                variant
            ],
        )
    if stage == "materials" and not any(
        c.material == "hem" and c.id in immutable for c in d.components
    ):
        mat = d.materials["hem"]
        pattern = dict(
            tile=["1001", "0110", "0110", "1001"],
            pitch=4.7 + variant,
            angle=15 * variant,
            contrast=1,
            minimum_pixels=64,
        )
        mats["hem"] = Pigment.model_validate(mat.model_dump() | {"pattern": pattern})
    if stage == "pixel":
        for c in d.components:
            if (
                c.id.startswith("eye-")
                and c.id not in immutable
                and d.blueprint.target <= 96
                and (report or {}).get("visible_pixels", [{}])[0].get(c.id, 0) < 4
            ):
                trans = c.transform.model_dump() | {"scale": (1.22, 1.28, 1)}
                rows.append(
                    Component.model_validate(c.model_dump() | {"transform": trans})
                )
    notes = {
        "review": "Four native views reviewed; "
        + str(len((report or {}).get("unresolved", [])))
        + " components cover at most one visible pixel across these views.",
        "materials": "Anchored a repeating pigment motif in garment coordinates.",
        "pixel": "Checked the target-size features and adjusted eye clusters where applicable.",
    }
    return Patch(
        upsert=rows,
        materials=mats,
        sockets=sockets,
        observation=notes.get(stage, "Applied " + stage + " design."),
    )


async def advance(
    provider, concept, brief, refs, target=None, instruction="", corrections=0
):
    d = DesignDNA.model_validate(concept["dna"])
    n = concept["stage"]
    if not target and n >= len(STAGES):
        raise ValueError("All design stages are complete")
    if target and (
        target not in {c.id for c in d.components} or target in protected(d)
    ):
        raise ValueError("Select an unlocked component")
    stage = "component" if target else STAGES[n]
    if isinstance(provider, Mock):
        patch = local_patch(
            d,
            concept.get("variant"),
            stage,
            target,
            concept["revision"],
            concept.get("pixel_review"),
        )
    else:
        selected = [
            c.model_dump(mode="json")
            for c in d.components
            if c.id == target
            or (
                not target
                and c.layer
                in {
                    "anatomy": {"anatomy", "face"},
                    "features": {"face", "hair"},
                    "wardrobe": {"anatomy", "clothes"},
                    "equipment": {"equipment"},
                    "surface": {"clothes", "armor"},
                    "pixel": {"face"},
                }.get(stage, set())
            )
        ]
        if not target:
            compact = []
            for item in selected:
                if len(json.dumps(item["geometry"])) > 1600:
                    item = item | {
                        "geometry": {
                            "op": item["geometry"]["op"],
                            "summary": "detailed mesh; preserve unless a replacement is necessary",
                        }
                    }
                compact.append(item)
            selected = compact
        context = dict(
            brief=brief,
            blueprint=d.blueprint.model_dump(),
            request=instruction,
            stage=stage,
            target=target,
            inventory=[
                (c.id, c.parent, c.attachment, c.layer, c.material)
                for c in d.components
            ],
            joints=d.hierarchy(),
            roles=d.roles,
            rig_type=d.rig_type,
            proportions={
                k: getattr(d, k)
                for k in ("height", "breadth", "arm_length", "leg_length")
            },
            sockets=d.model_dump()["sockets"],
            materials=d.model_dump()["materials"],
            component_source=selected,
            locked=sorted(protected(d)),
            triangle_budget=limit("TRIANGLES", 12000),
            pixel_diagnostics=concept.get("pixel_review", {}),
            available_requests=max(
                0, getattr(provider, "limit", 0) - getattr(provider, "calls", 0)
            ),
        )
        contact = uri(pack([decode(v) for v in concept["views"]], 4))
        prompt = (
            ("Replace only the specified component." if target else GUIDES[stage])
            + " Prioritize readable silhouette at the target pixel resolution: differentiated large/medium/small shape masses, purposeful asymmetry, distinct head/torso/limb silhouettes, layered fabric and armor with visible seams, and restrained focal accents. Avoid tiny detail clusters that disappear at native size; preserve locked components and the approved identity. "
            + " Return a declarative patch. Omit unchanged items. Centimetres, y up, convex profiles, loft rings [y,rx,rz,cx,cz,twistDegrees]. "
            + json.dumps(context)
            + " Schema "
            + json.dumps(Patch.model_json_schema())
        )
    feedback = ""
    retries = min(2, max(0, corrections))
    for attempt in range(1 + retries):
        try:
            if not isinstance(provider, Mock):
                response = await provider.structured(
                    prompt + feedback, [*refs, contact, concept["clay"]]
                )
                patch = Patch.model_validate(response)
            if patch.proportions and stage != "anatomy":
                raise ValueError("Adjust body proportions at the anatomy stage")
            if stage == "review" and (
                len(patch.upsert) + len(patch.remove) > 1
                or patch.joints
                or patch.sockets
                or len(patch.materials) > 1
            ):
                raise ValueError("Final review must be targeted")
            next_d = apply_patch(d, patch, target)
            return await asyncio.to_thread(
                revise,
                concept,
                next_d,
                n if target else n + 1,
                type(provider).__name__,
                patch.observation,
                concept["target_size"],
            )
        except ProviderError:
            raise
        except ValueError as exc:
            if isinstance(provider, Mock) or attempt >= retries:
                raise
            feedback = (
                " Previous patch failed validation. Correct only this stage: "
                + str(exc)[:480]
            )
