const CDN="https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const SOURCE="https://raw.githubusercontent.com/mangaltepe/2DSpriteMaker/d44870809cfd5cce76dc57cc1d9a8702a6b51776/";
const FILES=["studio/__init__.py","studio/pixels.py","studio/volume/__init__.py","studio/volume/art/__init__.py","studio/volume/art/effects.py","studio/volume/art/plan.py","studio/volume/art/pose.py","studio/volume/art/quality.py","studio/volume/art/refinement.py","studio/volume/art/render.py","studio/volume/design/__init__.py","studio/volume/design/geometry.py","studio/volume/design/spec.py","studio/volume/model.py","studio/volume/motion/__init__.py","studio/volume/motion/analysis.py","studio/volume/motion/constraints.py","studio/volume/motion/curves.py","studio/volume/motion/dynamics.py","studio/volume/motion/mechanics.py","studio/volume/motion/plan.py","studio/volume/motion/presets.py","studio/volume/motion/skin.py","studio/volume/motion/solver.py","studio/volume/render.py","studio/volume/rig.py","studio/volume/spec.py"];
let py,dispatch;
async function boot(){
  self.postMessage({progress:"Python motoru yükleniyor"});
  importScripts(CDN+"pyodide.js");
  py=await loadPyodide({indexURL:CDN});
  await py.loadPackage(["numpy","pillow","pydantic"]);
  self.postMessage({progress:"Rig ve render modülleri yükleniyor"});
  await Promise.all(FILES.map(async path=>{
    const r=await fetch(SOURCE+path);
    if(!r.ok)throw Error("Engine source unavailable: "+path);
    const dir=path.slice(0,path.lastIndexOf("/"));
    py.FS.mkdirTree(dir);
    py.FS.writeFile(path,await r.text());
  }));
  const r=await fetch("./browser.py");
  if(!r.ok)throw Error("Browser engine unavailable");
  py.runPython(await r.text());
  dispatch=py.globals.get("dispatch");
}
const ready=boot();
self.onmessage=async ({data})=>{
  try{await ready; const result=JSON.parse(dispatch(JSON.stringify(data.payload)));self.postMessage({id:data.id,result});}
  catch(e){self.postMessage({id:data.id,error:String(e.message||e).slice(-1200)});}
};
