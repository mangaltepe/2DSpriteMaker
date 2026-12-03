import asyncio
import hashlib
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Literal, Annotated
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import Field
from .geometry import Model, Character, Direction
from .designs import character, PRESETS
from .engines import ENGINES, design_from_source
from .providers import OpenAI, Mock
from .pixels import decode, uri, normalized
from .exporting import bundle
from .volume.design import workflow as atelier
from .volume.design.spec import DesignDNA, Component, Pigment, Name as ComponentName
from .volume.engine import design_sheet
from .volume.spec import DNA, Profile
from .volume.motion.plan import Choreography, Controls
from .volume.art.plan import Art
from .volume.motion.presets import PRESETS as ORGANIC_PRESETS

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("SPRITE_DB", ROOT / "data/studio.sqlite"))
DB.parent.mkdir(parents=True, exist_ok=True)


def db():
    return sqlite3.connect(DB)


with db() as conn:
    conn.execute(
        "create table if not exists projects (id text primary key, owner text, updated real, doc text)"
    )
app = FastAPI(title="2D Sprite Maker", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
keys = {}
jobs = {}
active = {}


@app.middleware("http")
async def privacy(req, call):
    if req.method == "POST":
        if req.headers.get("x-studio") != "1":
            return JSONResponse({"detail": "Studio request required"}, 403)
        try:
            length = int(req.headers.get("content-length", "-1"))
        except ValueError:
            length = -1
        if not 0 <= length <= 12_000_000:
            return JSONResponse({"detail": "Request exceeds size limit"}, 413)
    token = req.cookies.get("sprite_session", "")
    new = len(token) != 64 or not all(c in "abcdef0123456789" for c in token)
    if new:
        token = secrets.token_hex(32)
    req.state.owner = hashlib.sha256(token.encode()).hexdigest()
    res = await call(req)
    if new:
        res.set_cookie(
            "sprite_session",
            token,
            httponly=True,
            samesite="strict",
            secure=os.getenv("SPRITE_HTTPS") == "1",
            max_age=86400 * 90,
        )
    res.headers["Cache-Control"] = "no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Referrer-Policy"] = "no-referrer"
    return res


@app.exception_handler(RequestValidationError)
async def invalid(req, e):
    return JSONResponse(
        {"detail": "Invalid input. Check field values and resource limits."}, 422
    )


@app.exception_handler(ValueError)
async def bad(req, e):
    return JSONResponse({"detail": "Invalid geometry, image, or animation input."}, 422)


def save(owner, p):
    with db() as c:
        c.execute(
            "insert or replace into projects values(?,?,?,?)",
            (p["id"], owner, time.time(), json.dumps(p)),
        )


def get(owner, pid):
    with db() as c:
        row = c.execute(
            "select doc from projects where owner=? and id=?", (owner, pid)
        ).fetchone()
    if not row:
        raise HTTPException(404, "Project not found")
    return json.loads(row[0])


def writable(req, pid):
    p = get(req.state.owner, pid)
    if pid in active:
        raise HTTPException(409, "Wait for the active generation job")
    return p


def new_project(owner, name, demo=False):
    p = dict(
        id=secrets.token_hex(12),
        name=name,
        created=time.time(),
        engine="Rig engine",
        concepts=[],
        master=None,
        animations=[],
        brief="",
        provider="Mock",
    )
    if demo:
        p.update(
            brief="A woodland guardian with a moss-green hood, a weathered cloak and a silver blade.",
            concepts=[design_from_source(character(i), (48, 48)) for i in range(5)],
        )
    save(owner, p)
    return p


class Name(Model):
    name: str = Field(min_length=1, max_length=80)


class Cred(Model):
    key: str = Field(max_length=512)


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


