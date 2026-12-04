"""Inspect existing workspace assets without invoking a model or mutating source files."""
import json
from PIL import Image
from .core import FILE_NAMES

def inspect_asset(ws, asset_id):
    folder = ws.folder(asset_id)
    names = [name for name in FILE_NAMES if (folder/name).is_file() and not (folder/name).is_symlink()]
    kind = "effect" if "effect.json" in names else "animation" if "animation.json" in names else "motion" if "motion-draft.json" in names else "character"
    result = {"asset_id": asset_id, "kind": kind, "files": [f"{asset_id}/{n}" for n in names]}
    if "character.json" in names:
        result["name"] = ws.dna(asset_id).name
    if "animation.json" in names:
        p = ws.file(asset_id, "animation.json")
        if p.stat().st_size > 1000000:
            raise ValueError("Animation metadata exceeds size limit.")
        meta = json.loads(p.read_text(encoding="utf-8"))
        result["animation"] = {k: meta[k] for k in ("fps","loop","frame_count","width","height","columns")}
    return result

def list_assets(ws, limit=30):
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    rows = []
    for path in sorted(ws.root.iterdir(), key=lambda p:p.name):
        try:
            row = inspect_asset(ws, path.name)
            if "preview.png" not in [name.rsplit("/",1)[-1] for name in row["files"]]:
                continue
            rows.append(row)
        except (ValueError, OSError, KeyError, TypeError):
            continue
        if len(rows) >= limit:
            break
    return {"assets":rows,"limit":limit}

def review_asset(ws, asset_id):
    """Report measurable image properties; never claim an aesthetic score."""
    asset = inspect_asset(ws, asset_id)
    file = "sheet.png" if asset["kind"] in ("animation","effect") else "preview.png"
    with Image.open(ws.file(asset_id, file)) as source:
        if source.width * source.height > 8_388_608:
            raise ValueError("Image exceeds review pixel budget.")
        image = source.convert("RGBA")
    if file == "sheet.png":
        meta = asset["animation"]
        w,h,cols,n = (meta[k] for k in ("width","height","columns","frame_count"))
        if not 1 <= n <= 32 or not 1 <= cols <= 8 or not 1 <= w <= 256 or not 1 <= h <= 256:
            raise ValueError("Invalid animation dimensions.")
        if image.width < cols*w or image.height < ((n+cols-1)//cols)*h:
            raise ValueError("Sprite sheet is smaller than its declared frame layout.")
        frames = [image.crop((i%cols*w,i//cols*h,(i%cols+1)*w,(i//cols+1)*h)) for i in range(n)]
    else:
        frames = [image]
    metrics = []
    for i, im in enumerate(frames):
        alpha = im.getchannel("A")
        bbox = alpha.getbbox()
        occupied = sum(alpha.histogram()[1:])
        metrics.append({"frame":i,"bbox":list(bbox) if bbox else None,
            "coverage":round(occupied/(im.width*im.height),4),
            "touches_canvas":bool(bbox and (bbox[0]==0 or bbox[1]==0 or bbox[2]==im.width or bbox[3]==im.height))})
    warnings = []
    empty = [m["frame"] for m in metrics if m["bbox"] is None]
    if empty and asset["kind"] != "effect":
        warnings.append("Unexpected empty character frames.")
    if any(m["touches_canvas"] for m in metrics):
        warnings.append("Pixels touch canvas edges; inspect for clipping.")
    unique = len({im.tobytes() for im in frames})
    if len(frames)>1 and unique==1:
        warnings.append("Every frame is identical; no visible motion.")
    return {"asset_id":asset_id,"kind":asset["kind"],"frames":len(frames),"unique_frames":unique,
        "empty_frames":empty,"metrics":metrics,"warnings":warnings,
        "limitation":"Pixel diagnostics only. Inspect preview images for aesthetic quality and motion."}
