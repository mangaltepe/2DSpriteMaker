"""Bounded, deterministic 2D procedural VFX graphs; no executable user input."""
import io
import math
import random
from typing import Annotated, Literal
import numpy as np
from PIL import Image, ImageDraw
from pydantic import Field, model_validator
from studio.volume.spec import Spec, Unit, Tone
from studio.volume.design.spec import Name
from studio.pixels import pack
from .core import render_options, save_clip, write_json

Scalar=Annotated[float,Field(ge=-3,le=3)]
Vec=tuple[Scalar,Scalar]
# normalized screen space: x right, y down; size and speed relative to canvas.
class Key(Spec):
    t: Unit
    value: Annotated[float,Field(ge=0,le=2)]

class Curve(Spec):
    keys: list[Key]=Field(default_factory=lambda:[Key(t=0,value=0),Key(t=.2,value=1),Key(t=.8,value=.7),Key(t=1,value=0)],min_length=2,max_length=16)
    @model_validator(mode="after")
    def ordered(self):
        if self.keys[0].t!=0 or self.keys[-1].t!=1 or any(a.t>=b.t for a,b in zip(self.keys,self.keys[1:])):
            raise ValueError("Curve keys must increase from 0 to 1.")
        return self
    def sample(self,t):
        return float(np.interp(t,[k.t for k in self.keys],[k.value for k in self.keys]))

class Layer(Spec):
    id: Name
    kind: Literal["particles","ring","orb","bolt","arc","beam"]
    start: Unit=0
    end: Unit=1
    origin: Vec=(.5,.5)
    velocity: Vec=(0,0)
    gravity: Vec=(0,0)
    radius: float=Field(default=.15,gt=0,le=.8)
    width: float=Field(default=.025,gt=0,le=.2)
    palette: list[Tone]=Field(default_factory=lambda:["#592642","#E65A30","#FFD17A","#FFF5CC"],min_length=2,max_length=6)
    opacity: Curve=Field(default_factory=Curve)
    scale: Curve=Field(default_factory=lambda:Curve(keys=[Key(t=0,value=.5),Key(t=1,value=1.2)]))
    blend: Literal["over","add"]="over"
    count: int=Field(default=32,ge=1,le=128)
    speed: float=Field(default=.3,ge=0,le=2)
    direction: float=Field(default=-90,ge=-360,le=360)
    spread: float=Field(default=360,ge=0,le=360)
    lifetime: float=Field(default=.65,gt=.05,le=1)
    emission: float=Field(default=.25,ge=0,le=.9)
    turbulence: float=Field(default=.08,ge=0,le=.4)
    length: float=Field(default=.5,gt=0,le=1.5)
    segments: int=Field(default=9,ge=3,le=32)
    spin: float=Field(default=0,ge=-720,le=720)
    trail: Unit=.2
    @model_validator(mode="after")
    def interval(self):
        if self.end-self.start<.02:
            raise ValueError("Layer end must follow start by at least .02.")
        return self

class Effect(Spec):
    version: Literal["pixelasset-vfx/1"]="pixelasset-vfx/1"
    name: str=Field(min_length=1,max_length=80)
    seed: int=Field(default=139,ge=0,le=2**31-1)
    duration: float=Field(default=1,ge=.25,le=6)
    layers: list[Layer]=Field(min_length=1,max_length=16)
    @model_validator(mode="after")
    def budget(self):
        if len({l.id for l in self.layers})!=len(self.layers):
            raise ValueError("Layer IDs must be unique.")
        if sum(l.count for l in self.layers if l.kind=="particles")>768:
            raise ValueError("Total particle budget is 768.")
        return self

def color(layer,k,alpha):
    return (*tuple(bytes.fromhex(layer.palette[k][1:])),max(0,min(255,int(alpha))))

def composite(base,overlay,mode):
    if mode=="over":
        return Image.alpha_composite(base,overlay)
    a=np.asarray(base,dtype=np.float32)/255
    b=np.asarray(overlay,dtype=np.float32)/255
    alpha=1-(1-a[:,:,3:])*(1-b[:,:,3:])
    rgb=np.minimum(alpha,a[:,:,:3]*a[:,:,3:]+b[:,:,:3]*b[:,:,3:])
    out=np.concatenate((rgb/np.maximum(alpha,1e-8),alpha),axis=2)
    return Image.fromarray(np.rint(out*255).astype(np.uint8),"RGBA")

