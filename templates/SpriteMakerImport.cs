using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

public static class SpriteMakerImport {
    [Serializable] private class Frame { public int x,y,w,h; }
    [Serializable] private class Sheet {
        public string name; public float fps; public bool loop; public Frame[] frames;
    }
    [MenuItem("Assets/Import Sprite Maker Animation", true)]
    static bool CanImport() => Path.GetFileName(AssetDatabase.GetAssetPath(Selection.activeObject)) == "animation.json";

    [MenuItem("Assets/Import Sprite Maker Animation")]
    static void Import() {
        string file = AssetDatabase.GetAssetPath(Selection.activeObject);
        string folder = Path.GetDirectoryName(file).Replace('\\','/');
        Sheet meta = JsonUtility.FromJson<Sheet>(File.ReadAllText(file));
        string path = folder + "/sheet.png";
        var importer = (TextureImporter)AssetImporter.GetAtPath(path);
        importer.textureType = TextureImporterType.Sprite;
        importer.spriteImportMode = SpriteImportMode.Multiple;
        importer.filterMode = FilterMode.Point;
        importer.mipmapEnabled = false;
        importer.npotScale = TextureImporterNPOTScale.None;
        importer.maxTextureSize = 16384;
        importer.textureCompression = TextureImporterCompression.Uncompressed;
        importer.GetSourceTextureWidthAndHeight(out int width, out int height);
        importer.spritesheet = meta.frames.Select((f,i) => new SpriteMetaData {
            name = $"frame_{i:D3}", rect = new Rect(f.x,height-f.y-f.h,f.w,f.h),
            alignment = (int)SpriteAlignment.BottomCenter, pivot = new Vector2(.5f,0)
        }).ToArray();
        importer.SaveAndReimport();
        var sprites = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Sprite>().OrderBy(s=>s.name).ToArray();
        if (sprites.Length != meta.frames.Length) throw new InvalidDataException("Sprite count mismatch");
        var clip = new AnimationClip { frameRate = meta.fps };
        var keys = sprites.Select((s,i) => new ObjectReferenceKeyframe {time=i/meta.fps,value=s}).ToList();
        keys.Add(new ObjectReferenceKeyframe {time=sprites.Length/meta.fps,value=sprites.Last()});
        AnimationUtility.SetObjectReferenceCurve(clip, EditorCurveBinding.PPtrCurve("",typeof(SpriteRenderer),"m_Sprite"), keys.ToArray());
        var settings = AnimationUtility.GetAnimationClipSettings(clip);
        settings.loopTime = meta.loop;
        AnimationUtility.SetAnimationClipSettings(clip,settings);
        AssetDatabase.CreateAsset(clip,AssetDatabase.GenerateUniqueAssetPath(folder+"/"+meta.name+".anim"));
        AssetDatabase.SaveAssets();
    }
}
