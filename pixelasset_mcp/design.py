"""Expose the bounded generative geometry engine as persistent MCP assets."""
from typing import Literal
from pydantic import Field
from studio.volume.design.atelier import Draft, construct, local_draft, local_layers
from studio.volume.design.spec import DesignDNA, Component, Pigment, Name
from studio.volume.design.workflow import Patch, apply_patch
from studio.volume.spec import Spec, Profile, Unit
from studio.volume.engine import design_sheet
from studio.volume.render import PixelBackend
from studio.volume.spec import Intent
from studio.pixels import decode, pack
from .core import render_options, write_json

class Lighting(Spec):
    light_yaw: float = Field(default=-38, ge=-180, le=180)
    rim: Unit = 0.32
    outline: Unit = 0.76

def save_design(ws, d, size, yaw, parent=None):
    render_options(size, yaw=yaw)
    sheet = design_sheet(d, (size,size))
    preview = PixelBackend(d).frame(Intent(action="Idle"),0,(size,size),yaw)
    if not preview.getbbox():
        raise ValueError("Empty design preview.")
    asset_id, folder = ws.new()
    preview.save(folder/"preview.png")
    pack([decode(v) for v in sheet["views"]],len(sheet["views"])).save(folder/"design-sheet.png")
    decode(sheet["clay"]).save(folder/"clay.png")
    write_json(folder/"character.json",d.model_dump(mode="json"))
    write_json(folder/"design-review.json",{"parent_asset_id":parent,"camera_yaw":yaw,
        "size":size,"palette":sheet["palette"],"pixel_review":sheet["pixel_review"]})
    return {"asset_id":asset_id,"kind":"character","name":d.name,
        "files":[f"{asset_id}/{n}" for n in ("preview.png","character.json","design-sheet.png","clay.png","design-review.json")]}

def get_design(ws, asset_id):
    d=ws.dna(asset_id)
    if not isinstance(d,DesignDNA):
        raise ValueError("This tool needs character-dna/2. Create a design with create_design.")
    return d

def create_design(ws, *, draft=None, template=0, seed=139, profile="Cinematic", size=128, yaw=45, finish_template=True):
    render_options(size,yaw=yaw)
    if not 0<=template<=4:
        raise ValueError("Template must be 0–4.")
    if draft is None:
        d=construct(local_draft(template,size,profile),seed,profile)
        if finish_template:
            for stage in ("wardrobe","surface"):
                d=apply_patch(d,Patch(upsert=local_layers(d,template,stage)))
    else:
        d=construct(Draft.model_validate(draft),seed,profile)
    return save_design(ws,d,size,yaw)

def inspect_design(ws,asset_id,component_id=None):
    d=get_design(ws,asset_id)
    if component_id is not None:
        for c in d.components:
            if c.id==component_id:
                return {"component":c.model_dump(mode="json"),"material":d.materials[c.material].model_dump(mode="json")}
        raise ValueError("Unknown component ID.")
    return {"asset_id":asset_id,"name":d.name,"proportions":{k:getattr(d,k) for k in ("height","breadth","arm_length","leg_length")},
        "components":[{"id":c.id,"layer":c.layer,"parent":c.parent,"attachment":c.attachment,
            "material":c.material,"geometry":c.geometry.op,"visible":c.visible,"locked":c.locked} for c in d.components],
        "materials":{k:v.model_dump(mode="json") for k,v in d.materials.items()},
        "joints":list(d.hierarchy()),"sockets":list(d.sockets),
        "lighting":{k:getattr(d,k) for k in ("light_yaw","rim","outline")}}

def patch_design(ws,asset_id,patch,size=128,yaw=45):
    d=get_design(ws,asset_id)
    revised=apply_patch(d,Patch.model_validate(patch))
    return save_design(ws,revised,size,yaw,parent=asset_id)

def adjust_component(ws,asset_id,component_id,changes,size=128,yaw=45):
    d=get_design(ws,asset_id)
    current=next((c for c in d.components if c.id==component_id),None)
    if current is None:
        raise ValueError("Unknown component ID.")
    allowed={"geometry","transform","material","visible","minimum_pixels","smooth","deformation","skin","anchor"}
    if set(changes)-allowed:
        raise ValueError("Unsupported component edit field. Use patch_design for hierarchy changes.")
    data=current.model_dump(mode="json")
    changes=dict(changes)
    if "transform" in changes:
        changes["transform"]={**data["transform"],**changes["transform"]}
    revised=apply_patch(d,Patch(upsert=[Component.model_validate(data|changes)]))
    return save_design(ws,revised,size,yaw,parent=asset_id)

def adjust_lighting(ws,asset_id,changes,size=128,yaw=45):
    d=get_design(ws,asset_id)
    old={k:getattr(d,k) for k in ("light_yaw","rim","outline")}
    lighting=Lighting.model_validate(old|changes)
    revised=DesignDNA.model_validate(d.model_dump()|lighting.model_dump())
    return save_design(ws,revised,size,yaw,parent=asset_id)
