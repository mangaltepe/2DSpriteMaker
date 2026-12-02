import io
import json
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from studio import app as server
from studio.designs import character, motion
from studio.geometry import Character, Motion, Renderer
from studio.pixels import uri, align_sequence
from studio.engines import Generative
from studio.providers import OpenAI, ProviderError
from studio.exporting import animated_gif, bundle


class Rendering(unittest.TestCase):
    def test_master_and_sequence(self):
        for i in range(3):
            c = character(i)
            source = c.model_dump_json()
            r = Renderer(c)
            for name, n in [("Idle", 6), ("Walk", 11), ("Attack", 9)]:
                m = motion(name)
                frames = [r.frame(m, t / n) for t in range(n)]
                self.assertEqual(len(frames), n)
                self.assertGreater(len({f.tobytes() for f in frames}), 1)
                self.assertEqual(frames[2].tobytes(), r.frame(m, 2 / n).tobytes())
                for f in frames:
                    self.assertEqual(f.size, (48, 48))
                    self.assertEqual(f.getpixel((0, 0))[3], 0)
                    self.assertTrue(f.getbbox())
            self.assertEqual(source, c.model_dump_json())

    def test_hierarchy(self):
        c = Character(
            version=1,
            name="Test",
            canvas=[32, 32],
            palette={"a": "#abcdef"},
            bones=[
                dict(id="root", position=[10, 10], rotation=90, geometry=[]),
                dict(
                    id="joint",
                    parent="root",
                    position=[5, 0],
                    geometry=[dict(type="pixel", points=[[0, 0]])],
                ),
            ],
        )
        self.assertEqual(Renderer(c).frame().getbbox(), (9, 15, 10, 16))

    def test_two_bone_reach(self):
        c = Character(
            version=1,
            name="Arm",
            canvas=(32, 32),
            palette={"a": "#ffffff"},
            bones=[
                dict(id="arm", position=[8, 8], geometry=[]),
                dict(id="forearm", parent="arm", position=[5, 0], geometry=[]),
                dict(
                    id="hand",
                    parent="forearm",
                    position=[5, 0],
                    geometry=[dict(type="pixel", points=[[0, 0]])],
                ),
            ],
        )
        m = Motion(
            name="reach",
            tracks={},
            reaches=[
                dict(
                    upper="arm",
                    lower="forearm",
                    tip="hand",
                    targets=[dict(t=0, dx=13, dy=13)],
                )
            ],
        )
        x, y, _, _ = Renderer(c).frame(m).getbbox()
        self.assertLessEqual(abs(x - 13) + abs(y - 13), 1)

    def test_reject_bad_inputs(self):
        for update in [
            dict(parent="missing"),
            dict(geometry=[dict(type="eval", points=[[1, 2]])]),
            dict(geometry=[dict(type="polygon", points=[[1, 0]])]),
            dict(geometry=[dict(type="rectangle", points=[[2, 2], [1, 0]])]),
        ]:
            doc = character(0).model_dump()
            doc["bones"][0].update(update)
            with self.assertRaises(ValidationError):
                Character.model_validate(doc)
        with self.assertRaises(ValueError):
            Renderer(character(0)).frame(
                Motion(name="bad", tracks={"ghost": [{"t": 0}]})
            )

    def test_ground_and_palette(self):
        ims = [Image.new("RGBA", (16, 16)) for _ in range(3)]
        for i, im in enumerate(ims):
            im.paste("#dadebc", (4, 4 + i, 10, 10 + i))
        frames = align_sequence(ims, True, 8)
        self.assertEqual(len({f.getbbox() for f in frames}), 1)

    def test_gif_keeps_repeated_exposures(self):
        im = Renderer(character(0)).frame()
        gif = Image.open(io.BytesIO(animated_gif([im] * 11, 12, False)))
        self.assertEqual(gif.n_frames, 11)
        self.assertNotIn("loop", gif.info)
        for i in range(11):
            gif.seek(i)
            self.assertEqual(gif.convert("RGBA").tobytes(), im.tobytes())

    def test_sheets_match_metadata(self):
        c = character(0)
        r = Renderer(c)
        frames = [r.frame(motion("Walk"), i / 11) for i in range(11)]
        a = dict(
            name="Walk",
            frames=list(map(uri, frames)),
            fps=12,
            loop=True,
            direction="Front",
            motion=motion("Walk").model_dump(),
        )
        for target in ["Unity", "Godot", "Sprite pack"]:
            with zipfile.ZipFile(
                io.BytesIO(
                    bundle(a, {"source": c.model_dump()}, columns=4, target=target)
                )
            ) as z:
                meta = json.loads(z.read("animation.json"))
                sheet = Image.open(io.BytesIO(z.read("sheet.png")))
                self.assertEqual(len(meta["frames"]), 11)
                for i, rect in enumerate(meta["frames"]):
                    x, y = rect["x"], rect["y"]
                    self.assertEqual(
                        sheet.crop((x, y, x + 48, y + 48)).tobytes(),
                        frames[i].tobytes(),
                    )
                self.assertEqual(
                    len([n for n in z.namelist() if n.startswith("frames/")]), 11
                )
                self.assertIn("source/character.json", z.namelist())
                self.assertEqual(
                    Image.open(io.BytesIO(z.read("preview.gif"))).info["loop"], 0
                )
                if target == "Godot":
                    self.assertIn("animation.tres", z.namelist())
                if target == "Unity":
                    self.assertIn("Editor/SpriteMakerImport.cs", z.namelist())


