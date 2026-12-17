"""Compile bounded creative parameters into native editable geometry."""
from typing import Literal
from pydantic import Field
from studio.volume.spec import Spec
from studio.volume.design.geometry import Compose, Deform, FitBounds, Relief, Transform, tessellate


class ShapeBrief(Spec):
    height: float = Field(ge=0.5, le=100)
    width: float = Field(ge=0.5, le=100)
    depth: float = Field(ge=0.5, le=100)
    silhouette: list[tuple[float,float,float]] = Field(min_length=2,max_length=16)
    sides: int = Field(default=12,ge=3,le=32)
    modifiers: list[Deform] = Field(default_factory=list,max_length=4)
    relief: list[Relief] = Field(default_factory=list,max_length=3)


def compile_shape(brief):
    b = ShapeBrief.model_validate(brief)
    rings=[]
    previous=-1
    for position,width,depth in b.silhouette:
        if not 0<=position<=1 or position<=previous or not .02<=width<=1 or not .02<=depth<=1:
            raise ValueError("Silhouette requires increasing normalized heights and positive normalized radii")
        rings.append((position*b.height,max(.08,width*b.width/2),max(.08,depth*b.depth/2),0,0,0))
        previous=position
    if b.silhouette[0][0]!=0 or b.silhouette[-1][0]!=1:
        raise ValueError("Silhouette must span normalized heights 0 to 1")
    solid=Compose.model_validate({"op":"compose","pieces":[{"shape":{"op":"loft","rings":rings,"sides":b.sides},
        "modifiers":[m.model_dump() for m in b.modifiers],"relief":[r.model_dump() for r in b.relief]}]})
    v,f=tessellate(solid)
    return {"geometry":solid.model_dump(mode="json"),"bounds_cm":{"min":v.min(axis=0).tolist(),"max":v.max(axis=0).tolist()},
            "triangles":len(f),"vertices":len(v),"note":"Use geometry in a component draft or patch; no asset has been saved."}


class RelativePart(Spec):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")
    piece: dict
    target: str | None = None
    relation: Literal["center", "above", "below", "left", "right", "front", "behind"] = "center"
    gap: float = Field(default=0, ge=-20, le=40)


class CompositionBrief(Spec):
    parts: list[RelativePart] = Field(min_length=1,max_length=12)


def compile_composition(brief):
    """Resolve named, earlier-part bounds into native piece translations."""
    import numpy as np
    from studio.volume.design.geometry import Piece
    b = CompositionBrief.model_validate(brief)
    pieces, bounds = [], {}
    directions = {"above":(1,1),"below":(1,-1),"left":(0,-1),
                  "right":(0,1),"front":(2,1),"behind":(2,-1)}
    for part in b.parts:
        if part.id in bounds:
            raise ValueError("Duplicate part ID")
        piece = Piece.model_validate(part.piece)
        if piece.surface is not None:
            raise ValueError("Use native Compose for ray surface placement")
        v,_ = tessellate(Compose(op="compose",pieces=[piece]))
        lo,hi = v.min(axis=0),v.max(axis=0)
        if part.target is not None:
            if part.target not in bounds:
                raise ValueError("Target must be an earlier named part")
            if piece.count != 1 or piece.mirror:
                raise ValueError("Relative placement requires a single nonmirrored piece")
            a,z = bounds[part.target]
            delta = (a+z-lo-hi)/2
            if part.relation != "center":
                axis,sign = directions[part.relation]
                delta[axis] = z[axis]-lo[axis]+part.gap if sign>0 else a[axis]-hi[axis]-part.gap
            translation = np.asarray(piece.transform.translate)+delta
            data = piece.model_dump(mode="json")
            data["transform"]["translate"] = translation.tolist()
            piece = Piece.model_validate(data)
            v,_ = tessellate(Compose(op="compose",pieces=[piece]))
            lo,hi = v.min(axis=0),v.max(axis=0)
        elif part.relation != "center":
            raise ValueError("Relative relation requires a target")
        bounds[part.id]=(lo,hi)
        pieces.append(piece)
    solid=Compose(op="compose",pieces=pieces)
    v,f=tessellate(solid)
    return {"geometry":solid.model_dump(mode="json"),
            "parts":{k:{"min":a.tolist(),"max":z.tolist()} for k,(a,z) in bounds.items()},
            "triangles":len(f),"vertices":len(v),
            "note":"Bounds-based placement in a common local coordinate frame; not exact collision resolution. No asset saved."}
