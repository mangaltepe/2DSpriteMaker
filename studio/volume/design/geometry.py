"""Bounded declarative solids in centimetres. All operators emit indexed triangles."""

from math import pi
from typing import Annotated, Literal
import numpy as np
from pydantic import Field
from ..spec import Spec

Coord = Annotated[float, Field(ge=-220, le=220)]
Vec = tuple[Coord, Coord, Coord]
Radius = Annotated[float, Field(ge=0.08, le=120)]
Pair = tuple[Coord, Coord]
Angle = Annotated[float, Field(ge=-360, le=360)]
# y, section radii x/z, centre offsets x/z, section twist in degrees
Ring = tuple[Coord, Radius, Radius, Coord, Coord, Angle]
Profile = Annotated[list[Pair], Field(min_length=3, max_length=32)]


class Loft(Spec):
    op: Literal["loft"]
    rings: list[Ring] = Field(min_length=2, max_length=32)
    profile: Profile | None = None
    sides: int = Field(default=12, ge=3, le=32)


class Extrude(Spec):
    op: Literal["extrude"]
    profile: Profile
    depth: Radius
    bevel: Annotated[float, Field(ge=0, le=0.4)] = 0


class Sweep(Spec):
    op: Literal["bezier"]
    path: tuple[Vec, Vec, Vec, Vec]
    radii: tuple[Radius, Radius]
    steps: int = Field(default=8, ge=2, le=24)
    sides: int = Field(default=7, ge=3, le=16)


class Indexed(Spec):
    op: Literal["mesh"]
    vertices: list[Vec] = Field(min_length=3, max_length=512)
    faces: list[
        tuple[
            Annotated[int, Field(strict=True, ge=0)],
            Annotated[int, Field(strict=True, ge=0)],
            Annotated[int, Field(strict=True, ge=0)],
        ]
    ] = Field(min_length=1, max_length=768)


class Revolve(Spec):
    op: Literal["revolve"]
    sections: list[tuple[Coord, Radius]] = Field(min_length=2, max_length=32)
    sides: int = Field(default=16, ge=3, le=32)
    wall: float = Field(default=0, ge=0, le=20)


Primitive = Annotated[
    Loft | Extrude | Sweep | Indexed | Revolve, Field(discriminator="op")
]


class Transform(Spec):
    translate: Vec = (0, 0, 0)
    rotate: tuple[Angle, Angle, Angle] = (0, 0, 0)
    scale: tuple[Radius, Radius, Radius] = (1, 1, 1)

    def matrix(self):
        x, y, z = np.radians(self.rotate)
        a, b, c = np.cos([x, y, z])
        u, v, w = np.sin([x, y, z])
        m = np.eye(4)
        m[:3, :3] = np.array(
            [
                [b * c, c * v * u - w * a, c * v * a + w * u],
                [w * b, w * v * u + c * a, w * v * a - c * u],
                [-v, b * u, b * a],
            ]
        ) @ np.diag(self.scale)
        m[:3, 3] = self.translate
        return m


class Deform(Spec):
    """Bounded local-space modifier; axis is the longitudinal direction."""
    kind: Literal["twist", "taper", "bend"]
    axis: Literal["x", "y", "z"] = "y"
    amount: float = Field(ge=-180, le=180)


