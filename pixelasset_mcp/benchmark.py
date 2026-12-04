"""Reproducible agent benchmark. Technical checks are distinct from human visual scores."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from pydantic import Field
from typing import Literal
from studio.volume.spec import Spec
from .core import Workspace
from .review import inspect_asset, review_asset
from .motion import read_motion
from .vfx import read_effect
from . import __version__

TASKS = {
    "design": {
        "prompt": "Using PixelAsset MCP, create an editable character-dna/2 humanoid, then revise it to add a custom amethyst weapon geometry called amethyst-blade attached to Rhand, with a custom material named amethyst. Save 96x96 character previews. Keep the base design unchanged. Return original and revised asset IDs.",
        "outputs": ["base","revision"],
        "visual_rubric": ["silhouette readability","material and lighting quality","weapon design and integration"]
    },
    "motion": {
        "prompt": "Using PixelAsset MCP, create a 96x96 mage, create an editable Spell casting motion draft, revise the draft to 1.5 seconds and lightning art element, then render 12 frames at 96x96. Preserve the same character DNA, use actual previews and diagnostics if available. Return character, original motion, revised motion and clip asset IDs.",
        "outputs": ["character","draft","revision","clip"],
        "visual_rubric": ["anticipation and release","motion continuity and weight","character identity across frames"]
    },
    "effect": {
        "prompt": "Using PixelAsset MCP, create a 96x96 16-frame layered amethyst nova with at least three distinct primitive kinds including orb, ring and particles. Name the orb layer core, then increase its radius from 0.12 to 0.18 without changing other layers. Return original and revised effect asset IDs.",
        "outputs": ["base","revision"],
        "visual_rubric": ["effect readability","timing and energy","color and layer cohesion"]
    }
}
class Manifest(Spec):
    mode: Literal["scripted","live-agent"]
    client: str=Field(min_length=1,max_length=80)
    model: str=Field(min_length=1,max_length=120)
    tasks: dict[str,dict[str,str]]
    # User-reported measurements only; do not estimate absent metrics.
    elapsed_seconds: float | None=Field(default=None,ge=0)
    tool_calls: int | None=Field(default=None,ge=0)
    notes: str=Field(default="",max_length=2000)

def check(name, passed, detail=""):
    return {"check":name,"pass":bool(passed),"detail":detail}

def image_size(ws,aid,name="preview.png"):
    with Image.open(ws.file(aid,name)) as im:
        return im.size

def digest(ws,aid,name):
    p=ws.file(aid,name)
    if p.stat().st_size>10_000_000:
        raise ValueError("File exceeds benchmark size limit.")
    return hashlib.sha256(p.read_bytes()).hexdigest()

def lineage(ws,aid,name):
    p=ws.file(aid,name)
    if p.stat().st_size>1_000_000:
        raise ValueError("Metadata exceeds benchmark size limit.")
    return json.loads(p.read_text(encoding="utf-8")).get("parent_asset_id")

def design_checks(ws,a):
    b,r=a["base"],a["revision"]
    old,new=ws.dna(b),ws.dna(r)
    before={c.id:c.model_dump(mode="json") for c in old.components} if old.version=="character-dna/2" else {}
    after={c.id:c.model_dump(mode="json") for c in new.components} if new.version=="character-dna/2" else {}
    weapon=after.get("amethyst-blade",{})
    return [
        check("separate editable design revisions",b!=r and bool(before) and bool(after)),
        check("original components preserved",bool(before) and all(after.get(k)==v for k,v in before.items())),
        check("new weapon bound to right hand","amethyst-blade" not in before and weapon.get("attachment")=="Rhand" and weapon.get("material")=="amethyst"),
        check("custom material exists",new.version=="character-dna/2" and "amethyst" in new.materials),
        check("96px previews and nonempty character",all(image_size(ws,x)==(96,96) and not review_asset(ws,x)["empty_frames"] for x in (b,r))),
        check("revision lineage",lineage(ws,r,"design-review.json")==b),
    ]

def motion_checks(ws,a):
    c,d,r,p=(a[k] for k in ("character","draft","revision","clip"))
    _,old=read_motion(ws,d)
    _,new=read_motion(ws,r)
    meta=inspect_asset(ws,p)["animation"]
    review=review_asset(ws,p)
    return [
        check("editable distinct motion revision",d!=r and old.score.action=="Spell casting"),
        check("requested duration and element",new.score.duration==1.5 and new.art.element=="lightning"),
        check("same character DNA",len({digest(ws,x,"character.json") for x in (c,d,r,p)})==1),
        check("requested sprite dimensions and count",meta["frame_count"]==12 and meta["width"]==meta["height"]==96),
        check("nonempty varied frames",not review["empty_frames"] and review["unique_frames"]>=6),
        check("revision and render lineage",lineage(ws,r,"motion-review.json")==d and lineage(ws,p,"motion-review.json")==r),
        check("render preserves revised score",read_motion(ws,p)[1]==new),
    ]

def effect_checks(ws,a):
    b,r=a["base"],a["revision"]
    old,new=read_effect(ws,b),read_effect(ws,r)
    before={l.id:l.model_dump(mode="json") for l in old.layers}
    after={l.id:l.model_dump(mode="json") for l in new.layers}
    kinds={l.kind for l in new.layers}
    old_core=before.get("core",{})
    new_core=after.get("core",{})
    meta=inspect_asset(ws,r)["animation"]
    review=review_asset(ws,r)
    return [
        check("distinct editable revisions",b!=r and lineage(ws,r,"effect.json")==b),
        check("three required primitive kinds",{"orb","ring","particles"}<=kinds),
        check("core radius changed",old_core.get("kind")=="orb" and old_core.get("radius")==.12 and new_core.get("radius")==.18),
        check("only radius changed",set(before)==set(after) and all(after[k]==v for k,v in before.items() if k!="core") and (old_core|{"radius":.18})==new_core),
        check("requested sprite dimensions and count",meta["frame_count"]==16 and meta["width"]==meta["height"]==96),
        check("visible varied frames",len(review["empty_frames"])<16 and review["unique_frames"]>=6),
    ]

EVALUATORS={"design":design_checks,"motion":motion_checks,"effect":effect_checks}
EXPECTED_COUNTS={"design":6,"motion":7,"effect":6}

def evaluate(ws,manifest):
    manifest=Manifest.model_validate(manifest)
    rows=[]
    for task,definition in TASKS.items():
        inputs=manifest.tasks.get(task,{})
        try:
            if set(inputs)!=set(definition["outputs"]):
                raise ValueError("Missing or unexpected output roles.")
            checks=EVALUATORS[task](ws,inputs)
        except (ValueError,OSError,KeyError,TypeError,AttributeError) as exc:
            checks=[check("valid submission",False,str(exc))]
        rows.append({"task":task,"checks":checks,"passed":sum(c["pass"] for c in checks),
            "possible":EXPECTED_COUNTS[task],"visual_rubric":definition["visual_rubric"],
            "visual_score":None})
    total=sum(r["passed"] for r in rows)
    possible=sum(r["possible"] for r in rows)
    return {"benchmark_version":"1","evaluator_version":__version__,"submission":manifest.model_dump(mode="json"),
            "technical_passed":total,"technical_possible":possible,"technical_percent":round(100*total/possible,2),
            "all_passed":total==possible,"tasks":rows,
            "visual_score":None,"limitation":"Technical contract only. Visual quality requires independent human review. Live-agent labels and timings are self-reported."}

def template():
    return {"mode":"live-agent","client":"Codex or Claude Code","model":"record actual model",
            "tasks":{k:{role:"" for role in v["outputs"]} for k,v in TASKS.items()},
            "elapsed_seconds":None,"tool_calls":None,"notes":""}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("tasks")
    sub.add_parser("template")
    e=sub.add_parser("evaluate")
    e.add_argument("--workspace",required=True)
    e.add_argument("--manifest",required=True)
    e.add_argument("--output",required=True)
    e.add_argument("--require-pass",action="store_true")
    args=p.parse_args()
    if args.command=="tasks":
        print(json.dumps(TASKS,indent=2))
    elif args.command=="template":
        print(json.dumps(template(),indent=2))
    else:
        report=evaluate(Workspace(args.workspace),json.loads(Path(args.manifest).read_text(encoding="utf-8")))
        Path(args.output).write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(f'Technical checks: {report["technical_passed"]}/{report["technical_possible"]}; visual score: not evaluated')
        if args.require_pass and not report["all_passed"]:
            raise SystemExit(1)

if __name__=="__main__":
    main()