@app.get("/api/home")
async def dashboard(req: Request):
    owner = req.state.owner
    with db() as c:
        rows = c.execute(
            "select id,json_extract(doc,'$.name') from projects where owner=? order by updated desc",
            (owner,),
        ).fetchall()
    if not rows:
        p = new_project(owner, "Woodland Chronicles", True)
        rows = [(p["id"], p["name"])]
    return dict(
        projects=rows,
        key=bool(session_key(owner)),
        presets=PRESETS,
        organic_presets=ORGANIC_PRESETS,
    )


@app.post("/api/projects")
async def create(req: Request, b: Name):
    return new_project(req.state.owner, b.name)


@app.get("/api/projects/{pid}")
async def project(req: Request, pid: str):
    return get(req.state.owner, pid)


def session_key(owner):
    entry = keys.get(owner)
    if entry and entry[1] > time.monotonic():
        return entry[0]
    keys.pop(owner, None)
    return ""


@app.post("/api/key")
async def auth(req: Request, b: Cred):
    if b.key and (not b.key.startswith("sk-") or len(b.key.strip()) < 20):
        raise HTTPException(422, "Enter an OpenAI API key")
    if b.key:
        import httpx

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                result = await client.get(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": "Bearer " + b.key.strip()},
                )
            if not result.is_success:
                raise HTTPException(
                    400, f"OpenAI key check returned HTTP {result.status_code}"
                )
        except httpx.HTTPError:
            raise HTTPException(502, "Could not reach OpenAI for key validation")
        keys[req.state.owner] = (b.key.strip(), time.monotonic() + 3600)
        asyncio.get_running_loop().call_later(3601, session_key, req.state.owner)
    else:
        keys.pop(req.state.owner, None)
    return {"configured": bool(b.key)}


Dimension = Annotated[int, Field(ge=16, le=256)]


class Generation(Model):
    action: Literal[
        "design",
        "animate",
        "regenerate",
        "resample",
        "advance",
        "complete",
        "component",
    ]
    generative_design: bool = False
    revision: int | None = Field(default=None, ge=0)
    component_id: ComponentName | None = None
    instruction: str = Field(default="", max_length=1200)
    engine: Literal["Rig engine", "Image engine", "Volumetric engine"] = "Rig engine"
    provider: Literal["Mock", "OpenAI"] = "Mock"
    brief: str = Field(min_length=1, max_length=2500)
    refs: list[str] = Field(default_factory=list, max_length=3)
    index: int | None = Field(default=None, ge=0, le=63)
    animation: int = Field(default=0, ge=0)
    size: tuple[Dimension, Dimension] = (48, 48)
    preset: str = Field(default="Idle", max_length=60)
    fps: float = Field(default=12, ge=1, le=60)
    count: int = Field(default=8, ge=1, le=64)
    direction: Direction = "Front"
    camera_yaw: float | None = Field(default=None, ge=-180, le=180)
    artistic: Art | None = None
    artistic_enabled: bool | None = None
    score: Choreography | None = None
    motion_controls: Controls | None = None
    profile: Profile = "Stylized RPG"
    intensity: float = Field(default=1, ge=0, le=2)
    loop: bool = True
    budget: float = Field(default=10, ge=0.01, le=100)
    colors: Literal[0, 8, 16, 32] = 0
    iterations: int = Field(default=0, ge=0, le=2)
    limit: int = Field(default=12, ge=1, le=128)


