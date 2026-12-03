"""Render the five offline atelier concepts at native size and replay the same source in V4."""

import asyncio
from pathlib import Path
import json
from studio.pixels import pack, decode
from studio.providers import Mock
from studio.exporting import animated_gif
from studio.volume.design.workflow import concepts, advance, STAGES
from studio.volume.design.spec import DesignDNA
from studio.volume.render import PixelBackend
from studio.volume.spec import Intent
from studio.volume.motion.presets import make_plan
from studio.volume.art.plan import direct, Art

OUT = Path(__file__).parent / "generative"


async def main():
    OUT.mkdir(exist_ok=True)
    p = Mock()
    lineup = await concepts(p, "Moth and other travellers", [], (96, 96), "Cinematic")
    pack([decode(c["views"][0]) for c in lineup], 5).save(OUT / "concepts.png")
    finished = []
    animations = []
    progress = []
    sizes = (32, 64, 96, 128, 256)
    native = {size: [] for size in sizes}
    measurements = []
    for i, c in enumerate(lineup):
        for stage in STAGES:
            c = await advance(p, c, "Moth and other travellers", [])
            if not i:
                progress.append(decode(c["views"][3]))
        dna = DesignDNA.model_validate(c["dna"])
        (OUT / (dna.name.lower().replace(" ", "-") + ".json")).write_text(
            dna.model_dump_json(indent=2)
        )
        r = PixelBackend(dna)
        for size in sizes:
            counts = {}
            tile = r.frame(Intent(action="Idle"), 0, (size, size), 32, coverage=counts)
            native[size].append(tile)
            measurements.append(
                dict(
                    name=dna.name,
                    size=size,
                    triangles=len(r.faces),
                    submitted_triangles=int((r.lod <= size).sum()),
                    visible_components=sum(v > 0 for v in counts.values()),
                    covered_pixels=sum(counts.values()),
                )
            )

        finished.extend([decode(v) for v in c["views"]])
        plan = direct(make_plan("Relaxed walk", dna), Art(events=[], pose=0.55))
        animations.append([r.frame(plan, k / 12, (96, 96), 32) for k in range(12)])
    pack(finished, 4).save(OUT / "turnarounds.png")
    pack(progress, 4).save(OUT / "progression.png")
    frames = [pack([row[i] for row in animations], 5) for i in range(12)]
    (OUT / "walk.gif").write_bytes(animated_gif(frames, 12, True))
    for size in sizes:
        pack(native[size], 5).save(OUT / f"native-{size}.png")
    (OUT / "coverage.json").write_text(json.dumps(measurements, indent=2))
    print("5 designs, 40 stage checkpoints, 60 V4 frames")


if __name__ == "__main__":
    asyncio.run(main())
