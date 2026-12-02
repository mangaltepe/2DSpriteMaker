"""Run from repository root with python -m examples.generate."""

from pathlib import Path
from studio.designs import character, motion
from studio.geometry import Renderer
from studio.pixels import pack


def main():
    folder = Path(__file__).parent
    for i in range(3):
        c = character(i)
        r = Renderer(c)
        prefix = c.name.lower().replace(" ", "-")
        (folder / (prefix + ".json")).write_text(c.model_dump_json(indent=2))
        r.frame().save(folder / (prefix + ".png"))
        for name, n in [("Idle", 6), ("Walk", 11), ("Attack", 9)]:
            m = motion(name)
            (folder / (name.lower() + ".json")).write_text(m.model_dump_json(indent=2))
            frames = [
                r.frame(m, j / (n if name != "Attack" else n - 1)) for j in range(n)
            ]
            pack(frames, n).save(folder / (prefix + "-" + name.lower() + ".png"))


if __name__ == "__main__":
    main()
