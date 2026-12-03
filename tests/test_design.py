import io
import threading
import zipfile
import asyncio
from PIL import Image
import json
import struct
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import numpy as np
from pydantic import TypeAdapter, ValidationError
from fastapi.testclient import TestClient
from studio import app as server
from studio.pixels import uri, decode
from studio.providers import Mock
from studio.volume.spec import read_dna, fixture, Intent
from studio.volume.assets import glb
from studio.volume.engine import design_sheet
from studio.volume.render import PixelBackend, fragments
from studio.volume.motion.presets import make_plan
from studio.volume.art.plan import Art, direct
from studio.volume.art.render import composite
from studio.volume.design.geometry import Solid, tessellate, texture_shade
from studio.volume.design.spec import DesignDNA, Component, Pigment
from studio.volume.design.atelier import (
    STYLE_CUTS,
    construct,
    local_draft,
    local_layers,
)
from studio.volume.design import workflow as w


def fixture5(i=0):
    return construct(local_draft(i, 96, "Cinematic"), 45, "Cinematic")


class DesignTests(unittest.TestCase):
    def test_design_styles_change_geometry_and_accept_a_custom_cut(self):
        draft = local_draft(1, 96, "Cinematic")
        hems = []
        cuffs = []
        for profile in STYLE_CUTS:
            d = construct(draft, 45, profile)
            skirt = next(
                c for c in local_layers(d, 1, "wardrobe") if c.id == "outer-skirt"
            )
            sleeve = next(c for c in d.components if c.id == "Lsleeve")
            hems.append(skirt.geometry.rings[0][1])
            cuffs.append(sleeve.geometry.rings[0][1])
        self.assertEqual(len(set(hems)), 6)
        self.assertEqual(len(set(cuffs)), 6)
        chosen = STYLE_CUTS["Dark fantasy"].model_copy(update={"fasteners": 2})
        draft.blueprint.cut = chosen
        d = construct(draft, 45, "Retro")
        self.assertEqual(d.blueprint.cut, chosen)
        clasps = [c for c in local_layers(d, 1, "surface") if c.id.startswith("clasp-")]
        self.assertEqual(len(clasps), 2)

    def test_solids_validation_and_budgets(self):
        parse = TypeAdapter(Solid).validate_python
        profile = [(-4, -3), (4, -3), (4, 3), (-4, 3)]
        valid = [
            dict(op="loft", rings=[(0, 2, 3, 0, 0, 0), (4, 3, 2, 1, 0, 20)]),
            dict(op="extrude", profile=profile, depth=3, bevel=0.2),
            dict(
                op="bezier",
                path=[(0, 0, 0), (3, 0, 0), (4, 6, 0), (2, 8, 3)],
                radii=(2, 0.2),
            ),
            dict(op="revolve", sections=[(0, 4), (3, 2), (5, 3)], wall=1),
            dict(
                op="mesh", vertices=[(0, 0, 0), (2, 0, 0), (0, 2, 0)], faces=[(0, 1, 2)]
            ),
        ]
        for solid in valid:
            v, f = tessellate(parse(solid))
            self.assertTrue(np.isfinite(v).all())
            self.assertLess(f.max(), len(v))
        composed = parse(
            dict(
                op="compose",
                pieces=[
                    dict(
                        shape=valid[-1],
                        mirror="x",
                        subdivide=True,
                        count=2,
                        step=(0, 0, 4),
                    )
                ],
            )
        )
        v, f = tessellate(composed)
        self.assertEqual(len(f), 16)
        self.assertEqual(v[:, 2].max(), 4)
        for invalid in [
            valid[-1] | {"faces": [(0, 1, 3)]},
            valid[-1] | {"faces": [(0, 1, 1)]},
            valid[1] | {"profile": [(0, 0), (1, 1), (0, 1), (1, 0)]},
            valid[0] | {"rings": valid[0]["rings"][::-1]},
            valid[2] | {"path": [(1, 1, 1)] * 4},
            valid[3] | {"wall": 3},
            dict(op="python", source="pass"),
        ]:
            with self.subTest(invalid=invalid["op"]), self.assertRaises(ValueError):
                tessellate(parse(invalid))
        with (
            patch.dict(os.environ, SPRITE_DESIGN_TRIANGLES="2"),
            self.assertRaises(ValueError),
        ):
            fixture5()
        with self.assertRaisesRegex(ValueError, "coverage"):
            fragments(
                np.array([[0, 0, 1], [255, 0, 1], [0, 255, 1]], float),
                np.array([[0, 1, 2]]),
                256,
                256,
                100,
            )

    def test_static_original_model_without_scaffold_and_export(self):
        data = fixture5().model_dump() | dict(
            rig_type="static",
            roles={},
            sockets={},
            joints=[
                dict(id="hub", offset=(0, 70, 0), rotate=(0, 15, 0)),
                dict(id="rim", parent="hub", offset=(15, 20, 0)),
            ],
            components=[
                dict(
                    id="weather_vane",
                    material="brass",
                    layer="equipment",
                    attachment="rim",
                    geometry=dict(
                        op="revolve", sections=[(0, 8), (9, 17), (20, 3)], wall=1
                    ),
                )
            ],
        )
        dna = read_dna(data)
        self.assertIsInstance(dna, DesignDNA)
        self.assertEqual(read_dna(fixture(0).model_dump()), fixture(0))
        sheets = design_sheet(dna, (64, 64))
        self.assertTrue(all(decode(v).getbbox() for v in sheets["views"]))
        payload = glb(dna)
        n = struct.unpack_from("<I", payload, 12)[0]
        doc = json.loads(payload[20 : 20 + n])
        self.assertIn("weather_vane", {mesh["name"] for mesh in doc["meshes"]})
        with self.assertRaisesRegex(ValueError, "static"):
            PixelBackend(dna).frame(Intent(action="Walk"), 0.5, (64, 64), 0)
        for upd in [
            dict(joints=[dict(id="x", parent="x", offset=(0, 0, 0))]),
            dict(components=[data["components"][0] | {"parent": "missing"}]),
            dict(roles={"Rhand": "palm"}),
        ]:
            with self.assertRaises(ValidationError):
                read_dna(data | upd)

    def test_generated_rig_driver_skin_and_surface_anchor(self):
        d = fixture5()
        parent = d.components[0]
        child = Component(
            id="inlay",
            layer="ornament",
            parent=parent.id,
            anchor=dict(face=2, weights=(0.2, 0.5, 0.3)),
            material="enamel",
            geometry=dict(op="extrude", profile=[(-2, -2), (2, -2), (0, 3)], depth=1),
        )
        merged = w.apply_patch(d, w.Patch(upsert=[child]))
        skin = Component.model_validate(
            merged.components[0].model_dump()
            | dict(skin=dict(joint="chest", axis="y", start=10, end=40))
        )
        merged = w.apply_patch(merged, w.Patch(upsert=[skin]))
        r = PixelBackend(merged)
        self.assertEqual(len(r.anchors), 1)
        self.assertEqual(len(r.skin_bands), 1)
        idx, target, local, normal, weight = r.skin_bands[0]
        self.assertEqual(target, "chest")
        self.assertEqual((weight.min(), weight.max()), (0, 1))
        source = merged.model_dump_json()
        plan = direct(make_plan("Walk", merged), Art())
        parts = {}
        im = r.frame(plan, 0.35, (96, 96), 38, layer_maps=parts)
        self.assertEqual(im.tobytes(), composite(parts).tobytes())
        poses = [r.scene.sample(t).world for t in (0, 0.35)]
        rel = [np.linalg.solve(p["spine"], p["west-wing"]) for p in poses]
        self.assertGreater(abs(rel[0] - rel[1]).max(), 0.01)
        self.assertEqual(source, merged.model_dump_json())
        self.assertEqual(
            im.tobytes(), PixelBackend(merged).frame(plan, 0.35, (96, 96), 38).tobytes()
        )

    def test_texture_and_native_detail(self):
        d = fixture5()
        p = Pigment(
            color="#cab790",
            pattern={"tile": ["10", "01"], "pitch": 3, "minimum_pixels": 64},
        )
        local = np.array([[0.0, 0, 0], [3, 0, 0], [0, 3, 0], [3, 3, 0]])

        def shade(size):
            return texture_shade(
                {"a": p}, ["a"], np.zeros(4, int), local, np.ones(4, int), 5, size, 0
            )

        np.testing.assert_array_equal(shade(128), [2, 1, 1, 2])
        np.testing.assert_array_equal(shade(32), [1, 1, 1, 1])
        one = d.components[-1]
        revised = w.apply_patch(
            d, w.Patch(upsert=[one.model_copy(update={"minimum_pixels": 128})])
        )
        for size in (48, 128):
            review = design_sheet(revised, (size, size))["pixel_review"]
            self.assertEqual(
                any(row[one.id] for row in review["visible_pixels"]), size >= 128
            )


