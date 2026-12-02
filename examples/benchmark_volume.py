"""Rebuild the checked-in visual evidence: python -m examples.benchmark_volume."""

import json
import time
from pathlib import Path
from PIL import Image, ImageDraw
from studio.volume.render import PixelBackend, VIEWS
from studio.volume.spec import fixture, Intent
from studio.designs import character, motion
from studio.geometry import Renderer
from studio.exporting import animated_gif
from studio.pixels import pack

OUT = Path(__file__).parent / "volumetric"
N = 12


def compare(master, legacy):
    def framed(im):
        crop = im.crop(im.getbbox())
        scale = 86 / max(crop.size)
        piece = crop.resize(
            (max(1, round(crop.width * scale)), max(1, round(crop.height * scale))),
            Image.Resampling.NEAREST,
        )
        out = Image.new("RGBA", (96, 96))
        out.alpha_composite(piece, ((96 - piece.width) // 2, 92 - piece.height))
        return out

    return [framed(im) for im in (legacy, master)]


def main():
    OUT.mkdir(exist_ok=True)
    stats = []
    comparisons = []
    turns = []
    poses = []
    for i, old in enumerate([1, 2, 3]):
        d = fixture(i)
        r = PixelBackend(d)
        legacy = Renderer(character(old))
        folder = OUT / d.build
        folder.mkdir(exist_ok=True)
        (folder / "dna.json").write_text(d.model_dump_json(indent=2))
        for resolution in (64, 96, 128):
            size = (resolution, resolution)
            dest = folder / str(resolution)
            dest.mkdir(exist_ok=True)
            views = [r.frame(Intent(action="Idle"), 0, size, v) for v in VIEWS.values()]
            pack(views, 4).save(dest / "turnaround.png")
            if resolution == 96:
                turns.extend(views)
                for v, im in zip(VIEWS, views):
                    comparisons.extend(
                        compare(im, legacy.frame(direction=v, size=size))
                    )
                views[-1].save(folder / "sprite.png")
            for act in ("Idle", "Walk", "Attack"):
                m = Intent(action=act)
                loop = act != "Attack"
                start = time.perf_counter()
                ims = [
                    r.frame(m, j / (N if loop else N - 1), size, 32) for j in range(N)
                ]
                ms = (time.perf_counter() - start) * 1000
                sheet = pack(ims, 6)
                sheet.save(dest / (act.lower() + ".png"))
                (dest / (act.lower() + ".gif")).write_bytes(animated_gif(ims, 12, loop))
                rig_start = time.perf_counter()
                rig_motion = motion(act)
                old_frames = [
                    legacy.frame(
                        rig_motion,
                        j / (N if loop else N - 1),
                        "Three-quarter",
                        size,
                    )
                    for j in range(N)
                ]
                rig_ms = (time.perf_counter() - rig_start) * 1000 / N
                stats.append(
                    dict(
                        character=d.name,
                        resolution=resolution,
                        action=act,
                        frames=N,
                        rig_ms_per_frame=round(rig_ms, 2),
                        ms_per_frame=round(ms / N, 2),
                        unique_frames=len({im.tobytes() for im in ims}),
                        api_calls=0,
                        triangles=len(r.faces),
                    )
                )
                if resolution == 96:
                    poses.extend(ims[::3])
                    pack(old_frames, 6).save(dest / ("rig-" + act.lower() + ".png"))

    def board(ims, headings, path):
        cols = len(headings)
        cell = 192
        names = [fixture(i).name for i in range(3)]
        board = Image.new("RGB", (cols * cell, 28 + 3 * (cell + 22)), "#262630")
        draw = ImageDraw.Draw(board)
        for c, title in enumerate(headings):
            draw.text((c * cell + 8, 7), title, fill="#dbd9d3")
        for row, name in enumerate(names):
            y = 28 + row * (cell + 22)
            draw.text((8, y + 3), name, fill="#c1d4ac")
            for col in range(cols):
                im = ims[row * cols + col]
                bg = Image.new("RGB", im.size, "#312f3a")
                bg.paste(im, mask=im.getchannel("A"))
                board.paste(
                    bg.resize((cell, cell), Image.Resampling.NEAREST),
                    (col * cell, y + 22),
                )
        board.save(OUT / path)

    board(turns, list(VIEWS), "turnarounds.png")
    board(
        comparisons,
        [f"{v} / {engine}" for v in VIEWS for engine in ("Rig", "Volume")],
        "rig-comparison.png",
    )
    board(
        poses,
        [
            f"{act} / {j + 1:02}"
            for act in ("Idle", "Walk", "Attack")
            for j in range(0, N, 3)
        ],
        "motion-contact.png",
    )
    (OUT / "measurements.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    main()
