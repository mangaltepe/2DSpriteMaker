"""Optional artist inspection render. No Blender dependency in the web process."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from .assets import glb
from .spec import DNA


def render_preview(dna, destination, timeout=90):
    executable = shutil.which(os.environ.get("BLENDER_BIN", "blender"))
    if not executable:
        raise RuntimeError("Install Blender 4.x or set BLENDER_BIN to its executable.")
    script = Path(__file__).with_name("blender_scene.py")
    with tempfile.TemporaryDirectory(prefix="sprite-volume-") as tmp:
        work = Path(tmp)
        (work / "model.glb").write_bytes(glb(dna))
        proc = subprocess.Popen(
            [
                executable,
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "2",
                "--python-exit-code",
                "3",
                "--python",
                str(script),
            ],
            cwd=work,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            if proc.wait(timeout=timeout) or not (work / "preview.png").is_file():
                raise RuntimeError("Blender could not render the model")
            shutil.copyfile(work / "preview.png", destination)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dna", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    render_preview(DNA.model_validate_json(args.dna.read_bytes()), args.output)