@app.post("/api/projects/{pid}/jobs")
async def generate(req: Request, pid: str, b: Generation):
    owner = req.state.owner
    p = writable(req, pid)
    if len(active) >= int(os.getenv("SPRITE_JOBS", "3")):
        raise HTTPException(429, "Studio is busy. Try again shortly.")
    original = None
    if b.action == "resample":
        if b.animation >= len(p["animations"]) or not p["animations"][b.animation][
            "master"
        ].get("dna"):
            raise HTTPException(400, "Select a volumetric clip to resample")
        original = p["animations"][b.animation]
    if not original and b.provider == "OpenAI" and not session_key(owner):
        raise HTTPException(400, "Add your API key in Settings first.")
    provider = (
        Mock()
        if original or b.provider == "Mock"
        else OpenAI(session_key(owner), b.limit, b.budget)
    )
    refs = [uri(normalized(decode(v), (512, 512))) for v in b.refs]
    if (
        b.action == "design"
        and b.index is not None
        and (b.index >= len(p["concepts"]) or b.engine != p["engine"])
    ):
        raise HTTPException(400, "Select a design from this engine first.")
    if b.action == "design" and b.index is not None:
        selected = p["concepts"][b.index]
        if any(
            part.get("locked")
            for part in (selected.get("dna") or {}).get("components", [])
        ):
            raise HTTPException(
                409, "Unlock this concept's components before replacing it"
            )
    developing = b.action in ("advance", "complete", "component")
    if developing:
        if (
            b.index is None
            or b.index >= len(p["concepts"])
            or "history" not in p["concepts"][b.index]
        ):
            raise HTTPException(400, "Select a V5 concept")
        concept = p["concepts"][b.index]
        if b.revision != concept["revision"]:
            raise HTTPException(409, "Reload the current design revision")
        if b.action == "component" and not b.component_id:
            raise HTTPException(400, "Select a component")
        if b.action != "component" and concept["stage"] >= len(atelier.STAGES):
            raise HTTPException(400, "Design stages are complete")
    elif b.action != "design":
        if not p["master"]:
            raise HTTPException(
                400, "Lock a master character in Character Studio first."
            )
        source_master = (
            original["master"]
            if original
            else p["animations"][b.animation]["master"]
            if b.action == "regenerate" and b.animation < len(p["animations"])
            else p["master"]
        )
        if (source_master.get("dna") or {}).get("rig_type") == "static":
            raise HTTPException(
                400,
                "This skeleton supports static views only. Organic actions require humanoid joint roles.",
            )
    jid = secrets.token_hex(12)
    for old in list(jobs):
        if jobs[old]["status"] != "running" and jobs[old]["at"] < time.time() - 3600:
            jobs.pop(old)
    job = jobs[jid] = dict(
        owner=owner, status="running", progress="Starting", at=time.time()
    )
    active[pid] = jid

    async def run():
        s = b.model_dump()
        if b.artistic is not None:
            s["artistic"] = b.artistic.model_dump(exclude_unset=True)
        if b.motion_controls is not None:
            s["motion_controls"] = b.motion_controls.model_dump(exclude_unset=True)
        try:
            if developing:
                concept = p["concepts"][b.index]
                remaining = (
                    len(atelier.STAGES) - concept["stage"]
                    if b.action == "complete"
                    else 1
                )
                for _ in range(remaining):
                    step = (
                        "component"
                        if b.action == "component"
                        else atelier.STAGES[concept["stage"]]
                    )
                    job["progress"] = "Designing " + step
                    concept = await atelier.advance(
                        provider,
                        concept,
                        concept["provenance"]["brief"],
                        [
                            p["design_images"][key]
                            for key in concept.get("references", [])
                        ],
                        b.component_id if b.action == "component" else None,
                        b.instruction,
                        b.iterations,
                    )
                    p["concepts"][b.index] = concept
                    p["last_job"] = {
                        "provider": b.provider,
                        "requests": provider.calls,
                        "usage": provider.usage,
                        "reserved_usd": getattr(provider, "reserved", 0),
                    }
                    save(owner, p)
            elif (
                b.action == "design"
                and b.engine == "Volumetric engine"
                and (
                    b.generative_design
                    or b.index is not None
                    and "history" in p["concepts"][b.index]
                )
            ):
                job["progress"] = "Directing concept silhouettes"
                previous = p["concepts"]
                revision = (
                    previous[b.index].get("generation", 0) + 1
                    if b.index is not None
                    else 0
                )
                images = refs or (
                    [
                        p["design_images"][key]
                        for key in previous[b.index].get("references", [])
                    ]
                    if b.index is not None
                    else []
                )
                context_images = images + (
                    [previous[b.index]["views"][0]] if b.index is not None else []
                )
                fresh = await atelier.concepts(
                    provider,
                    b.brief,
                    context_images,
                    b.size,
                    b.profile,
                    b.index,
                    [c["name"] for c in previous],
                    revision,
                )
                if b.index is not None:
                    atelier.check_silhouettes(
                        [v for i, v in enumerate(previous) if i != b.index] + fresh
                    )
                reference_store = p.setdefault("design_images", {})
                image_ids = []
                for image in images:
                    digest = hashlib.sha256(image.encode()).hexdigest()
                    reference_store[digest] = image
                    image_ids.append(digest)
                for c in fresh:
                    c.update(
                        revision=time.time_ns() // 1000,
                        generation=revision,
                        references=image_ids,
                        provenance={"provider": b.provider, "brief": b.brief},
                    )
                if b.index is None:
                    p["concepts"] = fresh
                else:
                    p["concepts"][b.index] = fresh[0]
                used = {
                    key
                    for concept in p["concepts"]
                    for key in concept.get("references", [])
                }
                p["design_images"] = {k: reference_store[k] for k in used}
                p.update(engine=b.engine, brief=b.brief, provider=b.provider)
            elif b.action == "design":
                engine = ENGINES[b.engine]
                designs = p["concepts"][:] if b.index is not None else []
                for i in [b.index] if b.index is not None else range(5):
                    job["progress"] = f"Drawing concept {i + 1} of 5"
                    await asyncio.sleep(0.02)
                    concept = await engine.design(
                        provider,
                        i,
                        b.brief,
                        ([p["concepts"][i]["views"][0]] + refs)
                        if b.index is not None
                        else refs,
                        s,
                        [v["name"] for v in designs],
                    )
                    concept["provenance"] = {"provider": b.provider, "brief": b.brief}
                    if b.index is None:
                        designs.append(concept)
                    else:
                        designs[i] = concept
                if b.index is None:
                    p.pop("design_images", None)
                p.update(
                    concepts=designs,
                    brief=b.brief,
                    engine=b.engine,
                    provider=b.provider,
                )
            elif b.action in ("animate", "resample"):
                master = p["master"]
                job["progress"] = "Rendering animation"
                if original:
                    master = original["master"]
                    frames, m, notes = await ENGINES["Volumetric engine"].resample(
                        original, s
                    )
                else:
                    frames, m, notes = await ENGINES[master["engine"]].animate(
                        provider, master, b.brief, s
                    )
                if len(frames) != b.count or any(not f.getbbox() for f in frames):
                    raise ValueError("Frame validation failed")
                p["animations"].append(
                    dict(
                        name=original["name"]
                        if original
                        else b.preset
                        if b.preset != "Custom"
                        else b.brief[:50],
                        brief=original["brief"] if original else b.brief,
                        frames=[uri(f) for f in frames],
                        motion=m,
                        master=master,
                        critique=notes,
                        provider=original["provider"] if original else b.provider,
                        created=time.time(),
                        timeline=list(range(b.count)),
                        **{
                            k: s[k]
                            for k in (
                                "fps",
                                "loop",
                                "direction",
                                "camera_yaw",
                                "size",
                                "intensity",
                                "count",
                                "colors",
                            )
                        },
                    )
                )
            else:
                a = p["animations"][b.animation]
                idx = b.index
                if idx is None or idx >= len(a["frames"]):
                    raise ValueError("Invalid frame")
                master = a["master"]
                s.update(
                    {
                        k: a[k]
                        for k in (
                            "fps",
                            "loop",
                            "direction",
                            "size",
                            "intensity",
                            "count",
                        )
                    }
                )
                s["camera_yaw"] = a.get("camera_yaw")
                at = a["timeline"][idx]
                if master["engine"] == "Image engine":
                    frame = await ENGINES["Image engine"].frame(
                        provider, master, b.brief, s, at
                    )
                else:
                    frames, m, _ = await ENGINES[master["engine"]].animate(
                        provider, master, b.brief, s
                    )
                    frame = frames[at]
                    a.setdefault("overrides", {})[str(at)] = m
                a["review"] = "Draft"
                a["frames"][idx] = uri(frame)
            p["last_job"] = {
                "provider": "Local resample" if original else b.provider,
                "requests": provider.calls,
                "usage": provider.usage,
                "reserved_usd": getattr(provider, "reserved", 0),
            }
            save(owner, p)
            job["status"] = "done"
        except asyncio.CancelledError:
            job["status"] = "cancelled"
        except Exception as exc:
            from .providers import ProviderError

            job.update(
                status="failed",
                error=str(exc)
                if isinstance(exc, ProviderError)
                else "Generation failed validation. Check inputs or retry the provider.",
            )
        finally:
            active.pop(pid, None)
            job.update(requests=provider.calls, usage=provider.usage)

    job["task"] = asyncio.create_task(run())
    return {"id": jid}