def deform_vertices(vertices, modifier):
    v = np.asarray(vertices, dtype=float).copy()
    axis = "xyz".index(modifier.axis)
    a, b = (axis + 1) % 3, (axis + 2) % 3
    lo, hi = v[:, axis].min(), v[:, axis].max()
    length = hi - lo
    if length < 1e-7:
        raise ValueError("Modifier requires a nonzero longitudinal span")
    t = (v[:, axis] - lo) / length
    ca = (v[:, a].min() + v[:, a].max()) / 2
    cb = (v[:, b].min() + v[:, b].max()) / 2
    x, z = v[:, a] - ca, v[:, b] - cb
    if modifier.kind == "taper":
        if not -0.9 <= modifier.amount <= 2:
            raise ValueError("Taper amount must be between -0.9 and 2")
        scale = 1 + modifier.amount * t
        v[:, a], v[:, b] = ca + x * scale, cb + z * scale
    elif modifier.kind == "twist":
        theta = np.radians(modifier.amount) * t
        c, s = np.cos(theta), np.sin(theta)
        v[:, a], v[:, b] = ca + c*x - s*z, cb + s*x + c*z
    elif modifier.amount:
        angle = np.radians(modifier.amount)
        radius = length / angle
        if np.any(1 - x / radius <= 0.05):
            raise ValueError("Bend radius too small for cross section")
        theta = angle * t
        v[:, a] = ca + radius * (1 - np.cos(theta)) + x * np.cos(theta)
        v[:, axis] = lo + (radius - x) * np.sin(theta)
    return v


class FitBounds(Spec):
    """Fit selected local axes to an authored bounding box before placement."""
    size: tuple[Radius | None, Radius | None, Radius | None]
    preserve_aspect: bool = True
    center: bool = True


def fit_vertices(vertices, fit):
    v = np.asarray(vertices, dtype=float).copy()
    lo, hi = v.min(axis=0), v.max(axis=0)
    span = hi - lo
    selected = [i for i, size in enumerate(fit.size) if size is not None]
    if not selected:
        raise ValueError("Fit requires at least one target dimension")
    if any(span[i] < 1e-7 for i in selected):
        raise ValueError("Cannot fit a zero-span dimension")
    factors = np.ones(3)
    for i in selected:
        factors[i] = fit.size[i] / span[i]
    if fit.preserve_aspect:
        factors[:] = min(factors[i] for i in selected)
    pivot = (lo + hi) / 2
    return (v - pivot) * factors + (0 if fit.center else pivot)


class SurfacePlacement(Spec):
    """Place a piece on an earlier piece's surface using a directional ray."""
    target: int = Field(ge=0, le=11)
    origin: Vec
    direction: Vec
    gap: float = Field(default=0, ge=0, le=20)


def surface_place(vertices, target_v, target_f, placement):
    origin = np.asarray(placement.origin, float)
    direction = np.asarray(placement.direction, float)
    norm = np.linalg.norm(direction)
    if norm < 1e-8:
        raise ValueError("Surface ray needs a nonzero direction")
    direction /= norm
    tri = target_v[target_f]
    e1, e2 = tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]
    p = np.cross(direction, e2)
    det = np.einsum("ij,ij->i", e1, p)
    valid = abs(det) > 1e-9
    inv = np.divide(1., det, out=np.zeros_like(det), where=valid)
    delta = origin-tri[:,0]
    u = np.einsum("ij,ij->i", delta, p)*inv
    q = np.cross(delta,e1)
    w = q @ direction * inv
    t = np.einsum("ij,ij->i", e2,q)*inv
    hits = np.flatnonzero(valid & (u>=-1e-8) & (w>=-1e-8) & (u+w<=1+1e-8) & (t>=0))
    if not len(hits):
        raise ValueError("Surface ray missed target")
    i = hits[np.argmin(t[hits])]
    normal = np.cross(e1[i],e2[i])
    normal /= np.linalg.norm(normal)
    if normal @ direction > 0:
        normal = -normal
    # Map local +Y to the hit normal, retaining a stable tangent.
    reference = np.eye(3)[np.argmin(abs(normal))]
    x = np.cross(normal,reference)
    x /= np.linalg.norm(x)
    z = np.cross(x,normal)
    v = np.asarray(vertices,float).copy()
    v[:,1] -= v[:,1].min()
    v[:,[0,2]] -= (v[:,[0,2]].min(axis=0)+v[:,[0,2]].max(axis=0))/2
    return v @ np.column_stack((x,normal,z)).T + origin + t[i]*direction + placement.gap*normal


