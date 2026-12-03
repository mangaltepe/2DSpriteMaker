import json, io, base64, zipfile
from PIL import Image
from studio.pixels import uri, pack
from studio.volume.spec import DNA, Intent, fixture, read_dna
from studio.volume.render import PixelBackend
from studio.volume.motion.plan import Choreography, playback_plan
from studio.volume.motion.presets import PRESETS, make_plan
from studio.volume.art.plan import Art, direct, playback

def result(data):
    return json.dumps(data, ensure_ascii=False)

def dispatch(raw):
    q = json.loads(raw)
    op = q["op"]
    if op == "init":
        return result(dict(presets=PRESETS, dna_schema=DNA.model_json_schema(), motion_schema=Choreography.model_json_schema()))
    if op == "concepts":
        ds = [read_dna(d) for d in q["dna"]] if q.get("dna") is not None else [fixture(i) for i in range(5)]
        if not 1 <= len(ds) <= 5:
            raise ValueError("Choose 1–5 concepts")
        out = []
        for d in ds:
            r = PixelBackend(d)
            im = r.frame(Intent(action="Idle"), 0, (96,96), 32)
            out.append(dict(name=d.name, dna=d.model_dump(mode="json"), image=uri(im)))
        return result(out)
    if op == "render":
        d = read_dna(q["dna"])
        if getattr(d,"rig_type",None) == "static":
            raise ValueError("Static DNA cannot be animated")
        m = Choreography.model_validate(q["score"]) if q.get("score") else make_plan(q["preset"], d)
        # Preset loop behavior is retained; explicit loop closes one-shot motion.
        closed = bool(q["loop"] or m.periodic)
        art = Art(profile=q["style"], exposure="ones")
        motion = playback(direct(m,art),closed)
        renderer = PixelBackend(d)
        size = int(q["size"])
        count = int(q["count"])
        if size not in (64,96,128) or count not in (8,12,16,24,32):
            raise ValueError("Unsupported size or frame count")
        frames = []
        for i in range(count):
            im = renderer.frame(motion, i/max(1,count-int(not closed)), (size,size), float(q["yaw"]), 1)
            if not im.getbbox():
                raise ValueError("Empty rendered frame")
            frames.append(im)
        sheet = pack(frames, min(8,count))
        return result(dict(frames=[uri(f) for f in frames], sheet=uri(sheet), motion=motion.model_dump(mode="json"), loop=closed, size=size, columns=min(8,count)))
    if op == "export":
        clip=q["clip"]
        size=clip["size"]
        cols=clip["columns"]
        count=len(clip["frames"])
        fps=max(1,min(60,int(q["fps"])))
        data=dict(fps=fps,loop=clip["loop"],frames=[dict(x=(i%cols)*size,y=(i//cols)*size,width=size,height=size,duration_ms=1000/fps,pivot=[0.5,0]) for i in range(count)])
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("sheet.png",base64.b64decode(clip["sheet"].split(",")[1]))
            z.writestr("animation.json",json.dumps(data,indent=2))
            z.writestr("character.json",json.dumps(q["dna"],indent=2))
            z.writestr("motion.json",json.dumps(clip["motion"],indent=2))
            for i,f in enumerate(clip["frames"]):
                z.writestr(f"frames/frame_{i:03}.png",base64.b64decode(f.split(",")[1]))
        return result(base64.b64encode(buf.getvalue()).decode())
    raise ValueError("Unknown operation")