def owned_job(req, jid):
    j = jobs.get(jid)
    if not j or j["owner"] != req.state.owner:
        raise HTTPException(404, "Job not found")
    return j


@app.get("/api/jobs/{jid}")
async def poll(req: Request, jid: str):
    return {
        k: v for k, v in owned_job(req, jid).items() if k not in ("owner", "task", "at")
    }


@app.post("/api/jobs/{jid}/cancel")
async def cancel(req: Request, jid: str):
    j = owned_job(req, jid)
    if j["status"] == "running":
        j["task"].cancel()
    return {"ok": True}


class Select(Model):
    index: int = Field(ge=0, le=4)


@app.post("/api/projects/{pid}/lock")
async def lock(req: Request, pid: str, b: Select):
    p = writable(req, pid)
    if b.index >= len(p["concepts"]):
        raise HTTPException(400, "Design unavailable")
    p["master"] = dict(
        **{
            key: value
            for key, value in p["concepts"][b.index].items()
            if key not in ("history", "checkpoints", "references")
        },
        engine=p["engine"],
        provider=p["concepts"][b.index].get("provenance", p)["provider"],
        brief=p["concepts"][b.index].get("provenance", p)["brief"],
    )
    save(req.state.owner, p)
    return p


class Edit(Model):
    index: int = Field(ge=0, le=4)
    source: Character


