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
