"""Run with python -m examples.benchmark_motion. Trajectory figures use matplotlib."""

from pathlib import Path
from fractions import Fraction
from time import perf_counter
import json
import resource
import numpy as np
from PIL import Image, ImageDraw
from studio.volume.spec import fixture, Intent
from studio.volume.motion.presets import make_plan, PRESETS
from studio.volume.motion.plan import Controls
from studio.volume.motion.solver import centre_of_mass
from studio.volume.motion.analysis import analyze, debug_image, diagnostics
from studio.volume.rig import matrices, joints
from studio.volume.render import PixelBackend
from studio.pixels import pack
from studio.exporting import animated_gif

OUT = Path(__file__).parent / "organic"
COUNTS = (8, 12, 16, 24, 32, 64)
CASES = [
    ("Heavy sword attack", "Attack", "Heavy"),
    ("Relaxed walk", "Walk", "Tired"),
    ("Dodge", "Dodge", "Agile"),
]


def comparison(left, right):
    return pack([left, right], 2)


def legacy_trace(dna, intent, times):
    rig = joints(dna)
    tip = {"sword": [22, 57, 4, 1], "dagger": [17, 31, 4, 1], "staff": [7, 73, 2, 1]}[
        dna.weapon
    ]
    rows = []
    for t in times:
        w = matrices(rig, intent, t)
        positions = {k: m[:3, 3] for k, m in w.items()}
        positions["chest"] = (w["spine"] @ [0, 24, 0, 1])[:3]
        rows.append(
            dict(
                joints=positions,
                com=centre_of_mass(positions),
                weapon=(w["Rhand"] @ tip)[:3],
                feet={
                    side: min(
                        (w[side + "foot"] @ [0, -6, z, 1])[1] for z in (-7.5, 15.5)
                    )
                    for side in "LR"
                },
            )
        )
    return rows


def plot(rows, reference, duration, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time = np.array([r["t"] * duration for r in rows])
    fig, axes = plt.subplots(2, 2, figsize=(9, 5.6), layout="constrained")
    for side in "LR":
        track = np.array([r["feet"][side]["sole"] for r in rows])
        (line,) = axes[0, 0].plot(time, track[:, 1], label=side)
        axes[0, 0].plot(
            time,
            [r["feet"][side] for r in reference],
            color=line.get_color(),
            ls="--",
            alpha=0.65,
        )
        axes[0, 0].fill_between(
            time,
            0,
            track[:, 1] + 0.6,
            where=[r["feet"][side]["planted"] for r in rows],
            alpha=0.3,
        )
    axes[0, 0].set(
        title="Foot height and stance", xlabel="Time (s)", ylabel="Height (cm)"
    )
    for key, title, ax in [
        ("com", "Centre of mass", axes[0, 1]),
        ("weapon", "Weapon tip", axes[1, 0]),
    ]:
        v = np.array([r[key] for r in rows])
        ax.plot(v[:, 0], v[:, 1], label="organic")
        baseline = np.array([r[key] for r in reference])
        ax.plot(baseline[:, 0], baseline[:, 1], ls="--", label="legacy")
        ax.scatter(*v[0, :2], marker="o", label="start")
        ax.set(title=title, xlabel="Lateral (cm)", ylabel="Height (cm)")
    for joint in ("root", "chest", "Rhand"):
        pos = np.array([r["joints"][joint] for r in rows])
        (line,) = axes[1, 1].plot(
            time, np.linalg.norm(np.gradient(pos, time, axis=0), axis=1), label=joint
        )
        old_pos = np.array([r["joints"][joint] for r in reference])
        axes[1, 1].plot(
            time,
            np.linalg.norm(np.gradient(old_pos, time, axis=0), axis=1),
            ls="--",
            alpha=0.65,
            color=line.get_color(),
        )
    fig.suptitle(
        "Solid: organic    ·    Dashed: legacy    ·    Shading: organic stance"
    )
    axes[1, 1].set(title="Joint velocity", xlabel="Time (s)", ylabel="Speed (cm/s)")
    for ax in axes.flat:
        ax.grid(alpha=0.2)
        ax.legend(fontsize=8)
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    stats = []
    overview = []
    for idx, (action, old, style) in enumerate(CASES):
        d = fixture(idx)
        r = PixelBackend(d)
        plan = make_plan(action, d, Controls(personality=style))
        legacy = Intent(action=old)
        folder = OUT / d.build
        folder.mkdir(exist_ok=True)
        (folder / "choreography.json").write_text(plan.model_dump_json(indent=2))
        rows = analyze(d, plan, np.linspace(0, 1, 121))
        (folder / "telemetry.json").write_text(json.dumps(rows, separators=(",", ":")))
        (folder / "diagnostics.json").write_text(
            json.dumps(diagnostics(rows), indent=2)
        )
        plot(
            rows,
            legacy_trace(d, legacy, [r["t"] for r in rows]),
            plan.duration,
            folder / "trajectories.png",
        )
        debug = [debug_image(row, d, (128, 128), 38) for row in rows[::10]]
        pack(debug, 7).save(folder / "skeleton.png")
        for size in (64, 96, 128, 256):
            dest = folder / str(size)
            dest.mkdir(exist_ok=True)
            cache = {}
            for count in COUNTS:
                phases = [
                    Fraction(i, count if plan.periodic else count - 1)
                    for i in range(count)
                ]
                for phase in phases:
                    if phase in cache:
                        continue
                    start = perf_counter()
                    a = r.frame(legacy, float(phase), (size, size), 38)
                    mid = perf_counter()
                    b = r.frame(plan, float(phase), (size, size), 38)
                    end = perf_counter()
                    cache[phase] = (
                        comparison(a, b),
                        1000 * (mid - start),
                        1000 * (end - mid),
                    )
                ims = [cache[t][0] for t in phases]
                (dest / f"{count}.gif").write_bytes(
                    animated_gif(ims, count / plan.duration, plan.periodic)
                )
                pack(ims, min(4, count)).save(dest / f"{count}.png")
                stats.append(
                    dict(
                        build=d.build,
                        action=action,
                        size=size,
                        frames=count,
                        legacy_ms=round(
                            float(np.mean([cache[t][1] for t in phases])), 2
                        ),
                        organic_ms=round(
                            float(np.mean([cache[t][2] for t in phases])), 2
                        ),
                        peak_rss_mib=round(
                            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
                        ),
                        api_calls=0,
                    )
                )
                if size == 96 and count == 12:
                    overview.append((d.name, action, ims[::2]))
        print("Rendered", d.name, flush=True)
    board = Image.new("RGB", (6 * 192, 3 * 126), "#303039")
    draw = ImageDraw.Draw(board)
    for row, (name, act, ims) in enumerate(overview):
        y = row * 126
        draw.text(
            (8, y + 3),
            name + "   /   " + act + "     ·     each pair: legacy | organic",
            fill="#eef0e5",
        )
        for i, im in enumerate(ims):
            board.paste(im, (i * 192, y + 24), im)
    board.save(OUT / "comparison.png")
    demos = OUT / "presets"
    demos.mkdir(exist_ok=True)
    for i, name in enumerate(PRESETS):
        d = fixture(1 if "Spell" in name else 2 if name in ("Dodge", "Sprint") else 0)
        r = PixelBackend(d)
        m = make_plan(name, d)
        ims = [
            r.frame(m, j / (12 if m.periodic else 11), (96, 96), 38) for j in range(12)
        ]
        (demos / (name.lower().replace(" ", "-") + ".gif")).write_bytes(
            animated_gif(ims, 12 / m.duration, m.periodic)
        )
    (OUT / "measurements.json").write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
