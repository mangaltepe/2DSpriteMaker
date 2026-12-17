"""Orthographic CPU triangle rasterizer. Sample at output pixel centres, with a real z-buffer."""

from typing import Protocol
import numpy as np
from PIL import Image
from .model import Model
from .art.plan import Performance
from .motion.plan import Choreography
from .motion.skin import Bindings
from .motion.solver import Performer
from .rig import matrices
from .spec import DNA, Intent

BASE = {
    "skin": "#be8467",
    "hair": "#49374a",
    "cloth": "#72506c",
    "lining": "#464360",
    "leather": "#775043",
    "steel": "#76889e",
    "gold": "#d5a554",
    "wood": "#996d49",
    "crystal": "#65eee3",
    "ink": "#302d40",
    "bone": "#f3d7a7",
}
VIEWS = {"Front": 0, "Side": 90, "Back": 180, "Three-quarter": 32}
LEVELS = {
    "Dark fantasy": 5,
    "Cinematic": 6,
    "Stylized RPG": 5,
    "Retro": 3,
    "High detail": 7,
    "Minimalist": 3,
}


class Backend(Protocol):
    def frame(
        self,
        motion: Intent | Choreography | Performance,
        t: float,
        size: tuple[int, int],
        yaw: float,
        intensity: float = 1,
        clay: bool = False,
    ) -> Image.Image: ...


def unit(x):
    return x / np.maximum(1e-9, np.linalg.norm(x, axis=-1, keepdims=True))


def pigments(d):
    return BASE | (d.colors if d.version == "character-dna/2" else {})


def ramps(d):
    levels = LEVELS[d.profile]
    rgb = np.array(
        [list(bytes.fromhex(d.colors.get(k, v)[1:])) for k, v in pigments(d).items()]
    )
    stops = np.linspace(0, 1, levels)[None, :, None]
    shadow = np.array([24, 22, 43]) if d.profile != "Retro" else np.array([36, 29, 50])
    dark = rgb * 0.22 + shadow * 0.78
    peak = np.minimum(255, rgb * 0.74 + np.array([90, 81, 64]))
    result = np.uint8(
        np.clip(
            np.where(
                stops < 0.64,
                dark[:, None] + (rgb - dark)[:, None] * stops / 0.64,
                rgb[:, None] + (peak - rgb)[:, None] * (stops - 0.64) / 0.36,
            ),
            0,
            255,
        )
    )

    if d.version == "character-dna/2":
        for i, name in enumerate(pigments(d)):
            paint = d.materials.get(name)
            if paint and paint.ramp:
                stops = np.array([list(bytes.fromhex(tone[1:])) for tone in paint.ramp])
                result[i] = stops[
                    np.rint(np.linspace(0, len(stops) - 1, levels)).astype(int)
                ]
    return result


def project(vertices, size, yaw):
    rad = np.radians(yaw)
    s, c = np.sin(rad), np.cos(rad)
    pitch = np.radians(4)
    camera = np.array(
        [
            [c, 0, -s],
            [-s * np.sin(pitch), np.cos(pitch), -c * np.sin(pitch)],
            [s * np.cos(pitch), np.sin(pitch), c * np.cos(pitch)],
        ]
    )
    v = vertices @ camera.T
    scale = min(size) / 216
    v[:, 0] = size[0] * 0.5 + v[:, 0] * scale
    v[:, 1] = size[1] * 0.95 - v[:, 1] * scale
    return v, camera


def fragments(points, faces, w, h, budget=None):
    tri = points[faces]
    lo = np.maximum(np.ceil(tri[:, :, :2].min(axis=1) - 0.5).astype(int), 0)
    hi = np.minimum(
        np.floor(tri[:, :, :2].max(axis=1) - 0.5).astype(int), [w - 1, h - 1]
    )
    wh = np.maximum(hi - lo + 1, 0)
    count = wh.prod(axis=1)
    if budget is not None and count.sum() > budget:
        raise ValueError("Projected triangle coverage exceeds CPU render budget")
    face = np.repeat(np.arange(len(faces)), count)
    offset = np.arange(len(face)) - np.repeat(np.cumsum(count) - count, count)
    x = lo[face, 0] + offset % wh[face, 0]
    y = lo[face, 1] + offset // wh[face, 0]
    a, b, c = tri.transpose(1, 0, 2)
    edge1 = b - a
    edge2 = c - a
    den = edge1[:, 0] * edge2[:, 1] - edge1[:, 1] * edge2[:, 0]
    safe = np.where(abs(den) > 1e-9, den, 1)[face]
    dx = x + 0.5 - a[face, 0]
    dy = y + 0.5 - a[face, 1]
    u = (dx * edge2[face, 1] - dy * edge2[face, 0]) / safe
    v = (edge1[face, 0] * dy - edge1[face, 1] * dx) / safe
    inside = (u >= 0) & (v >= 0) & (u + v <= 1) & (abs(den[face]) > 1e-9)
    face = face[inside]
    u = u[inside]
    v = v[inside]
    pixel = (y * w + x)[inside]
    depth = a[face, 2] + u * edge1[face, 2] + v * edge2[face, 2]
    order = np.lexsort((-depth, pixel))
    ordered = pixel[order]
    first = order[np.r_[True, ordered[1:] != ordered[:-1]]] if len(order) else order
    return (
        pixel[first],
        face[first],
        depth[first],
        np.stack([1 - u[first] - v[first], u[first], v[first]], axis=1),
    )