class Providers(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_response(self):
        p = OpenAI("fake", 1)
        p.request = AsyncMock(
            return_value={"choices": [{"message": {"content": "oops"}}]}
        )
        with self.assertRaises(ProviderError):
            await p.structured("test")

    async def test_failure_and_budget(self):
        p = OpenAI("fake", 1)

        class Denial:
            is_success = False
            status_code = 403

        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=Denial())):
            with self.assertRaisesRegex(ProviderError, "403"):
                await p.structured("test")
            with self.assertRaisesRegex(ProviderError, "budget"):
                await p.structured("test")

    async def test_conditioning(self):
        p = AsyncMock()
        p.image.return_value = Renderer(character(0)).frame()
        s = dict(
            size=[48, 48],
            direction="Side",
            iterations=0,
            intensity=1,
            count=3,
            preset="Idle",
        )
        guide = uri(p.image.return_value)
        frames, _, _ = await Generative().animate(p, {"views": [guide] * 4}, "Leap", s)
        self.assertEqual(len(frames), 3)
        for args in p.image.await_args_list:
            self.assertEqual(args.args[1], [guide])


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = server.DB
        server.DB = Path(tmp.name) / "test.db"
        self.addCleanup(setattr, server, "DB", old)
        with server.db() as c:
            c.execute(
                "create table projects(id text primary key,owner text,updated real,doc text)"
            )
        self.client = self.enterContext(TestClient(server.app))
        self.pid = self.client.get("/api/home").json()["projects"][0][0]
        self.base = "/api/projects/" + self.pid

    def post(self, path, body):
        return self.client.post(path, json=body, headers={"X-Studio": "1"})

    def wait(self, jid):
        for _ in range(120):
            j = self.client.get("/api/jobs/" + jid).json()
            if j["status"] != "running":
                return j["status"]
            time.sleep(0.015)
        self.fail("job timed out")

    def test_cancelled_design(self):
        before = self.client.get(self.base).json()
        jid = self.post(
            self.base + "/jobs", dict(action="design", brief="guardian")
        ).json()["id"]
        self.post("/api/jobs/" + jid + "/cancel", {})
        self.assertEqual(self.wait(jid), "cancelled")
        self.assertEqual(self.client.get(self.base).json(), before)

    def test_generation_engines(self):
        for engine in ("Rig engine", "Image engine", "Volumetric engine"):
            jid = self.post(
                self.base + "/jobs",
                dict(action="design", engine=engine, brief="Forest"),
            ).json()["id"]
            self.assertEqual(self.wait(jid), "done")
            p = self.post(self.base + "/lock", {"index": 1}).json()
            self.assertEqual(len(p["concepts"]), 5)
            jid = self.post(
                self.base + "/jobs",
                dict(action="animate", brief="Sprint", count=11, preset="Run"),
            ).json()["id"]
            self.assertEqual(self.wait(jid), "done")
            q = self.client.get(self.base).json()
            self.assertEqual(q["master"], p["master"])
            self.assertEqual(len(q["animations"][-1]["frames"]), 11)
            idx = len(q["animations"]) - 1
            self.assertEqual(
                self.client.get(self.base + "/export/" + str(idx)).status_code, 200
            )
            self.assertEqual(
                len(
                    self.post(self.base + "/frames/" + str(idx), {"frame": 2}).json()[
                        "animations"
                    ][idx]["frames"]
                ),
                10,
            )

    def test_volume_cancel_edit_and_export(self):
        initial = self.client.get(self.base).json()

        def start(**options):
            return self.post(
                self.base + "/jobs",
                dict(brief="knight", engine="Volumetric engine", **options),
            ).json()["id"]

        jid = start(action="design")
        self.post("/api/jobs/" + jid + "/cancel", {})
        self.assertEqual(self.wait(jid), "cancelled")
        self.assertEqual(self.client.get(self.base).json(), initial)
        self.assertEqual(self.wait(start(action="design")), "done")
        master = self.post(self.base + "/lock", {"index": 0}).json()["master"]
        original = master["dna"]
        draft = original | {"hidden": ["equipment"]}
        edited = self.post(self.base + "/volume", {"index": 0, "dna": draft}).json()
        self.assertEqual(edited["master"]["dna"], original)
        self.assertEqual(edited["concepts"][0]["dna"]["hidden"], ["equipment"])
        self.assertEqual(
            self.wait(start(action="animate", camera_yaw=61, count=7)), "done"
        )
        with zipfile.ZipFile(
            io.BytesIO(self.client.get(self.base + "/export/0?modular=true").content)
        ) as z:
            self.assertEqual(json.loads(z.read("source/character-dna.json")), original)
            meta = json.loads(z.read("animation.json"))
            self.assertEqual((meta["frame_count"], meta["camera_yaw"]), (7, 61))
            self.assertEqual(z.read("model/character.glb")[:4], b"glTF")
            self.assertIn("layers/turnaround-armor.png", z.namelist())
        self.assertEqual(
            self.wait(start(action="resample", provider="OpenAI", count=32)), "done"
        )
        updated = self.client.get(self.base).json()
        self.assertEqual(len(updated["animations"][1]["frames"]), 32)
        self.assertEqual(
            updated["animations"][0]["motion"], updated["animations"][1]["motion"]
        )
        self.assertEqual(updated["last_job"]["requests"], 0)
        self.assertEqual(self.wait(start(action="regenerate", index=2)), "done")

    def test_privacy(self):
        self.assertEqual(
            self.client.post("/api/key", json={"key": "secret"}).status_code, 403
        )
        with TestClient(server.app) as other:
            self.assertEqual(other.get(self.base).status_code, 404)
        self.assertEqual(
            self.post(
                self.base + "/jobs",
                dict(action="design", provider="OpenAI", brief="forest"),
            ).status_code,
            400,
        )