@app.post("/api/projects/{pid}/edit")
async def edit(req: Request, pid: str, b: Edit):
    p = writable(req, pid)
    if b.index >= len(p["concepts"]) or p["engine"] != "Rig engine":
        raise HTTPException(400, "Select procedural geometry")
    size = decode(p["concepts"][b.index]["views"][0]).size
    p["concepts"][b.index].update(design_from_source(b.source, size))
    save(req.state.owner, p)
    return p


class FrameEdit(Model):
    frame: int = Field(ge=0, le=63)
    image: str | None = None


@app.post("/api/projects/{pid}/frames/{aidx}")
async def editframe(req: Request, pid: str, aidx: int, b: FrameEdit):
    p = writable(req, pid)
    if not 0 <= aidx < len(p["animations"]):
        raise HTTPException(404)
    a = p["animations"][aidx]
    if b.frame >= len(a["frames"]):
        raise HTTPException(400, "Invalid frame")
    a["review"] = "Draft"
    if b.image:
        a["frames"][b.frame] = uri(normalized(decode(b.image), a["size"]))
        a.setdefault("replacements", []).append(a["timeline"][b.frame])
    elif len(a["frames"]) > 1:
        a["frames"].pop(b.frame)
        a["timeline"].pop(b.frame)
    else:
        raise HTTPException(400, "Keep at least one frame")
    save(req.state.owner, p)
    return p


