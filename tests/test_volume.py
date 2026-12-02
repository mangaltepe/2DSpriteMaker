import asyncio
import threading
import unittest
from unittest.mock import AsyncMock
import numpy as np
from PIL import Image
from pydantic import ValidationError
from studio.volume.engine import Volumetric, design_sheet, local_dna
from studio.volume.render import PixelBackend, project, fragments
from studio.volume.rig import matrices
from studio.volume.spec import DNA, Intent, fixture


class VolumeTests(unittest.TestCase):
    def test_schema_and_seed(self):
        data = fixture(1).model_dump()
        for invalid in [
            {"breadth": 3},
            {"script": "import os"},
            {"colors": {"skin": "red"}},
            {"hidden": ["joints"]},
        ]:
            with self.assertRaises(ValidationError):
                DNA.model_validate(data | invalid)
        with self.assertRaises(ValidationError):
            Intent(
                action="Walk",
                tracks={
                    "head": [
                        {"t": 1, "rotation": [0, 0, 0]},
                        {"t": 0, "rotation": [0, 0, 0]},
                    ]
                },
            )
        a = local_dna(1, "knight", "Retro")
        b = local_dna(1, "knight", "Retro")
        self.assertEqual(design_sheet(a, (48, 48)), design_sheet(b, (48, 48)))

    def test_depth_and_projection(self):
        original = np.array([[1.0, 2.0, 3.0]])
        front, _ = project(original, (96, 96), 0)
        side, _ = project(original, (96, 96), 90)
        self.assertGreater(front[0, 0], 48)
        self.assertLess(side[0, 0], 48)
        tri = np.array([[1.0, 1.0, 0.0], [8.0, 1.0, 0.0], [1.0, 8.0, 0.0]])
        pts = np.vstack([tri, tri + [0, 0, 4]])
        for faceorder, idx in [
            ([[0, 1, 2], [3, 4, 5]], 1),
            ([[3, 4, 5], [0, 1, 2]], 0),
        ]:
            pixels, faces, depth, _ = fragments(pts, np.array(faceorder), 10, 10)
            self.assertGreater(len(pixels), 10)
            self.assertTrue(np.all(faces == idx))
            self.assertTrue(np.all(depth == 4))

    def test_rig_and_layer_attachment(self):
        r = PixelBackend(fixture(0))
        pose = Intent(action="Attack")
        w = matrices(r.model.rig, pose, 0.4)
        for joint, (parent, offset) in r.model.rig.items():
            if parent:
                np.testing.assert_allclose(
                    w[joint][:3, 3], (w[parent] @ [*offset, 1])[:3]
                )
        layers = {}
        image = r.frame(pose, 0.4, (96, 96), -47, layer_maps=layers)
        merged = Image.new("RGBA", image.size)
        for layer in layers.values():
            merged.alpha_composite(layer)
        self.assertEqual(merged.tobytes(), image.tobytes())
        self.assertTrue(layers["equipment"].getbbox())
        self.assertNotEqual(
            r.frame(pose, 0.8, (96, 96), -47).tobytes(), image.tobytes()
        )

    def test_palette_grid_and_retiming(self):
        d = fixture(2)
        r = PixelBackend(d)
        pose = Intent(
            action="Walk",
            tracks={
                "head": [
                    {"t": 0, "rotation": [0, -20, 0]},
                    {"t": 1, "rotation": [0, 20, 0]},
                ]
            },
        )
        allowed = set(map(tuple, r.ramps.reshape(-1, 3)))
        for size in (32, 48, 64, 96, 128):
            im = r.frame(pose, 0.5, (size, size), 32)
            self.assertEqual(im.size, (size, size))
            self.assertEqual(set(np.unique(np.asarray(im)[:, :, 3])), {0, 255})
            self.assertTrue(
                all(c[:3] in allowed for _, c in im.getcolors(size**2) if c[3])
            )
        self.assertEqual(
            r.frame(pose, 4 / 8, (64, 64), 0).tobytes(),
            r.frame(pose, 16 / 32, (64, 64), 0).tobytes(),
        )


class VolumeProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_planner_request_and_targeted_review(self):
        p = AsyncMock()
        d = fixture(1)
        p.structured.side_effect = [
            d.model_dump(mode="json"),
            {
                "observation": "Raise contrast",
                "patch": {"colors": {"cloth": "#334566"}},
            },
        ]
        e = Volumetric()
        master = await e.design(
            p, 0, "wizard", [], dict(size=(64, 64), iterations=1), []
        )
        self.assertEqual(master["dna"]["seed"], d.seed)
        self.assertEqual(master["dna"]["colors"]["cloth"], "#334566")
        for count in (8, 32):
            p.structured.reset_mock()
            p.structured.side_effect = [{"action": "Walk"}]
            frames, m, _ = await e.animate(
                p,
                master,
                "walk",
                dict(
                    count=count,
                    preset="Walk",
                    loop=True,
                    intensity=1,
                    direction="Side",
                    iterations=0,
                    size=(48, 48),
                ),
            )
            self.assertEqual(len(frames), count)
            p.structured.assert_awaited_once()
            self.assertEqual(m["action"], "Walk")
        p.image.assert_not_called()

    async def test_cancel_between_frames(self):
        started = threading.Event()
        release = threading.Event()
        rendered = []

        class PausedBackend:
            def __init__(self, dna):
                pass

            def frame(self, *args):
                rendered.append(1)
                started.set()
                release.wait(timeout=3)
                return Image.new("RGBA", (48, 48))

        from studio.providers import Mock

        e = Volumetric(PausedBackend)
        task = asyncio.create_task(
            e.animate(
                Mock(),
                {"dna": fixture(0).model_dump()},
                "Walk",
                dict(
                    count=32,
                    preset="Walk",
                    loop=True,
                    intensity=1,
                    direction="Front",
                    iterations=0,
                    size=(48, 48),
                ),
            )
        )
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        finally:
            release.set()
        self.assertEqual(len(rendered), 1)

    async def test_bad_dna_fails(self):
        p = AsyncMock()
        p.structured.return_value = {"version": "bad"}
        with self.assertRaises(ValidationError):
            await Volumetric().design(
                p, 0, "rogue", [], dict(size=(64, 64), iterations=0), []
            )
