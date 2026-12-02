"""Optional on-demand inspection. Uses the clip snapshot and edited timeline."""

import json
from .analysis import analyze, LINKS
from .plan import Choreography, playback_plan
from .presets import ALIASES
from ..render import VIEWS, PixelBackend, project
from ..spec import DNA, Intent
from ...pixels import uri
import numpy as np


def inspect_clip(clip):
    dna = DNA.model_validate(clip["master"]["dna"])
    plan = Choreography.model_validate(clip["motion"])
    yaw = clip.get("camera_yaw")
    if yaw is None:
        yaw = VIEWS[clip["direction"]]
    size = tuple(clip["size"])
    amp = clip["intensity"]
    times = [
        i / max(1, clip["count"] - int(not clip["loop"])) for i in clip["timeline"]
    ]
    groups = {}
    for n, at in enumerate(clip["timeline"]):
        override = clip.get("overrides", {}).get(str(at))
        key = (
            json.dumps(override, sort_keys=True)
            if override and override.get("version") == "organic/1"
            else ""
        )
        groups.setdefault(key, []).append(n)
    rows = [None] * len(times)
    for key, indices in groups.items():
        score = Choreography.model_validate_json(key) if key else plan
        sampled = analyze(
            dna, playback_plan(score, clip["loop"]), [times[i] for i in indices], amp
        )
        for i, row in zip(indices, sampled):
            rows[i] = row
    presets = {v: k for k, v in ALIASES.items()} | {
        "Heavy sword attack": "Attack",
        "Heavy armored walk": "Walk",
        "Confident walk": "Walk",
        "Sprint": "Run",
        "Spell preparation": "Cast spell",
        "Landing": "Jump",
        "Relaxed walk": "Walk",
    }
    act = presets.get(plan.action, plan.action)
    legacy = (
        Intent(action=act)
        if act in Intent.model_json_schema()["properties"]["action"]["enum"]
        else None
    )
    backend = PixelBackend(dna)

    def xy(v):
        p = np.asarray(v, dtype=float).copy()
        p[1] *= dna.height
        return project(p[None], size, yaw)[0][0, :2].round(2).tolist()

    frames = []
    for n, row in enumerate(rows):
        at = clip["timeline"][n]
        override = clip.get("overrides", {}).get(str(at))
        frames.append(
            dict(
                phase=row["phase"],
                joints={k: xy(v) for k, v in row["joints"].items()},
                com=xy(row["com"]),
                weapon=xy(row["weapon"]),
                soles={s: xy(f["sole"]) for s, f in row["feet"].items()},
                planted=[s for s, f in row["feet"].items() if f["planted"]],
                edited=at in clip.get("replacements", [])
                or bool(override and override.get("version") != "organic/1"),
                legacy=uri(backend.frame(legacy, times[n], size, yaw, amp))
                if legacy
                else None,
            )
        )
    return dict(size=size, links=LINKS, frames=frames)