def render_layer(l,t,size,seed):
    im=Image.new("RGBA",(size,size))
    if not l.start<=t<=l.end:
        return im
    u=(t-l.start)/(l.end-l.start)
    alpha=255*min(1,l.opacity.sample(u))
    scale=l.scale.sample(u)
    if alpha<1 or scale<=0:
        return im
    d=ImageDraw.Draw(im)
    x=(l.origin[0]+l.velocity[0]*u+.5*l.gravity[0]*u*u)*size
    y=(l.origin[1]+l.velocity[1]*u+.5*l.gravity[1]*u*u)*size
    r=l.radius*size*scale
    w=max(1,round(l.width*size*scale))
    rng=random.Random(seed)
    angle=math.radians(l.direction+l.spin*u)
    if l.kind=="particles":
        for _ in range(l.count):
            born=rng.random()*l.emission
            theta=math.radians(l.direction+(rng.random()-.5)*l.spread)
            speed=l.speed*rng.uniform(.4,1)
            jitter=rng.uniform(-1,1)
            life=l.lifetime*rng.uniform(.55,1)
            a=(u-born)/life
            if not 0<=a<=1:
                continue
            elapsed=u-born
            dx=math.cos(theta)*speed*elapsed
            dy=math.sin(theta)*speed*elapsed
            px=x+size*(dx+l.turbulence*jitter*math.sin(a*math.pi*2)*elapsed)
            py=y+size*dy
            # emitter gravity contributes to the particle path, relative to emitter.
            px+=size*l.gravity[0]*elapsed*elapsed*.5
            py+=size*l.gravity[1]*elapsed*elapsed*.5
            q=max(1,round(r*rng.uniform(.18,.45)*(1-.75*a)))
            k=min(len(l.palette)-1,int((1-a)*len(l.palette)))
            col=color(l,k,alpha*(1-a)**.65)
            if l.trail:
                d.line([(px-dx*size*l.trail,py-dy*size*l.trail),(px,py)],fill=col,width=max(1,q))
            d.ellipse((px-q,py-q,px+q,py+q),fill=col)
    elif l.kind in ("orb","ring"):
        n=len(l.palette)
        for k in range(n):
            rr=max(1,r*(1-k*.66/n))
            box=(x-rr,y-rr,x+rr,y+rr)
            if l.kind=="orb":
                d.ellipse(box,fill=color(l,k,alpha*(.3+.7*(k+1)/n)))
            else:
                # concentric strokes with brighter inward rim
                rr=max(1,r-(k*w/n))
                d.ellipse((x-rr,y-rr,x+rr,y+rr),outline=color(l,k,alpha*(.35+.65*(k+1)/n)),width=max(1,w//n))
    elif l.kind=="arc":
        for k in range(len(l.palette)):
            rr=max(1,r-k*w/len(l.palette))
            start=math.degrees(angle)-l.spread/2
            d.arc((x-rr,y-rr,x+rr,y+rr),start=start,end=start+l.spread,fill=color(l,k,alpha),width=max(1,w//len(l.palette)))
    else:
        length=l.length*size*scale
        dx,dy=math.cos(angle),math.sin(angle)
        points=[]
        for j in range(l.segments+1):
            f=j/l.segments
            off=(rng.uniform(-1,1)*l.turbulence*size*math.sin(math.pi*f)*math.sin(u*math.tau+j*1.7)) if l.kind=="bolt" else 0
            points.append((x+dx*f*length-dy*off,y+dy*f*length+dx*off))
        for k in range(len(l.palette)):
            d.line(points,fill=color(l,k,alpha*(.4+.6*(k+1)/len(l.palette))),width=max(1,round(w*(1-.85*k/len(l.palette)))))
    return im

def render_frame(spec,t,size,only_layer=None):
    if not 0<=t<=1:
        raise ValueError("Time must be normalized 0–1.")
    if only_layer is not None and only_layer not in {l.id for l in spec.layers}:
        raise ValueError("Unknown layer ID.")
    im=Image.new("RGBA",(size,size))
    for i,l in enumerate(spec.layers):
        if only_layer is None or l.id==only_layer:
            im=composite(im,render_layer(l,t,size,spec.seed+i*104729),l.blend)
    return im

def read_effect(ws,asset_id):
    p=ws.file(asset_id,"vfx-source.json")
    if p.stat().st_size>1_000_000:
        raise ValueError("VFX source exceeds size limit.")
    return Effect.model_validate_json(p.read_text(encoding="utf-8"))

def save_effect(ws,spec,size=96,frames=16,fps=None,parent=None):
    fps=fps if fps is not None else max(1,min(60,round(frames/spec.duration)))
    render_options(size,frames,fps=fps)
    if frames<3:
        raise ValueError("Effects require at least 3 frames.")
    images=[render_frame(spec,i/(frames-1),size) for i in range(frames)]
    result=save_clip(ws,images,fps,False,"effect.json",{"kind":"layered","name":spec.name,"parent_asset_id":parent})
    write_json(ws.folder(result["asset_id"])/"vfx-source.json",spec.model_dump(mode="json"))
    result["files"].append(f'{result["asset_id"]}/vfx-source.json')
    return result

def create_effect(ws,spec,size=96,frames=16,fps=None):
    return save_effect(ws,Effect.model_validate(spec),size,frames,fps)

def edit_effect(ws,asset_id,changes=None,upsert=None,remove=None,size=96,frames=16,fps=None):
    spec=read_effect(ws,asset_id)
    changes=changes or {}
    if set(changes)-{"name","seed","duration"}:
        raise ValueError("Only name, seed and duration are top-level editable fields.")
    upsert=upsert or []
    remove=remove or []
    if len(upsert)>16 or len(remove)>16:
        raise ValueError("At most 16 layer edits.")
    layers={l.id:l.model_dump(mode="json") for l in spec.layers}
    ids=[l.get("id") for l in upsert]+remove
    if len(ids)!=len(set(ids)) or any(i not in layers for i in remove):
        raise ValueError("Duplicate or unknown removed layer.")
    for i in remove:
        del layers[i]
    for l in upsert:
        if "id" not in l:
            raise ValueError("Layer edit needs an ID.")
        layers[l["id"]]=Layer.model_validate(layers.get(l["id"],{})|l).model_dump(mode="json")
    revised=Effect.model_validate(spec.model_dump(mode="json")|changes|{"layers":list(layers.values())})
    return save_effect(ws,revised,size,frames,fps,parent=asset_id)

def preview_effect(ws,asset_id,times,size=96,layer_id=None):
    render_options(size)
    if not 1<=len(times)<=8:
        raise ValueError("Choose 1–8 normalized times.")
    spec=read_effect(ws,asset_id)
    images=[render_frame(spec,t,size,layer_id) for t in times]
    buf=io.BytesIO()
    pack(images,min(4,len(images))).save(buf,format="PNG")
    return buf.getvalue()
