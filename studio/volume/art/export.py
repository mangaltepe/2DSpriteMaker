"""Reconstruct passes on demand from the owning clip. Replaced pixels get a flat character plate."""

import json
from PIL import Image
from typing import get_args
from ...pixels import decode, png
from ..render import PixelBackend, VIEWS
from ..spec import DNA, Intent, Layer
from .plan import Performance, playback
from .render import composite, ORDER
from ..motion.presets import ALIASES


def plates(clip, baseline=None):
    dna = DNA.model_validate(clip["master"]["dna"])
    backend = PixelBackend(dna)
    size = tuple(clip["size"])
    yaw = clip.get("camera_yaw")
    if yaw is None:
        yaw = VIEWS[clip["direction"]]
    blank = Image.new("RGBA", size)
    cache = {}
    for index, at in enumerate(clip["timeline"]):
        source = clip.get("overrides", {}).get(str(at), clip["motion"])
        if (
            at in clip.get("replacements", [])
            or source.get("version") != "artistic-motion/1"
        ):
            flattened = {
                k: decode(clip["frames"][index]) if k == "character" else blank
                for k in ORDER
            }
            if not baseline:
                flattened.update({"body-" + name: blank for name in get_args(Layer)})
            yield flattened
            continue
        key = json.dumps(source, sort_keys=True)
        if key not in cache:
            p = playback(Performance.model_validate(source), clip["loop"])
            if baseline == "V3":
                p = p.base
            elif baseline == "V2":
                names = {v: k for k, v in ALIASES.items()} | {
                    "Heavy sword attack": "Attack",
                    "Confident walk": "Walk",
                    "Heavy armored walk": "Walk",
                    "Landing": "Jump",
                    "Sprint": "Run",
                    "Spell preparation": "Cast spell",
                }
                name = names.get(p.base.action, p.base.action)
                if (
                    name
                    not in Intent.model_json_schema()["properties"]["action"]["enum"]
                ):
                    raise ValueError("No V2 counterpart for this action")
                p = Intent(action=name)
            cache[key] = p
        t = at / max(1, clip["count"] - int(not clip["loop"]))
        layers = {}
        frame = backend.frame(
            cache[key],
            t,
            size,
            yaw,
            clip["intensity"],
            layer_maps=None if baseline else layers,
        )
        if not baseline:
            for name in get_args(Layer):
                layers.setdefault("body-" + name, blank)
        yield {"character": frame} if baseline else layers


def export_plates(z, clip):
    for i, layers in enumerate(plates(clip)):
        layers["effects"] = composite(layers, ("trail", "particles"))
        layers["character-lit"] = composite(layers, ("character", "emissive"))
        for name, image in layers.items():
            z.writestr(f"passes/{name}/{i:03}.png", png(image))
    z.writestr(
        "passes/composition.json",
        json.dumps(
            {
                "operation": "source-over",
                "order": ORDER,
                "alternates": {
                    "character-lit": ["character", "emissive"],
                    "effects": ["trail", "particles"],
                },
                "replaced_frames": "flattened into character",
            }
        ),
    )
