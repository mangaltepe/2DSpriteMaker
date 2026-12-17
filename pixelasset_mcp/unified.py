"""Bounded screen-space composition of editable motion and VFX assets."""
from typing import Literal
from pydantic import Field, model_validator
from PIL import Image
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

    @model_validator(mode="after")
    def validate_track(self):
        if self.end<=self.start or any(not -1<=v<=1 for v in self.offset):
            raise ValueError("Track needs increasing times and normalized offsets in [-1,1]")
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
        canvas=Image.new("RGBA",(size,size))
        for depth in ("behind","front"):
            if depth=="front":
                canvas.alpha_composite(body)
            for track,effect in effects:
                if track.depth!=depth or not track.start<=t<=track.end:
                    continue
                im=render_frame(effect,(t-track.start)/(track.end-track.start),size)
                canvas.alpha_composite(im,dest=tuple(round(v*size) for v in track.offset))
        images.append(canvas)
    result=save_clip(ws,images,fps,closed,"scene.json",scene.model_dump(mode="json"),dna=dna)
    write_json(ws.folder(result["asset_id"])/"motion-draft.json",draft.model_dump(mode="json"))
    result["files"].append(result["asset_id"]+"/motion-draft.json")
    return result
