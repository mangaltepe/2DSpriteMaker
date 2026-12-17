"""Bounded screen-space composition of editable motion and VFX assets."""
from typing import Literal
from pydantic import Field, model_validator
from PIL import Image
import numpy as np
from studio.volume.render import project
from studio.volume.spec import Spec, Unit
from studio.volume.render import PixelBackend
from studio.volume.art.plan import direct, playback
from .motion import read_motion
from .vfx import read_effect, render_frame
from .core import render_options, save_clip, write_json

class EffectTrack(Spec):
    asset_id: str
    start: Unit = 0
    end: Unit = 1
    offset: tuple[float,float] = (0,0)
    depth: Literal["behind","front"] = "front"
    joint: str | None = None
    light_strength: Unit = 0
    light_radius: float = Field(default=0.25,ge=0.05,le=1)
    light_color: tuple[int,int,int] = (255,160,70)

    @model_validator(mode="after")
    def validate_track(self):
        if self.end<=self.start or any(not -1<=v<=1 for v in self.offset):
            raise ValueError("Track needs increasing times and normalized offsets in [-1,1]")
        if any(not 0<=c<=255 for c in self.light_color):
            raise ValueError('Light color channels must be 0–255')
        return self

class Scene(Spec):
    motion_id: str
    effects: list[EffectTrack] = Field(default_factory=list,max_length=4)

def render_scene(ws,scene,frames=16,size=96,yaw=90,fps=None,loop=False):
    scene=Scene.model_validate(scene)
    dna,draft=read_motion(ws,scene.motion_id)
    closed=bool(loop or draft.score.periodic)
    fps=fps if fps is not None else max(1,min(60,round(frames/draft.score.duration)))
    render_options(size,frames,yaw,fps)
    if frames<2:
        raise ValueError("Scene requires at least two frames")
    effects=[(track,read_effect(ws,track.asset_id)) for track in scene.effects]
    performance=playback(direct(draft.score,draft.art),closed)
    renderer=PixelBackend(dna)
    images=[]
    for i in range(frames):
        t=i/(frames-int(not closed))
        body=renderer.frame(performance,t,(size,size),yaw,1).convert("RGBA")
        active=[]
        for track,effect in effects:
            if not track.start<=t<=track.end:
                continue
            shift=np.asarray(track.offset)*size
            if track.joint is not None:
                world=renderer.scene.pose.world
                joint=dna.role(track.joint) if hasattr(dna,"role") else track.joint
                if joint not in world:
                    raise ValueError("Unknown effect attachment joint")
                point=world[joint][:3,3].copy()
                point[1]*=dna.height
                xy=project(point[None],(size,size),yaw)[0][0,:2]
                shift+=xy-size/2
            active.append((track,effect,tuple(int(round(v)) for v in shift)))
        if any(track.light_strength for track,_,_ in active):
            rgba=np.array(body)
            yy,xx=np.indices((size,size))
            rgb=rgba[:,:,:3].astype(float)
            for track,_,shift in active:
                if not track.light_strength:
                    continue
                dist=np.hypot(xx-size/2-shift[0],yy-size/2-shift[1])
                weight=(np.maximum(0,1-dist/(size*track.light_radius))**2*track.light_strength*.65)[:,:,None]
                rgb+=weight*np.asarray(track.light_color)
            rgba[:,:,:3]=np.where(rgba[:,:,3:4]>0,np.clip(rgb,0,255),rgba[:,:,:3]).astype(np.uint8)
            body=Image.fromarray(rgba)
        canvas=Image.new("RGBA",(size,size))
        for depth in ("behind","front"):
            if depth=="front":
                canvas.alpha_composite(body)
            for track,effect,shift in active:
                if track.depth!=depth:
                    continue
                im=render_frame(effect,(t-track.start)/(track.end-track.start),size)
                canvas.alpha_composite(im,dest=shift)
        images.append(canvas)
    result=save_clip(ws,images,fps,closed,"scene.json",scene.model_dump(mode="json"),dna=dna)
    write_json(ws.folder(result["asset_id"])/"motion-draft.json",draft.model_dump(mode="json"))
    result["files"].append(result["asset_id"]+"/motion-draft.json")
    return result