class Relief(Spec):
    """Displace vertices along averaged surface normals in local centimetres."""
    kind: Literal["ridges", "folds", "dimples"]
    axis: Literal["x", "y", "z"] = "y"
    pitch: float = Field(default=4, ge=0.5, le=40)
    depth: float = Field(default=0.5, ge=-3, le=3)
    phase: float = Field(default=0, ge=-360, le=360)


def relief_vertices(vertices, faces, relief):
    v = np.asarray(vertices, dtype=float)
    f = np.asarray(faces, dtype=int)
    normals = np.zeros_like(v)
    cross = np.cross(v[f[:,1]]-v[f[:,0]], v[f[:,2]]-v[f[:,0]])
    for corner in range(3):
        np.add.at(normals, f[:,corner], cross)
    length = np.linalg.norm(normals, axis=1)
    normals = np.divide(normals, length[:,None], out=np.zeros_like(normals), where=length[:,None]>1e-9)
    axis = "xyz".index(relief.axis)
    a,b = (axis+1)%3,(axis+2)%3
    u = 2*pi*v[:,axis]/relief.pitch + np.radians(relief.phase)
    if relief.kind == "ridges":
        mask = (0.5+0.5*np.cos(u))**4
    elif relief.kind == "folds":
        mask = np.sin(u+0.65*np.sin(2*pi*v[:,a]/(3*relief.pitch)))
    else:
        mask = (0.5+0.5*np.cos(u))**3 * (0.5+0.5*np.cos(2*pi*v[:,b]/relief.pitch))**3
    return v + normals*(relief.depth*mask)[:,None]


class Piece(Spec):
    shape: Primitive
    transform: Transform = Field(default_factory=Transform)
    mirror: Literal["x", "y", "z"] | None = None
    count: int = Field(default=1, ge=1, le=8)
    step: Vec = (0, 0, 0)
    turn: tuple[Angle, Angle, Angle] = (0, 0, 0)
    subdivide: bool = False
    modifiers: list[Deform] = Field(default_factory=list, max_length=4)
    fit: FitBounds | None = None
    surface: SurfacePlacement | None = None
    relief: list[Relief] = Field(default_factory=list, max_length=3)


class Compose(Spec):
    op: Literal["compose"]
    pieces: list[Piece] = Field(min_length=1, max_length=12)


class BooleanOperand(Spec):
    shape: Annotated[Loft | Extrude | Sweep | Indexed | Revolve | Compose, Field(discriminator="op")]
    transform: Transform = Field(default_factory=Transform)


class Boolean(Spec):
    op: Literal["boolean"]
    operation: Literal["union", "difference", "intersection"]
    operands: list[BooleanOperand] = Field(min_length=2, max_length=4)


Solid = Annotated[
    Loft | Extrude | Sweep | Indexed | Revolve | Compose | Boolean, Field(discriminator="op")
]


def boolean_mesh(solid):
    """Exact-topology CSG backend; reject invalid or empty solids explicitly."""
    try:
        from manifold3d import Manifold, Mesh, Error
    except ImportError as exc:
        raise ValueError("Boolean geometry requires manifold3d") from exc
    result = None
    for operand in solid.operands:
        v, f = tessellate(operand.shape)
        m = operand.transform.matrix()
        v = v @ m[:3, :3].T + m[:3, 3]
        # Normalize globally reversed winding for closed input solids.
        volume6 = np.einsum("ij,ij->i", v[f[:,0]], np.cross(v[f[:,1]], v[f[:,2]])).sum()
        if volume6 < 0:
            f = f[:, ::-1]
        mesh = Mesh(vert_properties=np.ascontiguousarray(v, dtype=np.float32),
                    tri_verts=np.ascontiguousarray(f, dtype=np.uint32))
        body = Manifold(mesh)
        if body.status() != Error.NoError or body.is_empty():
            raise ValueError("Boolean operands must be nonempty closed manifold solids")
        if result is None:
            result = body
        elif solid.operation == "union":
            result = result + body
        elif solid.operation == "difference":
            result = result - body
        else:
            result = result ^ body
        if result.status() != Error.NoError or result.is_empty():
            raise ValueError("Boolean operation produced invalid or empty geometry")
        if result.num_tri() > 4800:
            raise ValueError("Boolean geometry exceeds triangle budget")
    mesh = result.to_mesh()
    return np.asarray(mesh.vert_properties[:, :3], dtype=float), np.asarray(mesh.tri_verts, dtype=int)



