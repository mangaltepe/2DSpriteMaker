"""Persistent editable choreography, independent of frame count and rendering."""
import json
import io
from typing import Literal
from pydantic import Field
from studio.volume.spec import Spec
from studio.volume.motion.plan import Choreography, Beat
from studio.volume.motion.analysis import analyze, diagnostics, debug_image
from studio.volume.art.plan import Art, direct, playback
from studio.volume.render import PixelBackend
from studio.pixels import pack
from .core import motion_plan, render_options, write_json, save_clip

class MotionDraft(Spec):
    score: Choreography
    art: Art = Field(default_factory=lambda: Art(exposure="ones"))

class BeatEdit(Spec):
    index: int = Field(ge=0,le=31)
    changes: dict

class MotionPatch(Spec):
    beats: list[BeatEdit] = Field(default_factory=list,max_length=32)
    insert: list[Beat] = Field(default_factory=list,max_length=16)
    remove: list[int] = Field(default_factory=list,max_length=16)
    score_changes: dict = Field(default_factory=dict)
    art_changes: dict = Field(default_factory=dict)

def read_motion(ws,asset_id):
    p=ws.file(asset_id,"motion-draft.json")
    if p.stat().st_size>1_000_000:
        raise ValueError("Motion draft exceeds size limit.")
    return ws.dna(asset_id),MotionDraft.model_validate_json(p.read_text(encoding="utf-8"))

def save_motion(ws,dna,draft,size,yaw,parent=None):
    render_options(size,yaw=yaw)
    report=diagnostics(analyze(dna,draft.score,[i/16 for i in range(17)]))
    im=PixelBackend(dna).frame(direct(draft.score,draft.art),0,(size,size),yaw,1).convert("RGBA")
    if not im.getbbox():
        raise ValueError("Empty motion preview.")
    aid,folder=ws.new()
    im.save(folder/"preview.png")
    write_json(folder/"character.json",dna.model_dump(mode="json"))
    write_json(folder/"motion-draft.json",draft.model_dump(mode="json"))
    write_json(folder/"motion-review.json",{"parent_asset_id":parent,"diagnostics":report,"size":size,"yaw":yaw})
    return {"asset_id":aid,"kind":"motion","action":draft.score.action,"duration":draft.score.duration,
        "periodic":draft.score.periodic,"beat_count":len(draft.score.beats),
        "diagnostics":report,"files":[f"{aid}/{n}" for n in ("preview.png","character.json","motion-draft.json","motion-review.json")]}

def create_motion(ws,asset_id,preset="Relaxed walk",controls=None,score=None,art=None,size=96,yaw=90):
    dna=ws.dna(asset_id)
    plan=motion_plan(dna,preset,controls,score)
    draft=MotionDraft(score=plan,art=Art.model_validate({"exposure":"ones",**(art or {})}))
    return save_motion(ws,dna,draft,size,yaw,parent=asset_id)

def edit_motion(ws,asset_id,patch,size=96,yaw=90):
    dna,draft=read_motion(ws,asset_id)
    change=MotionPatch.model_validate(patch)
    raw=draft.score.model_dump(mode="json")
    beats=raw["beats"]
    indices=[e.index for e in change.beats]+change.remove
    if len(indices)!=len(set(indices)) or any(not 0<=i<len(beats) for i in indices):
        raise ValueError("Duplicate or invalid beat index. Indices refer to the original score.")
    for e in change.beats:
        beats[e.index]=Beat.model_validate(beats[e.index]|e.changes).model_dump(mode="json")
    beats=[b for i,b in enumerate(beats) if i not in change.remove]
    beats.extend(b.model_dump(mode="json") for b in change.insert)
    beats.sort(key=lambda b:b["t"])
    allowed={"action","duration","periodic","controls","limits","gait","steps"}
    if set(change.score_changes)-allowed:
        raise ValueError("Unsupported score change; edit beats via beats/insert/remove.")
    updates=dict(change.score_changes)
    for key in ("controls","limits","gait"):
        if key in updates and isinstance(updates[key],dict) and isinstance(raw[key],dict):
            updates[key]=raw[key]|updates[key]
    plan=Choreography.model_validate(raw|updates|{"beats":beats})
    art=Art.model_validate(draft.art.model_dump(mode="json")|change.art_changes)
    return save_motion(ws,dna,MotionDraft(score=plan,art=art),size,yaw,parent=asset_id)

def inspect_motion_draft(ws,asset_id,samples=17):
    if not 2<=samples<=65:
        raise ValueError("Samples must be between 2 and 65.")
    dna,draft=read_motion(ws,asset_id)
    rows=analyze(dna,draft.score,[i/(samples-1) for i in range(samples)])
    return {"asset_id":asset_id,**draft.model_dump(mode="json"),"diagnostics":diagnostics(rows),
        "samples": [{"t":r["t"],"phase":r["phase"],"feet":r["feet"],"com":r["com"],"weapon":r["weapon"]} for r in rows]}

def preview_motion(ws,asset_id,times,size=96,yaw=90,rig=False):
    render_options(size,yaw=yaw)
    if not 1<=len(times)<=8 or any(not 0<=t<=1 for t in times):
        raise ValueError("Choose 1–8 normalized sample times from 0 to 1.")
    dna,draft=read_motion(ws,asset_id)
    if rig:
        images=[debug_image(r,dna,(size,size),yaw) for r in analyze(dna,draft.score,times)]
    else:
        backend=PixelBackend(dna)
        performance=direct(draft.score,draft.art)
        images=[backend.frame(performance,t,(size,size),yaw,1).convert("RGBA") for t in times]
    buf=io.BytesIO()
    pack(images,min(4,len(images))).save(buf,format="PNG")
    return buf.getvalue()

def render_motion(ws,asset_id,frames=16,size=96,yaw=90,fps=None,loop=False):
    dna,draft=read_motion(ws,asset_id)
    closed=bool(loop or draft.score.periodic)
    # Duration-derived cadence unless explicitly overridden.
    fps=fps if fps is not None else max(1,min(60,round(frames/draft.score.duration)))
    render_options(size,frames,yaw,fps)
    if frames<2:
        raise ValueError("Animations require at least two frames.")
    performance=playback(direct(draft.score,draft.art),closed)
    renderer=PixelBackend(dna)
    images=[renderer.frame(performance,i/max(1,frames-int(not closed)),(size,size),yaw,1).convert("RGBA") for i in range(frames)]
    if any(not im.getbbox() for im in images):
        raise ValueError("Empty character animation frame.")
    result=save_clip(ws,images,fps,closed,"motion.json",performance.model_dump(mode="json"),dna=dna)
    folder=ws.folder(result["asset_id"])
    write_json(folder/"motion-draft.json",draft.model_dump(mode="json"))
    write_json(folder/"motion-review.json",{"parent_asset_id":asset_id,"diagnostics":diagnostics(analyze(dna,performance.base,[i/16 for i in range(17)]))})
    result["files"] += [f'{result["asset_id"]}/motion-draft.json',f'{result["asset_id"]}/motion-review.json']
    return result
