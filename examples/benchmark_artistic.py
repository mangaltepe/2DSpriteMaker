"""CPU-only three-generation comparison. Run from the repository root."""

from pathlib import Path
import json
import resource
import time
import numpy as np
from PIL import Image
from studio.volume.spec import fixture, Intent
from studio.volume.motion.presets import make_plan
from studio.volume.render import PixelBackend
from studio.volume.art.plan import direct, Art
from studio.volume.art.render import composite
from studio.pixels import pack
from studio.exporting import animated_gif

OUT = Path(__file__).parent / "artistic"
CASES = [
    ("heavy-strike", 0, "Heavy sword attack", "Attack", "Dark Fantasy", "Powerful"),
    (
        "fire-release",
        1,
        "Spell casting",
        "Cast spell",
        "Cinematic Pixel Art",
        "Elegant",
    ),
    ("dodge", 2, "Dodge", "Dodge", "Stylized Action", "Fearful"),
    ("idle", 1, "Idle breathing", "Idle", "High Detail", "Fatigued"),
    ("walk", 0, "Relaxed walk", "Walk", "Minimalist", "Confident"),
    ("sprint", 2, "Sprint", "Run", "Retro", "Confident"),
    ("slash", 2, "Sword slash", "Attack", "Stylized Action", "Confident"),
    ("lightning", 1, "Spell casting", "Cast spell", "High Detail", "Powerful"),
    ("defense", 0, "Shield defense", "Defend", "Cinematic Pixel Art", "Grounded"),
    ("landing", 0, "Landing", "Jump", "Dark Fantasy", "Powerful"),
    ("hit", 2, "Hit reaction", "Hurt", "Cinematic Pixel Art", "Fearful"),
    ("death", 0, "Death", "Death", "Dark Fantasy", "Fatigued"),
]


def main():
    OUT.mkdir(exist_ok=True)
    stats = []
    for name, index, action, old, profile, expression in CASES:
        dna = fixture(index)
        r = PixelBackend(dna)
        base = make_plan(action, dna)
        plan = direct(
            base,
            Art(
                profile=profile,
                expression=expression,
                element="lightning" if name == "lightning" else "fire",
            ),
        )
        intent = Intent(action=old)
        folder = OUT / name
        folder.mkdir(exist_ok=True)
        (folder / "motion.json").write_text(plan.model_dump_json(indent=2))
        for size in (64, 96, 128, 256):
            frames = []
            times = []
            aux = []
            silhouettes = []
            for i in range(12):
                t = i / (12 if base.periodic else 11)
                args = (t, (size, size), 38)
                parts = {}
                start = time.perf_counter()
                v2 = r.frame(intent, *args)
                v2end = time.perf_counter()
                v3 = r.frame(base, *args)
                v3end = time.perf_counter()
                v4 = r.frame(plan, *args, layer_maps=parts)
                end = time.perf_counter()
                assert v4.tobytes() == composite(parts).tobytes()
                times.append(
                    [
                        1000 * (v2end - start),
                        1000 * (v3end - v2end),
                        1000 * (end - v3end),
                        *[
                            r.scene.timings[k]
                            for k in (
                                "refine_ms",
                                "lighting_ms",
                                "effects_ms",
                                "simulation_ms",
                            )
                        ],
                    ]
                )
                frames.append(pack([v2, v3, v4], 3))
                if size == 96:
                    effects = composite(parts, ("trail", "particles"))
                    aux.append(
                        [
                            parts["character"],
                            parts["emissive"],
                            parts["trail"],
                            parts["particles"],
                            effects,
                            v4,
                        ]
                    )
                    silhouettes.append(parts["character"].getchannel("A"))
            (folder / f"{size}.gif").write_bytes(
                animated_gif(frames, 12 / base.duration, True)
            )
            pack(frames, 3).save(folder / f"{size}.png")
            if aux:
                (folder / "performance.gif").write_bytes(
                    animated_gif([a[-1] for a in aux], 12 / base.duration, True)
                )
                pack([a[-1] for a in aux], 4).save(folder / "sprites.png")
                if name in ("fire-release", "lightning"):
                    unlit = plan.model_copy(
                        update={
                            "art": plan.art.model_copy(update={"lighting": 0, "rim": 0})
                        }
                    )
                    pairs = [
                        pack([r.frame(unlit, i / 11, (size, size), 38), row[-1]], 2)
                        for i, row in enumerate(aux)
                    ]
                    pack(pairs, 3).save(folder / "lighting.png")
                (folder / "effects.gif").write_bytes(
                    animated_gif([a[4] for a in aux], 12 / base.duration, True)
                )
                pack([a for row in aux for a in row], 6).save(folder / "passes.png")
                black = []
                for mask in silhouettes:
                    tile = Image.new("RGBA", mask.size)
                    tile.putalpha(mask)
                    black.append(tile)
                pack(black, 6).save(folder / "silhouettes.png")
                if name in ("heavy-strike", "fire-release", "dodge"):
                    alternate = plan.model_copy(
                        update={"art": plan.art.model_copy(update={"stabilize": 0})}
                    )
                    compare = []
                    for i, row in enumerate(aux):
                        t = i / (12 if base.periodic else 11)
                        compare.append(
                            pack([r.frame(alternate, t, (size, size), 38), row[-1]], 2)
                        )
                    pack(compare, 3).save(folder / "refinement.png")
            stats.append(
                dict(
                    case=name,
                    size=size,
                    frames=12,
                    api_calls=0,
                    peak_process_mib=round(
                        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
                    ),
                    **dict(
                        zip(
                            [
                                "v2_ms",
                                "v3_ms",
                                "v4_ms",
                                "refine_ms",
                                "lighting_ms",
                                "effects_ms",
                                "simulation_ms",
                            ],
                            np.mean(times, axis=0).round(3),
                        )
                    ),
                )
            )
        print(name, flush=True)
    (OUT / "measurements.json").write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