def subdivide(v, f):
    edges, inverse = np.unique(
        np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1),
        axis=0,
        return_inverse=True,
    )
    ab, bc, ca = (len(v) + inverse.reshape(-1, 3)).T
    a, b, c = f.T
    faces = np.vstack(
        [
            np.column_stack(t)
            for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))
        ]
    )
    return np.vstack((v, v[edges].mean(axis=1))), faces


def assemble(pieces):
    vertices = []
    faces = []
    nv = nf = 0
    targets = []
    for piece in pieces:
        v, f = tessellate(piece.shape)
        multiplier = piece.count * (2 if piece.mirror else 1)
        nf += len(f) * multiplier * (4 if piece.subdivide else 1)
        if nf > 4800:
            raise ValueError("Geometry assembly exceeds triangle budget")
        if piece.subdivide:
            v, f = subdivide(v, f)
        for modifier in piece.modifiers:
            v = deform_vertices(v, modifier)
        for detail in piece.relief:
            v = relief_vertices(v, f, detail)
        if piece.fit is not None:
            v = fit_vertices(v, piece.fit)
        step = Transform(translate=piece.step, rotate=piece.turn).matrix()
        m = piece.transform.matrix()
        if piece.surface and (piece.count != 1 or piece.mirror or piece.surface.target >= len(targets)):
            raise ValueError("Surface placement requires a single piece and an earlier target")
        first = None
        for i in range(piece.count):
            points = v @ m[:3, :3].T + m[:3, 3]
            if piece.surface:
                points = surface_place(points, *targets[piece.surface.target], piece.surface)
            if first is None:
                first = points
            vertices.append(points)
            faces.append(f + nv)
            nv += len(v)
            if piece.mirror:
                other = points.copy()
                other[:, "xyz".index(piece.mirror)] *= -1
                vertices.append(other)
                faces.append(f[:, ::-1] + nv)
                nv += len(v)
            m = step @ m
        targets.append((first, f))
    return np.vstack(vertices), np.vstack(faces)


def profile_points(points, sides):
    if points is None:
        angle = np.arange(sides) * 2 * pi / sides
        return np.column_stack((np.cos(angle), np.sin(angle)))
    p = np.asarray(points, dtype=float)
    # Strictly convex cyclic sections admit safe fan caps. Explicit faces support concave artwork.
    edges = np.roll(p, -1, axis=0) - p
    delta = p[None, :, :] - p[:, None, :]
    cross = edges[:, None, 0] * delta[:, :, 1] - edges[:, None, 1] * delta[:, :, 0]
    mask = np.ones_like(cross, dtype=bool)
    i = np.arange(len(p))
    mask[i, i] = False
    mask[i, (i + 1) % len(p)] = False
    if np.all(cross[mask] < -1e-7):
        return p[::-1]
    if not np.all(cross[mask] > 1e-7):
        raise ValueError("Use a convex cyclic profile or supply indexed triangles")
    return p


def connect(rings):
    m, n, _ = np.shape(rings)
    faces = []
    for row in range(m - 1):
        for k in range(n):
            a = row * n + k
            b = row * n + (k + 1) % n
            faces.extend(((a, a + n, b + n), (a, b + n, b)))
    end = (m - 1) * n
    for k in range(1, n - 1):
        faces.extend(((0, k, k + 1), (end, end + k + 1, end + k)))
    return np.vstack(rings), np.asarray(faces, dtype=int)