class DirectorTests(unittest.IsolatedAsyncioTestCase):
    async def test_five_one_call_original_geometry_and_reference(self):
        ds = [local_draft(i, 64, "Retro").model_dump(mode="json") for i in range(5)]
        ds[0]["scaffold"] = False
        ds[0]["silhouette"] = [
            dict(
                id="invented",
                attachment="spine",
                layer="armor",
                material="enamel",
                geometry=dict(op="revolve", sections=[(0, 5), (18, 15), (30, 4)]),
            )
        ]
        provider = AsyncMock()
        provider.structured.return_value = {"concepts": ds}
        ref = uri(Image.new("RGBA", (16, 16), "green"))
        result = await w.concepts(provider, "musicians", [ref], (96, 96), "Cinematic")
        self.assertEqual(provider.structured.await_count, 1)
        self.assertEqual(provider.structured.await_args.args[1], [ref])
        self.assertEqual(
            [c["id"] for c in result[0]["dna"]["components"]], ["invented"]
        )
        self.assertEqual(result[0]["stage"], 0)
        self.assertEqual(result[0]["size"], [64, 64])
        self.assertEqual(result[0]["dna"]["blueprint"]["target"], 96)
        self.assertEqual(len({row["views"][1] for row in result}), 5)

    async def test_retry_targets_history_and_immutable_layers(self):
        concept = (await w.concepts(Mock(), "reed", [], (64, 64), "Cinematic"))[0]
        orig = concept["dna"]
        piece = orig["components"][0]
        provider = AsyncMock()
        provider.calls = 0
        provider.limit = 12
        patch = dict(upsert=[piece | {"material": "brass"}])
        provider.structured.side_effect = [
            {"upsert": [piece | {"material": "missing"}]},
            patch,
        ]
        changed = await w.advance(
            provider, concept, "reed", [], piece["id"], "make it bronze", 1
        )
        self.assertEqual(provider.structured.await_count, 2)
        self.assertIn("failed validation", provider.structured.await_args.args[0])
        self.assertEqual(changed["dna"]["components"][1:], orig["components"][1:])
        self.assertEqual(changed["stage"], 0)
        self.assertEqual(w.restore(changed, -1)["dna"], orig)
        d = DesignDNA.model_validate(changed["dna"])
        locked = [
            v.model_copy(update={"locked": True}) if v.id == "jaw" else v
            for v in d.components
        ]
        d = DesignDNA.model_validate(d.model_dump() | {"components": locked})
        for bad in [
            w.Patch(remove=["jaw"]),
            w.Patch(remove=["hairline"]),
            w.Patch(materials={"skin": Pigment(color="#010203")}),
        ]:
            with self.assertRaises(ValueError):
                w.apply_patch(d, bad)
        self.assertEqual(changed["history"][-1]["changed"], [piece["id"]])
        features = w.local_patch(d, 2, "features")
        preserved = w.apply_patch(d, features)
        self.assertEqual(
            [v for v in preserved.components if v.parent == "jaw"],
            [v for v in d.components if v.parent == "jaw"],
        )


