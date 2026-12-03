"""Portable, rigid-rigged mesh scene and editable visible layer plates."""

import json
import struct
import numpy as np
from .model import Model
from .render import pigments, PixelBackend, VIEWS
from .rig import matrices, rest_matrices
from .spec import read_dna, Intent
from ..pixels import pack, png


def glb(d):
    model = Model(d)
    binary = bytearray()
    doc = dict(
        asset={"version": "2.0", "generator": "2D Sprite Maker"},
        scene=0,
        scenes=[{"nodes": [0]}],
        nodes=[],
        meshes=[],
        bufferViews=[],
        accessors=[],
        materials=[],
    )
    colors = pigments(d)
    for name, default in colors.items():
        color = np.array(list(bytes.fromhex(d.colors.get(name, default)[1:]))) / 255
        linear = np.where(
            color < 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4
        ).tolist()
        material = dict(
            name=name,
            doubleSided=True,
            pbrMetallicRoughness=dict(
                baseColorFactor=linear + [1],
                metallicFactor=0.8 if name in ("steel", "gold") else 0,
                roughnessFactor=0.3 if name in ("steel", "crystal") else 0.8,
            ),
        )
        finish = d.finishes.get(name)
        if finish:
            material["pbrMetallicRoughness"]["roughnessFactor"] = finish.roughness
        emission = finish.emission if finish else float(name == "crystal")
        if emission:
            material["emissiveFactor"] = [v * emission for v in linear]
        doc["materials"].append(material)

    def accessor(values, kind):
        index = kind == "SCALAR"
        values = np.asarray(values, dtype="<u2" if index else "<f4")
        binary.extend(b"\0" * (-len(binary) % 4))
        start = len(binary)
        binary.extend(values.tobytes())
        view = len(doc["bufferViews"])
        doc["bufferViews"].append(
            dict(
                buffer=0,
                byteOffset=start,
                byteLength=values.nbytes,
                target=34963 if index else 34962,
            )
        )
        data = dict(
            bufferView=view,
            componentType=5123 if index else 5126,
            count=len(values),
            type=kind,
        )
        if not index:
            data.update(
                min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist()
            )
        doc["accessors"].append(data)
        return len(doc["accessors"]) - 1

    world = (
        rest_matrices(model.rig)
        if getattr(d, "rig_type", None) == "static"
        else matrices(model.rig, Intent(action="Idle"), 0)
    )
    if d.version == "character-dna/2":
        d.extend_pose(world, model.rig)
    doc["nodes"].append(dict(name=d.name, scale=[1, d.height, 1], children=[1]))
    ids = {}
    for name, (parent, _) in model.rig.items():
        local = (
            np.linalg.solve(world[parent], world[name])
            if parent
            else world[name].copy()
        )
        local[:3, 3] /= 100
        ids[name] = len(doc["nodes"])
        if parent:
            doc["nodes"][ids[parent]]["children"].append(ids[name])
        doc["nodes"].append(
            dict(name=name, matrix=local.T.flatten().tolist(), children=[])
        )
    for mesh in model.meshes:
        if mesh.layer in d.hidden:
            continue
        positions = accessor(mesh.vertices / 100, "VEC3")
        indices = accessor(mesh.faces.flatten(), "SCALAR")
        name = mesh.component or f"{mesh.joint}.{mesh.layer}.{len(doc['meshes'])}"
        doc["nodes"][ids[mesh.joint]]["children"].append(len(doc["nodes"]))
        doc["nodes"].append(
            dict(
                name=name,
                mesh=len(doc["meshes"]),
                extras={"semantic_layer": mesh.layer},
            )
        )
        doc["meshes"].append(
            dict(
                name=name,
                primitives=[
                    dict(
                        attributes={"POSITION": positions},
                        indices=indices,
                        material=list(colors).index(mesh.material),
                    )
                ],
            )
        )
    for n in doc["nodes"]:
        if n.get("children") == []:
            del n["children"]
    doc["buffers"] = [{"byteLength": len(binary)}]
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    binary.extend(b"\0" * (-len(binary) % 4))
    return (
        b"glTF"
        + struct.pack("<II", 2, 28 + len(header) + len(binary))
        + struct.pack("<I4s", len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def modular_assets(archive, dna, size):
    d = read_dna(dna)
    archive.writestr("model/character.glb", glb(d))
    layers = {}
    r = PixelBackend(d)
    for yaw in VIEWS.values():
        view = {}
        r.frame(Intent(action="Idle"), 0, size, yaw, layer_maps=view)
        for name, im in view.items():
            layers.setdefault(name, []).append(im)
    for name, views in layers.items():
        archive.writestr("layers/turnaround-" + name + ".png", png(pack(views, 4)))