@app.get("/api/projects/{pid}/export/{idx}")
async def export(
    req: Request,
    pid: str,
    idx: int,
    layout: Literal["Horizontal", "Vertical", "Grid"] = "Grid",
    columns: int = 4,
    modular: bool = False,
    artistic_passes: bool = False,
    target: Literal["Sprite pack", "Unity", "Godot"] = "Sprite pack",
):
    p = get(req.state.owner, pid)
    if not 0 <= idx < len(p["animations"]):
        raise HTTPException(404, "Animation not found")
    a = p["animations"][idx]
    args = (a, a["master"], layout, columns, target, modular, artistic_passes)
    if artistic_passes:
        if inspection_slots.locked():
            raise HTTPException(429, "Render slots are busy")
        async with inspection_slots:
            archive = await asyncio.to_thread(bundle, *args)
    else:
        archive = await asyncio.to_thread(bundle, *args)
    return Response(
        archive,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="sprite-maker.zip"'},
    )


class Review(Model):
    status: Literal["Approved", "Rejected", "Draft"]


@app.post("/api/projects/{pid}/review/{idx}")
async def review(req: Request, pid: str, idx: int, b: Review):
    p = writable(req, pid)
    if not 0 <= idx < len(p["animations"]):
        raise HTTPException(404, "Animation not found")
    p["animations"][idx]["review"] = b.status
    save(req.state.owner, p)
    return p


class VolumeEdit(Model):
    index: int = Field(ge=0, le=4)
    dna: DNA


@app.post("/api/projects/{pid}/volume")
async def edit_volume(req: Request, pid: str, b: VolumeEdit):
    p = writable(req, pid)
    if p["engine"] != "Volumetric engine" or b.index >= len(p["concepts"]):
        raise HTTPException(400, "Select a volumetric concept")
    concept = p["concepts"][b.index]
    if "history" in concept:
        raise HTTPException(400, "Use the V5 component editor")
    concept.update(design_sheet(b.dna, tuple(concept["size"])))
    save(req.state.owner, p)
    return p


inspection_slots = asyncio.Semaphore(max(1, int(os.getenv("SPRITE_JOBS", "3"))))


@app.get("/api/projects/{pid}/inspection/{idx}")
async def inspection(req: Request, pid: str, idx: int):
    from .volume.motion.inspection import inspect_clip

    project = get(req.state.owner, pid)
    if not 0 <= idx < len(project["animations"]):
        raise HTTPException(404, "Clip not found")
    clip = project["animations"][idx]
    if (clip.get("motion") or {}).get("version") != "organic/1":
        raise HTTPException(400, "Select an organic clip")
    if inspection_slots.locked():
        raise HTTPException(429, "Motion inspection is busy. Try again shortly.")
    async with inspection_slots:
        return await asyncio.to_thread(inspect_clip, clip)


@app.get("/api/projects/{pid}/art-pass/{idx}")
async def art_pass(
    req: Request,
    pid: str,
    idx: int,
    layer: Literal[
        "V2",
        "V3",
        "character",
        "character-lit",
        "shadow",
        "emissive",
        "trail",
        "particles",
        "effects",
        "body-anatomy",
        "body-face",
        "body-hair",
        "body-clothes",
        "body-armor",
        "body-cape",
        "body-equipment",
        "body-ornament",
    ],
):
    from .volume.art.export import plates
    from .volume.art.render import composite

    project = get(req.state.owner, pid)
    if not 0 <= idx < len(project["animations"]):
        raise HTTPException(404, "Clip not found")
    clip = project["animations"][idx]
    if (clip.get("motion") or {}).get("version") != "artistic-motion/1":
        raise HTTPException(400, "Select an artistic clip")
    if inspection_slots.locked():
        raise HTTPException(429, "Preview is busy")

    def preview():
        result = []
        for row in plates(clip, layer if layer in ("V2", "V3") else None):
            if layer == "effects":
                im = composite(row, ("trail", "particles"))
            elif layer == "character-lit":
                im = composite(row, ("character", "emissive"))
            else:
                im = row["character" if layer in ("V2", "V3") else layer]
            result.append(uri(im))
        return result

    async with inspection_slots:
        try:
            return await asyncio.to_thread(preview)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc


