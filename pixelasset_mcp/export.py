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
        editor=folder/"Editor"
        editor.mkdir()
        (editor/"PixelAssetImporter.cs").write_text(UNITY_IMPORTER,encoding="utf-8")
        files.append("Editor/PixelAssetImporter.cs")
        guide="Copy folder into Assets, wait for compilation, select export.json in Project and choose Assets/PixelAsset/Build Clip and Prefab. Keep only one copy of the importer script per Unity project."
    write_json(folder/"export.json",{"engine":engine,"source":asset_id,"fps":fps,"loop":bool(m["loop"]),"pixels_per_unit":pixels_per_unit,"frames":files[1:count+1],"instructions":guide})
    files.append("export.json")
    return {"asset_id":out,"engine":engine,"files":[out+"/"+f for f in files],"instructions":guide}


UNITY_IMPORTER = r"""using System;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

public static class PixelAssetImporter
{
    [Serializable] private class Manifest
    {
        public string engine;
        public float fps;
        public bool loop;
        public int pixels_per_unit;
        public string[] frames;
    }

    [MenuItem("Assets/PixelAsset/Build Clip and Prefab")]
    private static void Build()
    {
        string path = AssetDatabase.GetAssetPath(Selection.activeObject);
        if (Path.GetFileName(path) != "export.json")
            throw new InvalidOperationException("Select PixelAsset export.json");
        var m = JsonUtility.FromJson<Manifest>(File.ReadAllText(path));
        if (m == null || m.engine != "unity" || m.frames == null ||
            m.frames.Length < 1 || m.frames.Length > 32 ||
            !(m.fps >= 1 && m.fps <= 60) || m.pixels_per_unit < 1 || m.pixels_per_unit > 1024)
            throw new InvalidOperationException("Invalid PixelAsset manifest");
        string folder = Path.GetDirectoryName(path).Replace('\\', '/');
        var keys = new ObjectReferenceKeyframe[m.frames.Length + 1];
        for (int i = 0; i < m.frames.Length; i++)
        {
            string name = m.frames[i];
            if (name != string.Format("frame_{0:000}.png", i))
                throw new InvalidOperationException("Unexpected frame filename");
            string framePath = folder + "/" + name;
            var importer = AssetImporter.GetAtPath(framePath) as TextureImporter;
            if (importer == null) throw new InvalidOperationException("Missing texture: " + framePath);
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.spritePixelsPerUnit = m.pixels_per_unit;
            importer.filterMode = FilterMode.Point;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.mipmapEnabled = false;
            importer.SaveAndReimport();
            var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(framePath);
            if (sprite == null) throw new InvalidOperationException("Missing sprite");
            keys[i] = new ObjectReferenceKeyframe { time = i / m.fps, value = sprite };
        }
        keys[m.frames.Length] = new ObjectReferenceKeyframe {
            time = m.frames.Length / m.fps, value = keys[m.loop ? 0 : m.frames.Length-1].value
        };
        var clip = new AnimationClip { frameRate = m.fps };
        AnimationUtility.SetObjectReferenceCurve(clip,
            EditorCurveBinding.PPtrCurve("", typeof(SpriteRenderer), "m_Sprite"), keys);
        var settings = AnimationUtility.GetAnimationClipSettings(clip);
        settings.loopTime = m.loop;
        AnimationUtility.SetAnimationClipSettings(clip, settings);
        string clipPath = AssetDatabase.GenerateUniqueAssetPath(folder + "/PixelAsset.anim");
        AssetDatabase.CreateAsset(clip, clipPath);
        var controller = AnimatorController.CreateAnimatorControllerAtPath(
            AssetDatabase.GenerateUniqueAssetPath(folder + "/PixelAsset.controller"));
        var state = controller.layers[0].stateMachine.AddState("Play");
        state.motion = clip;
        controller.layers[0].stateMachine.defaultState = state;
        var go = new GameObject("PixelAsset");
        try {
            go.AddComponent<SpriteRenderer>().sprite = (Sprite)keys[0].value;
            go.AddComponent<Animator>().runtimeAnimatorController = controller;
            PrefabUtility.SaveAsPrefabAsset(go, AssetDatabase.GenerateUniqueAssetPath(folder + "/PixelAsset.prefab"));
        } finally { UnityEngine.Object.DestroyImmediate(go); }
        AssetDatabase.SaveAssets();
    }
}
"""
