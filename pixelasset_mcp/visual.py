"""Read-only visual feedback for host-model-directed refinement."""
import json
import numpy as np
from PIL import Image
from .design import get_design


def load_preview(ws, asset_id):
    with Image.open(ws.file(asset_id,"preview.png")) as im:
        if im.width*im.height>262144:
            raise ValueError("Preview exceeds pixel budget")
        return im.convert("RGBA")


def diagnostics(im):
    a=np.asarray(im)
    mask=a[:,:,3]>0
    rgb=a[:,:,:3].astype(float)
    lum=rgb @ np.array([.2126,.7152,.0722])
    horizontal=mask[:,1:] & mask[:,:-1]
    vertical=mask[1:,:] & mask[:-1,:]
    edges=np.concatenate((abs(np.diff(lum,axis=1))[horizontal],abs(np.diff(lum,axis=0))[vertical]))
    return {"size":list(im.size),"bbox":im.getchannel("A").getbbox(),
            "coverage":float(mask.mean()),"visible_colors":int(len(np.unique(a[mask,:3],axis=0))),
            "mean_luminance":float(lum[mask].mean()) if mask.any() else None,
            "mean_neighbor_contrast":float(edges.mean()) if edges.size else None}


def inspect_visual(ws,asset_id):
    im=load_preview(ws,asset_id)
    d=get_design(ws,asset_id)
    p=ws.file(asset_id,"design-review.json")
    if p.stat().st_size>1000000:
        raise ValueError("Review exceeds metadata budget")
    meta=json.loads(p.read_text(encoding="utf-8"))
    return {"asset_id":asset_id,"metrics":diagnostics(im),"render":meta,
            "components":[{"id":c.id,"material":c.material,"visible":c.visible,"locked":c.locked} for c in d.components],
            "limitation":"Technical diagnostics, not aesthetic judgments. Inspect actual image before refinement."}


def compare_designs(ws,before,after):
    a,b=load_preview(ws,before),load_preview(ws,after)
    da,db=get_design(ws,before),get_design(ws,after)
    old={c.id:c.model_dump(mode="json") for c in da.components}
    new={c.id:c.model_dump(mode="json") for c in db.components}
    ma,mb=diagnostics(a),diagnostics(b)
    return {"before":before,"after":after,"metrics_before":ma,"metrics_after":mb,
            "added":sorted(new.keys()-old.keys()),"removed":sorted(old.keys()-new.keys()),
            "changed":sorted(k for k in old.keys() & new.keys() if old[k]!=new[k]),
            "materials_changed":sorted(k for k in da.materials.keys() | db.materials.keys() if da.materials.get(k)!=db.materials.get(k)),
            "pixel_difference":float(np.any(np.asarray(a)!=np.asarray(b),axis=2).mean()) if a.size==b.size else None,
            "limitation":"Pixel differences depend on camera and resolution; they do not measure improvement."}


def crop_preview(ws,asset_id,box,zoom=3):
    im=load_preview(ws,asset_id)
    x0,y0,x1,y1=box
    if not (0<=x0<x1<=im.width and 0<=y0<y1<=im.height and 1<=zoom<=4):
        raise ValueError("Crop must lie within preview; zoom must be 1–4")
    return im.crop(box).resize(((x1-x0)*zoom,(y1-y0)*zoom),Image.Resampling.NEAREST)


def region_components(ws,asset_id,box=None):
    """Re-render the saved preview camera and map visible pixels to component IDs."""
    from studio.volume.render import PixelBackend
    from studio.volume.spec import Intent
    d=get_design(ws,asset_id)
    meta=inspect_visual(ws,asset_id)["render"]
    size=int(meta["size"])
    yaw=float(meta["camera_yaw"])
    if not 16<=size<=256 or not np.isfinite(yaw):
        raise ValueError("Invalid saved camera")
    mapping={}
    PixelBackend(d).frame(Intent(action="Idle"),0,(size,size),yaw,component_map=mapping)
    ids=mapping["ids"]
    if box is None:
        box=(0,0,size,size)
    x0,y0,x1,y1=box
    if not (0<=x0<x1<=size and 0<=y0<y1<=size):
        raise ValueError("Region outside preview")
    region=ids[y0:y1,x0:x1]
    rows=[]
    for i,name in enumerate(mapping["names"]):
        ys,xs=np.where(region==i)
        if len(xs):
            rows.append({"component_id":name,"pixels":int(len(xs)),
                         "bbox":[int(xs.min()+x0),int(ys.min()+y0),int(xs.max()+x0+1),int(ys.max()+y0+1)]})
    rows.sort(key=lambda r:r["pixels"],reverse=True)
    return {"asset_id":asset_id,"box":list(box),"components":rows,
            "background_pixels":int((region<0).sum()),
            "limitation":"Visible frontmost geometry only; occluded components are not identified."}