class DesignEdit(Select):
    revision: int = Field(ge=0)
    action: Literal[
        "add",
        "remove",
        "pigment",
        "replace",
        "visibility",
        "lock",
        "undo",
        "redo",
        "checkpoint",
    ]
    component_id: ComponentName | None = None
    component: Component | None = None
    pigment: Pigment | None = None
    checkpoint: int | None = Field(default=None, ge=0, le=len(atelier.STAGES))


@app.post("/api/projects/{pid}/design-edit")
async def edit_design(req: Request, pid: str, b: DesignEdit):
    p = writable(req, pid)
    if b.index >= len(p["concepts"]) or "history" not in p["concepts"][b.index]:
        raise HTTPException(400, "Select a V5 concept")
    c = p["concepts"][b.index]
    if c["revision"] != b.revision:
        raise HTTPException(409, "Reload the current design revision")
    try:
        if b.action in ("undo", "redo"):
            c = atelier.restore(c, -1 if b.action == "undo" else 1)
        elif b.action == "checkpoint":
            state = c["checkpoints"].get(str(b.checkpoint))
            if state is None:
                raise ValueError("Unavailable stage checkpoint")
            c = atelier.revise(
                c,
                DesignDNA.model_validate(state["dna"]),
                state["stage"],
                "Editor",
                "Restored stage " + str(state["stage"]),
                state.get("size", c["target_size"]),
                record_stage=False,
            )
        else:
            d = DesignDNA.model_validate(c["dna"])
            item = next(
                (part for part in d.components if part.id == b.component_id), None
            )
            if b.action == "add":
                if not b.component or any(c.id == b.component.id for c in d.components):
                    raise ValueError("Give the new component a unique ID")
                d = atelier.apply_patch(d, atelier.Patch(upsert=[b.component]))
            elif b.action == "pigment":
                if not b.pigment or not b.component_id:
                    raise ValueError("Supply the pigment definition and name")
                d = atelier.apply_patch(
                    d, atelier.Patch(materials={b.component_id: b.pigment})
                )
            elif not item:
                raise ValueError("Unknown component")
            elif b.action == "remove":
                d = atelier.apply_patch(d, atelier.Patch(remove=[item.id]))
            elif b.action == "lock":
                if item.id in atelier.protected(d) and not item.locked:
                    raise ValueError("A related component is locked")
                parts = [
                    part
                    if part.id != item.id
                    else item.model_copy(update={"locked": not item.locked})
                    for part in d.components
                ]
                d = DesignDNA.model_validate(d.model_dump() | {"components": parts})
            else:
                replacement = (
                    item.model_copy(update={"visible": not item.visible})
                    if b.action == "visibility"
                    else b.component
                )
                if not replacement:
                    raise ValueError("Supply component geometry")
                d = atelier.apply_patch(d, atelier.Patch(upsert=[replacement]), item.id)
            c = atelier.revise(
                c,
                d,
                c["stage"],
                "Editor",
                b.action + " " + (b.component_id or b.component.id),
                c["target_size"],
            )
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:400]) from exc
    p["concepts"][b.index] = c
    save(req.state.owner, p)
    return p


@app.get("/api/projects/{pid}/design/{idx}/export")
async def export_design(req: Request, pid: str, idx: int):
    from .exporting import design_bundle

    project = get(req.state.owner, pid)
    if (
        not 0 <= idx < len(project["concepts"])
        or "history" not in project["concepts"][idx]
    ):
        raise HTTPException(404, "Design not found")
    if inspection_slots.locked():
        raise HTTPException(429, "Render slots are busy")
    async with inspection_slots:
        archive = await asyncio.to_thread(design_bundle, project["concepts"][idx])
    return Response(
        archive,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="character-design.zip"'},
    )