def tessellate(solid):
    if isinstance(solid, Indexed):
        v, f = np.array(solid.vertices, float), np.array(solid.faces, int)
        if f.max() >= len(v) or len(np.unique(f)) != len(v):
            raise ValueError("Invalid or unused vertex index")
        if len(np.unique(np.sort(f, axis=1), axis=0)) != len(f):
            raise ValueError("Duplicate triangle")
        edges = np.concatenate((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]))
        if (
            np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)[1] > 2
        ).any() or len(np.unique(edges, axis=0)) != len(edges):
            raise ValueError("Non-manifold edge or inconsistent winding")
    elif isinstance(solid, Boolean):
        v, f = boolean_mesh(solid)
    elif isinstance(solid, Compose):
        v, f = assemble(solid.pieces)
    elif isinstance(solid, Revolve):
        sections = np.array(solid.sections)
        if np.any(np.diff(sections[:, 0]) <= 0) or sections[:, 1].min() <= solid.wall:
            raise ValueError(
                "Revolution needs increasing heights and a positive inner radius"
            )
        circ = profile_points(None, solid.sides)

        def perimeter(y, r):
            return np.column_stack(
                (circ[:, 0] * r, np.full(len(circ), y), circ[:, 1] * r)
            )

        outer = [perimeter(y, r) for y, r in sections]
        if solid.wall:
            rings = outer + [perimeter(y, r - solid.wall) for y, r in sections[::-1]]
            # Close the annular section at the first ring, without filling its bore.
            n = solid.sides
            v, f = connect(rings + [rings[0]])
            v = v[:-n]
            f = f[: 2 * len(rings) * n] % len(v)
        else:
            v, f = connect(outer)
    elif isinstance(solid, Loft):
        profile = profile_points(solid.profile, solid.sides)
        if np.any(np.diff([r[0] for r in solid.rings]) <= 0):
            raise ValueError("Loft heights must increase")
        rings = []
        for y, rx, rz, x, z, twist in solid.rings:
            a = np.radians(twist)
            c, s = np.cos(a), np.sin(a)
            section = (profile * [rx, rz]) @ np.array([[c, s], [-s, c]])
            rings.append(
                np.column_stack(
                    (x + section[:, 0], np.full(len(section), y), z + section[:, 1])
                )
            )
        v, f = connect(rings)
    elif isinstance(solid, Extrude):
        p = profile_points(solid.profile, 0)
        centre = p.mean(axis=0)
        rings = []
        steps = (
            [(0, 1), (1, 1)]
            if not solid.bevel
            else [(0, 1 - solid.bevel), (0.23, 1), (0.77, 1), (1, 1 - solid.bevel)]
        )
        for z, scale in steps:
            rings.append(
                np.column_stack(
                    (centre + (p - centre) * scale, np.full(len(p), z * solid.depth))
                )
            )
        v, f = connect(rings)
        f = f[:, ::-1]
    else:
        p = np.array(solid.path)
        t = np.linspace(0, 1, solid.steps + 1)[:, None]
        u = 1 - t
        path = u**3 * p[0] + 3 * u**2 * t * p[1] + 3 * u * t**2 * p[2] + t**3 * p[3]
        directions = np.gradient(path, axis=0)
        norms = np.linalg.norm(directions, axis=1)
        if min(norms) < 1e-6:
            raise ValueError("Sweep has no tangent")
        directions /= norms[:, None]
        axis = np.eye(3)[np.argmin(abs(directions[0]))]
        circle = profile_points(None, solid.sides)
        rings = []
        for pos, tangent, radius in zip(
            path, directions, np.linspace(*solid.radii, len(path))
        ):
            axis = axis - (axis @ tangent) * tangent
            if np.linalg.norm(axis) < 1e-6:
                raise ValueError("Undefined sweep frame")
            axis /= np.linalg.norm(axis)
            rings.append(
                pos
                + radius
                * (
                    circle[:, 0, None] * axis
                    + circle[:, 1, None] * np.cross(axis, tangent)
                )
            )
        v, f = connect(rings)
    normals = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if abs(v).max() > 250 or np.any(np.linalg.norm(normals, axis=1) < 1e-7):
        raise ValueError("Degenerate or oversized geometry")
    return v, f


