"""Export rendered clips without executing game-engine code."""
import json
import shutil
from PIL import Image
from .core import write_json

def export_clip(ws, asset_id, engine="godot", pixels_per_unit=100):
    if engine not in ("unity","godot") or not 1<=pixels_per_unit<=1024:
        raise ValueError("Invalid engine or pixels per unit")
    p=ws.file(asset_id,"animation.json")
    if p.stat().st_size>100000:
        raise ValueError("Animation metadata too large")
    m=json.loads(p.read_text(encoding="utf-8"))
    count=int(m["frame_count"])
    fps=float(m["fps"])
    if not 1<=count<=32 or not 1<=fps<=60:
        raise ValueError("Invalid clip")
    sheet=ws.file(asset_id,"sheet.png")
    with Image.open(sheet) as im:
        if im.width*im.height>32*256*256:
            raise ValueError("Sheet exceeds budget")
        frames=[]
        for f in m["frames"]:
            x,y,w,h=(int(f[k]) for k in ("x","y","width","height"))
            if not (0<=x<x+w<=im.width and 0<=y<y+h<=im.height and 1<=w<=256 and 1<=h<=256):
                raise ValueError("Invalid frame rectangle")
            frames.append(im.crop((x,y,x+w,y+h)).convert("RGBA"))
    if len(frames)!=count:
        raise ValueError("Frame count mismatch")
    out,folder=ws.new()
    shutil.copyfile(sheet,folder/"sheet.png")
    for i,frame in enumerate(frames):
        frame.save(folder/f"frame_{i:03}.png")
    files=["sheet.png"]+[f"frame_{i:03}.png" for i in range(count)]
    if engine=="godot":
        # Godot 4 resource paths are relative to the resource file.
        lines=[f'[gd_resource type="SpriteFrames" load_steps={count+1} format=3]',""]
        for i in range(count):
            lines.append(f'[ext_resource type="Texture2D" path="./frame_{i:03}.png" id="{i+1}"]')
        entries=", ".join('{"duration": 1.0, "texture": ExtResource("%d")}'%(i+1) for i in range(count))
        lines+=["","[resource]",'animations = [{"frames": ['+entries+'], "loop": '+str(bool(m["loop"])).lower()+', "name": &"default", "speed": '+str(fps)+'}]']
        (folder/"animation.tres").write_text("\n".join(lines),encoding="utf-8")
        files.append("animation.tres")
        guide="Copy folder into res://. Assign animation.tres to AnimatedSprite2D.sprite_frames; set texture_filter to Nearest."
    else:
        guide="Copy folder into Assets. Select frame PNGs, set Texture Type Sprite (2D and UI), Filter Mode Point, Compression None, Pixels Per Unit as specified. Select frames in numeric order and create an Animation clip; set Samples to fps and Loop Time from metadata."
    write_json(folder/"export.json",{"engine":engine,"source":asset_id,"fps":fps,"loop":bool(m["loop"]),"pixels_per_unit":pixels_per_unit,"frames":files[1:count+1],"instructions":guide})
    files.append("export.json")
    return {"asset_id":out,"engine":engine,"files":[out+"/"+f for f in files],"instructions":guide}