class CheckpointAPI(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "DB", Path(temp) / "studio.db"))
        with server.db() as db:
            db.execute(
                "create table projects(id text primary key,owner text,updated real,doc text)"
            )
        self.client = self.enterContext(TestClient(server.app))
        self.base = (
            "/api/projects/" + self.client.get("/api/home").json()["projects"][0][0]
        )

    def post(self, route, body):
        return self.client.post(self.base + route, json=body, headers={"X-Studio": "1"})

    def job(self, **opts):
        request = self.post(
            "/jobs",
            dict(engine="Volumetric engine", brief="moth", size=[64, 64]) | opts,
        )
        self.assertEqual(request.status_code, 200, request.text)
        jid = request.json()["id"]
        for _ in range(600):
            response = self.client.get("/api/jobs/" + jid).json()
            if response["status"] != "running":
                return response
            time.sleep(0.015)
        self.fail("Job timed out")

    def test_resume_preserves_other_concepts_and_locked_master(self):
        self.assertEqual(
            self.job(action="design", generative_design=True)["status"], "done"
        )
        first = self.client.get(self.base).json()["concepts"]
        self.post("/lock", {"index": 1}).raise_for_status()
        original = w.advance

        async def failure(p, c, *args):
            if c["stage"] == 1:
                raise ValueError("bad garment")
            return await original(p, c, *args)

        with patch.object(w, "advance", failure):
            self.assertEqual(
                self.job(action="complete", index=0, revision=first[0]["revision"])[
                    "status"
                ],
                "failed",
            )
        proj = self.client.get(self.base).json()
        self.assertEqual(proj["concepts"][0]["stage"], 1)
        self.assertEqual(proj["concepts"][1:], first[1:])
        self.assertEqual(proj["master"]["dna"], first[1]["dna"])
        self.assertEqual(
            self.post(
                "/design-edit",
                dict(index=0, revision=first[0]["revision"], action="undo"),
            ).status_code,
            409,
        )
        now = proj["concepts"][0]
        self.assertEqual(
            self.job(action="advance", index=0, revision=now["revision"])["status"],
            "done",
        )
        now = self.client.get(self.base).json()["concepts"][0]
        self.assertEqual(set(now["checkpoints"]), {"0", "1", "2"})
        response = self.post(
            "/design-edit",
            dict(
                index=0,
                revision=now["revision"],
                action="visibility",
                component_id="jaw",
            ),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(
            next(
                c
                for c in response.json()["concepts"][0]["dna"]["components"]
                if c["id"] == "jaw"
            )["visible"]
        )
        self.assertEqual(
            self.job(action="design", index=0, generative_design=True)["status"], "done"
        )
        updated = self.client.get(self.base).json()
        self.assertEqual(updated["concepts"][1:], first[1:])
        self.assertNotEqual(updated["concepts"][0]["views"], first[0]["views"])

    def test_restore_native_snapshot_and_character_archive(self):
        self.assertEqual(
            self.job(action="design", generative_design=True, size=[128, 128])[
                "status"
            ],
            "done",
        )
        initial = self.client.get(self.base).json()["concepts"][0]
        self.assertEqual(initial["size"], [64, 64])
        self.job(action="advance", index=0, revision=initial["revision"])
        c = self.client.get(self.base).json()["concepts"][0]
        self.assertEqual(c["size"], [128, 128])
        restored = self.post(
            "/design-edit",
            dict(index=0, action="checkpoint", checkpoint=0, revision=c["revision"]),
        ).json()["concepts"][0]
        self.assertEqual(restored["views"], initial["views"])
        self.assertEqual(restored["dna"], initial["dna"])
        advanced_again = self.post(
            "/design-edit",
            dict(
                index=0,
                action="checkpoint",
                checkpoint=1,
                revision=restored["revision"],
            ),
        ).json()["concepts"][0]
        self.assertEqual(advanced_again["checkpoints"], c["checkpoints"])
        self.post(
            "/design-edit",
            dict(index=0, action="undo", revision=advanced_again["revision"]),
        ).raise_for_status()
        restored = self.client.get(self.base).json()["concepts"][0]
        recovered = self.post(
            "/design-edit", dict(index=0, action="undo", revision=restored["revision"])
        ).json()["concepts"][0]
        self.assertEqual(recovered["views"], c["views"])
        route = self.base + "/design/0/export"
        with TestClient(server.app) as guest:
            self.assertEqual(guest.get(route).status_code, 404)
        with zipfile.ZipFile(io.BytesIO(self.client.get(route).content)) as archive:
            self.assertEqual(
                json.loads(archive.read("source/character-dna.json")), c["dna"]
            )
            self.assertEqual(
                Image.open(io.BytesIO(archive.read("views/front.png"))).tobytes(),
                decode(c["views"][0]).tobytes(),
            )
            self.assertEqual(archive.read("model/character.glb")[:4], b"glTF")
        self.post(
            "/design-edit",
            dict(
                index=0,
                action="lock",
                component_id="jaw",
                revision=recovered["revision"],
            ),
        ).raise_for_status()
        blocked = self.post(
            "/jobs",
            dict(
                engine="Volumetric engine", action="design", index=0, brief="new moth"
            ),
        )
        self.assertEqual(blocked.status_code, 409, blocked.text)

    def test_cancel_between_stages(self):
        self.job(action="design", generative_design=True)
        original = self.client.get(self.base).json()["concepts"][0]
        reached = threading.Event()
        advance = w.advance

        async def hold(provider, concept, *args):
            if concept["stage"] == 1:
                reached.set()
                await asyncio.Event().wait()
            return await advance(provider, concept, *args)

        with patch.object(w, "advance", hold):
            request = self.post(
                "/jobs",
                dict(
                    action="complete",
                    engine="Volumetric engine",
                    brief="moth",
                    index=0,
                    revision=original["revision"],
                ),
            )
            request.raise_for_status()
            self.assertTrue(reached.wait(4))
            url = "/api/jobs/" + request.json()["id"]
            self.client.post(
                url + "/cancel", json={}, headers={"X-Studio": "1"}
            ).raise_for_status()
            for _ in range(120):
                status = self.client.get(url).json()["status"]
                if status != "running":
                    break
                time.sleep(0.01)
            self.assertEqual(status, "cancelled")
        saved = self.client.get(self.base).json()["concepts"][0]
        self.assertEqual(saved["stage"], 1)
        self.assertEqual(saved["history"][0]["dna"], original["dna"])
        self.assertEqual(
            self.job(action="advance", index=0, revision=saved["revision"])["status"],
            "done",
        )