def detail_mask(detail, local, seed):
    axes = ["xyz".index(axis) for axis in detail.axes]
    theta = np.radians(detail.angle)
    c, s = np.cos(theta), np.sin(theta)
    uv = (local[:, axes] / detail.pitch) @ np.array([[c,s],[-s,c]])
    cell = np.floor(uv)
    frac = uv - cell
    phase = (seed + detail.seed) % 65536
    def noise(x, y):
        h = np.sin(x*127.1 + y*311.7 + phase*0.173)*43758.5453
        return h - np.floor(h)
    if detail.kind == "stripes":
        return (frac[:,0] < detail.width).astype(float)
    if detail.kind == "crosshatch":
        return ((frac[:,0] < detail.width) | (frac[:,1] < detail.width)).astype(float)
    if detail.kind == "grain":
        return (noise(cell[:,0],cell[:,1]) < detail.width).astype(float)
    if detail.kind == "gradient":
        return np.clip(uv[:,0]+0.5,0,1)
    # Jittered Voronoi cells; nearest and second-nearest distances.
    first = np.full(len(uv),np.inf)
    second = first.copy()
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            x,y = cell[:,0]+dx,cell[:,1]+dy
            px = x+0.2+0.6*noise(x,y)
            py = y+0.2+0.6*noise(x+19,y-7)
            d = (uv[:,0]-px)**2+(uv[:,1]-py)**2
            second = np.minimum(second,np.maximum(first,d))
            first = np.minimum(first,d)
    if detail.kind == "cracks":
        return (np.sqrt(second)-np.sqrt(first) < detail.width*0.4).astype(float)
    return np.clip(1-np.sqrt(first),0,1)


def texture_shade(pigments, names, mat, local, shade, levels, size, seed):
    """Sample a design tile at the barycentrically interpolated bind position."""
    for i, name in enumerate(names):
        pigment = pigments.get(name)
        pat = pigment.pattern if pigment else None
        if not pat or size < pat.minimum_pixels or pat.pitch * size / 216 < 0.85:
            continue
        hit = np.flatnonzero(mat == i)
        if not len(hit):
            continue
        axes = ["xyz".index(axis) for axis in pat.axes]
        uv = local[hit][:, axes] / pat.pitch
        theta = np.radians(pat.angle)
        c, s = np.cos(theta), np.sin(theta)
        ix, iy = np.floor(uv @ np.array([[c, s], [-s, c]])).astype(int).T
        tile = np.array([[digit == "1" for digit in row] for row in pat.tile])
        mask = tile[(iy + seed) % tile.shape[0], (ix + seed // 17) % tile.shape[1]]
        shade[hit] = np.clip(shade[hit] + pat.contrast * mask, 0, levels - 1)
    for i, name in enumerate(names):
        pigment = pigments.get(name)
        hit = np.flatnonzero(mat == i)
        if pigment is None or not len(hit):
            continue
        delta = np.zeros(len(hit),dtype=float)
        for detail in getattr(pigment,"details",()):
            if size < detail.minimum_pixels or detail.pitch*size/216 < 0.85:
                continue
            delta += detail.strength * detail_mask(detail,local[hit],seed)
        shade[hit] = np.clip(shade[hit]+np.rint(delta),0,levels-1)
    return shade


def surface_frame(triangle, weights):
    a, b, c = triangle
    tangent = b - a
    normal = np.cross(tangent, c - a)
    if min(np.linalg.norm(tangent), np.linalg.norm(normal)) < 1e-9:
        raise ValueError("Degenerate attachment triangle")
    tangent = tangent / np.linalg.norm(tangent)
    normal = normal / np.linalg.norm(normal)
    return np.array(weights) @ triangle, np.column_stack(
        (tangent, np.cross(normal, tangent), normal)
    )