class PixelBackend:
    def __init__(self, dna: DNA):
        finish = []
        self.generated = dna.version == "character-dna/2"
        self.pigments = list(pigments(dna))
        for name in self.pigments:
            f = dna.finishes.get(name)
            defaults = (
                (0.30, 0.58, 0)
                if name in ("gold", "steel")
                else (0.68, 0.12, 0.78 if name == "crystal" else 0)
            )
            finish.append((f.roughness, f.specular, f.emission) if f else defaults)
        self.finish = np.array(finish)
        self.surface_finish = np.array([[getattr(dna.finishes.get(name), key, 0) for key in ('metallic','fresnel','wrap_light')] for name in self.pigments])
        self.model = Model(dna)
        self.bindings = Bindings()
        self.performer = None
        self.scene = None
        self.flex = []
        self.eyes = []
        self.d = dna
        self.ramps = ramps(dna)
        self.layer_names = []
        layers = []
        skinned = []
        bones = list(self.model.rig)
        verts = []
        norms = []
        faces = []
        bones_at = []
        self.anchors = []
        self.skin_bands = []
        if self.generated:
            from .rig import rest_matrices

            bind = dna.extend_pose(rest_matrices(self.model.rig), self.model.rig)
        component_faces = {}
        mats = []
        lod = []
        self.component_names = []
        component_ids = []
        offset = 0
        for mesh in self.model.meshes:
            if mesh.layer in dna.hidden:
                continue
            v = mesh.vertices
            f = mesh.faces
            cross = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            if mesh.smooth:
                n = np.zeros_like(v, dtype=float)
                for k in range(3):
                    np.add.at(n, f[:, k], cross)
                n = unit(n)
            else:
                v = v[f].reshape(-1, 3)
                f = np.arange(len(v)).reshape(-1, 3)
                n = np.repeat(unit(cross), 3, axis=0)
            if (
                mesh.organic
                and (
                    self.generated
                    or mesh.material in ("skin", "cloth", "lining", "hair", "leather")
                )
                and mesh.layer in ("anatomy", "clothes", "cape", "hair")
                and np.ptp(v[:, 1]) > 9
            ):
                weight = (v[:, 1] - v[:, 1].min()) / np.ptp(v[:, 1])
                compliance = {"skin": 0.65, "hair": 1.2, "leather": 0.3}.get(
                    mesh.material, 1.0
                )
                self.flex.append(
                    (mesh.joint, np.arange(offset, offset + len(v)), weight, compliance)
                )
            if mesh.layer == "face" and mesh.material in ("ink", "bone"):
                self.eyes.append(np.arange(offset, offset + len(v)))
            if mesh.organic and getattr(dna, "rig_type", "humanoid") == "humanoid":
                self.bindings.bind(mesh, v, offset, self.model.rig)
            if mesh.layer not in self.layer_names:
                self.layer_names.append(mesh.layer)
            layers.extend([self.layer_names.index(mesh.layer)] * len(f))
            if (
                dna.build == "arcanist"
                and mesh.joint == "root"
                and mesh.layer in ("clothes", "ornament")
            ):
                skinned.extend((offset + j) for j in np.flatnonzero(v[:, 1] < -5))
            if mesh.skin:
                band = mesh.skin
                secondary = dna.role(band.joint)
                relative = np.linalg.solve(bind[secondary], bind[mesh.joint])
                weight = np.clip(
                    (v[:, "xyz".index(band.axis)] - band.start)
                    / (band.end - band.start),
                    0,
                    1,
                )
                weight = (weight**2 * (3 - 2 * weight) * band.influence)[:, None]
                self.skin_bands.append(
                    (
                        np.arange(offset, offset + len(v)),
                        secondary,
                        v @ relative[:3, :3].T + relative[:3, 3],
                        n @ relative[:3, :3].T,
                        weight,
                    )
                )
            if mesh.component:
                component_ids.extend([len(self.component_names)] * len(f))
                self.component_names.append(mesh.component)
                component_faces[mesh.component] = f + offset
                if mesh.anchor:
                    parent, key, weights = mesh.anchor
                    self.anchors.append(
                        (
                            np.arange(offset, offset + len(v)),
                            component_faces[parent][key],
                            weights,
                        )
                    )
            faces.append(f + offset)
            verts.append(v)
            norms.append(n)
            bones_at.extend([bones.index(mesh.joint)] * len(v))
            mats.extend([self.pigments.index(mesh.material)] * len(f))
            lod.extend([mesh.minimum_pixels] * len(f))
            offset += len(v)
        if not verts:
            raise ValueError("Enable a visible layer")
        self.verts = np.concatenate(verts)
        self.normals = np.concatenate(norms)
        if self.anchors:
            from .design.geometry import surface_frame

            bindings = []
            for idx, tri, weights in self.anchors:
                point, basis = surface_frame(self.verts[tri], weights)
                bindings.append(
                    (
                        idx,
                        tri,
                        weights,
                        (self.verts[idx] - point) @ basis,
                        self.normals[idx] @ basis,
                    )
                )
            self.anchors = bindings
        self.faces = np.concatenate(faces)
        self.ids = np.array(bones_at)
        self.mats = np.array(mats)
        self.lod = np.array(lod)
        self.component_ids = np.asarray(component_ids, dtype=int)
        self.layers = np.array(layers)
        self.skinned = np.array(skinned, dtype=int)
        if len(self.faces) > 30000:
            raise ValueError("Triangle budget exceeded")

    def frame(
        self,
        motion,
        t,
        size,
        yaw,
        intensity=1,
        clay=False,
        layer_maps=None,
        surface=None,
        coverage=None,
        component_map=None,
    ):
        if len(size) != 2 or min(size) < 16 or max(size) > 256:
            raise ValueError("Canvas outside render limits")
        static = getattr(self.d, "rig_type", None) == "static"
        if static and (not isinstance(motion, Intent) or motion.action != "Idle"):
            raise ValueError("This skeleton supports static views only")
        if isinstance(motion, Performance):
            from .art.render import Scene

            if (
                self.scene is None
                or self.scene.source is not motion
                or (self.scene.size, self.scene.yaw, self.scene.amp)
                != (tuple(size), yaw, intensity)
            ):
                self.scene = Scene(self, motion, size, yaw, intensity)
            return self.scene.render(t, layer_maps)
        w, h = size
        pose = None
        if static:
            from .rig import rest_matrices

            world = rest_matrices(self.model.rig)
        elif surface is not None:
            pose = surface.pose
            world = pose.world
        elif isinstance(motion, Choreography):
            if (
                self.performer is None
                or self.performer.plan is not motion
                or self.performer.amp != intensity
            ):
                self.performer = Performer(self.d, self.model.rig, motion, intensity)
            pose = self.performer.sample(t)
            world = pose.world
        else:
            world = matrices(self.model.rig, motion, t, intensity)
        if self.generated and not pose:
            self.d.extend_pose(world, self.model.rig)
        transforms = np.stack([world[name] for name in self.model.rig])[self.ids]
        verts = (
            np.einsum("nij,nj->ni", transforms[:, :3, :3], self.verts)
            + transforms[:, :3, 3]
        )
        normals = np.einsum("nij,nj->ni", transforms[:, :3, :3], self.normals)
        for side in ("L", "R"):
            idx = self.skinned[(self.verts[self.skinned, 0] < 0) == (side == "L")]
            if not len(idx):
                continue
            joint = side + "hip"
            matrix = world[joint]
            bind = self.verts[idx] - np.array(self.model.rig[joint][1])
            weight = np.clip(-self.verts[idx, 1:2] / 80, 0, 0.8)
            verts[idx] += weight * (
                bind @ matrix[:3, :3].T + matrix[:3, 3] - verts[idx]
            )
            normals[idx] += weight * (
                self.normals[idx] @ matrix[:3, :3].T - normals[idx]
            )
        for idx, target, local, norm, weight in self.skin_bands:
            m = world[target]
            verts[idx] += weight * (local @ m[:3, :3].T + m[:3, 3] - verts[idx])
            normals[idx] += weight * (norm @ m[:3, :3].T - normals[idx])
        if pose:
            self.bindings.deform(verts, normals, self.normals, pose)
        if surface is not None:
            surface.deform(verts, normals)
        if self.anchors:
            from .design.geometry import surface_frame

            for idx, tri, weights, local, norm in self.anchors:
                point, basis = surface_frame(verts[tri], weights)
                verts[idx] = point + local @ basis.T
                normals[idx] = norm @ basis.T
        verts[:, 1] *= self.d.height
        points, cam = project(verts, size, yaw)
        if self.generated:
            from .design.spec import limit

            selected = np.flatnonzero(self.lod <= min(size))
            pixel, face, z, weight = fragments(
                points, self.faces[selected], w, h, limit("SAMPLES", 700000)
            )
            face = selected[face]
        else:
            pixel, face, z, weight = fragments(points, self.faces, w, h)
        normals[:, 1] /= self.d.height
        n = unit(np.einsum("nij,ni->nj", normals[self.faces[face]], weight)) @ cam.T
        n = np.where(n[:, 2:3] < 0, -n, n)
        angle = np.radians(self.d.light_yaw)
        light = unit(np.array([1.25 * np.sin(angle), 0.95, 0.65 * np.cos(angle)]))
        diffuse = np.maximum(0, n @ light)
        half = unit(light + [0, 0, 1])
        shine = np.maximum(0, n @ half)
        mat = self.mats[face]
        roughness, specular, emission = self.finish[mat].T
        lighting = (
            0.13 + 0.68 * diffuse + specular * shine ** (3 + 36 * (1 - roughness) ** 2)
        )
        metallic, fresnel, wrap = self.surface_finish[mat].T
        lighting += 0.25 * wrap * (np.clip((n @ light + 0.5)/1.5,0,1)-diffuse)
        lighting += metallic * (0.35 * shine ** (8 + 48*(1-roughness)**2) - 0.18 * diffuse)
        lighting += 0.35 * fresnel * (1-np.clip(n[:,2],0,1))**5
        lighting += self.d.rim * (1 - n[:, 2]) ** 3 * np.maximum(0, n[:, 0])
        depth = np.full((h, w), -999.0)
        depth.flat[pixel] = z

        def near(dx, dy):
            padded = np.pad(depth, 2, constant_values=-999)
            return padded[2 + dy : 2 + dy + h, 2 + dx : 2 + dx + w].ravel()[pixel]

        shadow = np.maximum(0, near(-1, -1) - z - 3)
        lighting -= np.minimum(0.24, shadow * 0.022)
        if self.d.profile == "Dark fantasy":
            lighting -= 0.06
        if self.d.profile == "Cinematic":
            lighting = (lighting - 0.45) * 1.18 + 0.45
        lighting = lighting * (1 - emission) + emission
        if self.d.profile == "Retro":
            # Deterministic grid-locked halftone between the three ramp stops.
            lighting += np.where(((pixel % w + pixel // w) % 2) == 0, 0.035, -0.035)
        levels = self.ramps.shape[1]
        shade = np.clip(np.floor(lighting * levels), 0, levels - 1).astype(int)
        edge = np.minimum(near(1, 0), near(0, -1)) < -900
        shade = np.maximum(
            0, shade - (edge & (n[:, 0] > 0)).astype(int) * round(self.d.outline * 2)
        )
        if self.generated and not clay:
            from .design.geometry import texture_shade

            local = np.einsum("nij,ni->nj", self.verts[self.faces[face]], weight)
            shade = texture_shade(
                self.d.materials,
                self.pigments,
                mat,
                local,
                shade,
                levels,
                min(size),
                self.d.seed,
            )
        rgba = np.zeros((h * w, 4), np.uint8)
        if clay:
            rgba[pixel, :3] = np.uint8(
                np.clip((0.26 + 0.68 * diffuse[:, None]) * [193, 186, 183], 0, 255)
            )
        else:
            rgba[pixel, :3] = self.ramps[mat, shade]
        rgba[pixel, 3] = 255
        if surface is not None:
            positions = np.einsum("nij,ni->nj", verts[self.faces[face]], weight)
            surface.shade(
                rgba,
                pixel,
                face,
                z,
                n,
                shade,
                edge,
                positions,
                cam,
                depth,
                normals,
                light,
            )
        if component_map is not None:
            if not self.generated:
                raise ValueError("Component map requires editable design")
            ids = np.full(h*w, -1, dtype=np.int32)
            ids[pixel] = self.component_ids[face]
            component_map["ids"] = ids.reshape(h,w)
            component_map["names"] = list(self.component_names)
        if coverage is not None and self.generated:
            counts = np.bincount(
                self.component_ids[face], minlength=len(self.component_names)
            )
            coverage.update(zip(self.component_names, map(int, counts)))
        if layer_maps is not None:
            for i, name in enumerate(self.layer_names):
                part = np.zeros_like(rgba)
                visible = pixel[self.layers[face] == i]
                part[visible] = rgba[visible]
                layer_maps[name] = Image.fromarray(part.reshape(h, w, 4))
        return Image.fromarray(rgba.reshape(h, w, 4))
