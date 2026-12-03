const $=id=>document.getElementById(id);
const worker=new Worker("./worker.js");
let seq=0, pending=new Map(), engine, concepts=[], selected=0, clip=null, frame=0, timer=null, busy=true, clipDNA=null;
const models={Mock:"",OpenAI:"gpt-4.1",Anthropic:"claude-sonnet-4-6",Gemini:"gemini-2.5-flash",Groq:"llama-3.3-70b-versatile",Ollama:"qwen2.5:7b"};
const info={Mock:"Ücretsiz: sabit karakter DNA'ları ve hareket presetleri.",OpenAI:"OpenAI Chat Completions. Model erişiminize göre değiştirin.",Anthropic:"Claude Messages API. Tarayıcı erişimine izin verilmelidir.",Gemini:"Google Gemini generateContent. Model kimliğini düzenleyebilirsiniz.",Groq:"Groq OpenAI-compatible API. JSON destekleyen model seçin.",Ollama:"127.0.0.1:11434 · Kendi bilgisayarınızda çalışan model; API anahtarı gerekmez."};
worker.onmessage=({data})=>{if(data.progress){$("runtime").textContent=data.progress;return}const p=pending.get(data.id);if(!p)return;pending.delete(data.id);data.error?p.reject(Error(data.error)):p.resolve(data.result)};
worker.onerror=()=>{for(const p of pending.values())p.reject(Error("Python worker başlatılamadı"));pending.clear();$("runtime").textContent="Motor hatası"};
function call(op,args={}){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});worker.postMessage({id,payload:{op,...args}})})}
function status(text){$("status").textContent=text}
function lock(value){busy=value;$("design").disabled=value||!engine;$("animate").disabled=value||!concepts.length;$("import").disabled=value;$("provider").disabled=value;$("model").disabled=value||$("provider").value==="Mock";$("key").disabled=value||["Mock","Ollama"].includes($("provider").value);$("clear").disabled=value}
function providerChanged(){const p=$("provider").value;$("model").value=models[p];$("key").value="";$("provider-note").textContent=info[p];lock(busy)}
$("provider").addEventListener("change",providerChanged);
$("clear").onclick=()=>{$("key").value="";status("Anahtar temizlendi.")};
$("yaw").oninput=()=>$("angle").textContent=$("yaw").value+"°";
function parseJSON(text){const s=String(text).trim().replace(/^```(?:json)?\s*/i,"").replace(/\s*```$/,"");return JSON.parse(s)}
async function requestJSON(prompt){
  const provider=$("provider").value,model=$("model").value.trim(),key=$("key").value.trim();
  if(!model||(!key&&provider!=="Ollama"))throw Error("Model ve API anahtarı girin.");
  let url,body,headers={"Content-Type":"application/json"},extract;
  const instruction=prompt+"\nReturn only a valid JSON object. Do not wrap in Markdown.";
  if(provider==="Anthropic"){
    url="https://api.anthropic.com/v1/messages";headers={...headers,"x-api-key":key,"anthropic-version":"2023-06-01","anthropic-dangerous-direct-browser-access":"true"};
    body={model,max_tokens:12000,messages:[{role:"user",content:instruction}]};extract=d=>d.content.filter(c=>c.type==="text").map(c=>c.text).join("");
  }else if(provider==="Gemini"){
    url="https://generativelanguage.googleapis.com/v1beta/models/"+encodeURIComponent(model.replace(/^models\//,""))+":generateContent";headers["x-goog-api-key"]=key;
    body={contents:[{parts:[{text:instruction}]}],generationConfig:{responseMimeType:"application/json",maxOutputTokens:12000}};extract=d=>d.candidates[0].content.parts.map(p=>p.text||"").join("");
  }else if(provider==="Ollama"){
    url="http://127.0.0.1:11434/api/chat";body={model,stream:false,format:"json",messages:[{role:"user",content:instruction}]};extract=d=>d.message.content;
  }else{
    url=provider==="Groq"?"https://api.groq.com/openai/v1/chat/completions":"https://api.openai.com/v1/chat/completions";headers.Authorization="Bearer "+key;
    body={model,messages:[{role:"user",content:instruction}],response_format:{type:"json_object"},...(provider==="OpenAI"?{max_completion_tokens:12000}:{max_tokens:12000})};extract=d=>d.choices[0].message.content;
  }
  let r;
  try{r=await fetch(url,{method:"POST",headers,body:JSON.stringify(body),credentials:"omit",referrerPolicy:"no-referrer",signal:AbortSignal.timeout(180000)})}
  catch{throw Error(provider+" bağlantısı başarısız: internet, CORS, yerel ağ izni veya sunucu durumunu kontrol edin.")}
  if(!r.ok)throw Error(provider+" HTTP "+r.status+" · model, anahtar, kota ve erişimi kontrol edin.");
  try{return parseJSON(extract(await r.json()))}catch{throw Error("Model geçerli JSON döndürmedi. Farklı bir model deneyin.")}
}
function showConcepts(rows){
  concepts=rows;selected=0;const grid=$("concepts");grid.replaceChildren();
  rows.forEach((c,i)=>{const b=document.createElement("button");b.className="concept";const im=document.createElement("img");im.src=c.image;im.alt=c.name;const name=document.createElement("span");name.textContent=c.name;b.append(im,name);b.onclick=()=>{selected=i;selectConcept()};grid.append(b)});
  selectConcept();
}
function stop(){if(timer!==null){clearInterval(timer);timer=null}$("play").textContent="▶ Oynat"}
function resetClip(){stop();clip=null;clipDNA=null;$("timeline").replaceChildren();$("clip-label").textContent="Henüz klip yok";$("frame-info").textContent="—";for(const id of ["play","scrub","sheet","zip"])$(id).disabled=true}
function selectConcept(){resetClip();[...$("concepts").children].forEach((n,i)=>n.classList.toggle("active",i===selected));const c=concepts[selected];$("selection").textContent=c.name;$("preview").src=c.image;$("dna").disabled=false}
async function task(fn){if(busy)return;lock(true);try{await fn()}catch(e){status(e.message)}finally{lock(false)}}
$("design").onclick=()=>task(async()=>{
  status("Konseptler hazırlanıyor…");let dna;
  if($("provider").value!=="Mock"){
    const res=await requestJSON("Design exactly five distinct adult game character concepts for: "+$("brief").value+". Vary build, costume, silhouette and palettes. Return { concepts: [five DNA objects] }. Each DNA must conform to "+JSON.stringify(engine.dna_schema));
    if(!Array.isArray(res.concepts)||res.concepts.length!==5)throw Error("Model tam 5 DNA nesnesi döndürmelidir.");
    dna=res.concepts;
  }
  showConcepts(await call("concepts",{dna}));status("Konseptler hazır; birini seçin.");
});
$("import").onchange=()=>task(async()=>{const f=$("import").files[0];if(!f)return;if(f.size>2000000)throw Error("DNA en fazla 2 MB olabilir.");showConcepts(await call("concepts",{dna:[JSON.parse(await f.text())]}));status("DNA yüklendi.");$("import").value=""});
$("animate").onclick=()=>task(async()=>{
  const c=concepts[selected];const preset=$("preset").value;const size=Number($("size").value),count=Number($("count").value),yaw=Number($("yaw").value),style=$("style").value,loop=$("loop").checked;
  status("Hareket planlanıyor…");let score;
  if($("provider").value!=="Mock"){
    score=await requestJSON("Author a complete normalized full-body choreography for "+($("motion").value||preset)+". Character DNA: "+JSON.stringify(c.dna)+". Respect bone lengths, reachable targets, grounded feet. Hands are offsets from shoulders in chest space, x anatomical right, y up, z forward, cm. Root is pelvis rest offset. Periodic endpoints must match. Return a single choreography object conforming to "+JSON.stringify(engine.motion_schema));
  }
  status("Python motoru kareleri çiziyor…");
  const next=await call("render",{dna:c.dna,preset,score,size,count,yaw,style,loop});
  clip=next;clipDNA=c.dna;frame=0;stop();
  const row=$("timeline");row.replaceChildren();clip.frames.forEach((src,i)=>{const b=document.createElement("button");const im=document.createElement("img");im.src=src;im.alt="Kare "+(i+1);b.append(im,String(i+1));b.onclick=()=>{stop();showFrame(i)};row.append(b)});
  $("clip-label").textContent=count+" kare · "+size+" px · "+(clip.loop?"Loop":"Tek atım");
  $("scrub").max=count-1;for(const id of ["play","scrub","sheet","zip"])$(id).disabled=false;showFrame(0);status("Klip hazır.");
});
function showFrame(i){if(!clip)return;frame=i;$("preview").src=clip.frames[i];$("scrub").value=i;$("frame-info").textContent=(i+1)+" / "+clip.frames.length;[...$("timeline").children].forEach((n,j)=>n.classList.toggle("active",i===j))}
function fps(){return Math.max(1,Math.min(60,Number($("fps").value)||12))}
$("scrub").oninput=()=>{stop();showFrame(Number($("scrub").value))};
$("play").onclick=()=>{if(timer!==null){stop();return}if(!clip)return;if(frame===clip.frames.length-1)showFrame(0);$("play").textContent="Ⅱ Duraklat";timer=setInterval(()=>{if(frame===clip.frames.length-1&&!clip.loop){stop();return}showFrame((frame+1)%clip.frames.length)},1000/fps())};
$("fps").onchange=()=>{if(timer!==null){stop();$("play").click()}};
function download(name,href){const a=document.createElement("a");a.href=href;a.download=name;a.click()}
function blobDownload(name,data,type){const u=URL.createObjectURL(new Blob([data],{type}));download(name,u);setTimeout(()=>URL.revokeObjectURL(u),1000)}
$("sheet").onclick=()=>{if(clip)download("sprite-sheet.png",clip.sheet)};
$("dna").onclick=()=>blobDownload("character.json",JSON.stringify(concepts[selected].dna,null,2),"application/json");
$("zip").onclick=()=>task(async()=>{if(!clip)return;const b=await call("export",{clip,dna:clipDNA,fps:fps()});blobDownload("sprite-pack.zip",Uint8Array.from(atob(b),c=>c.charCodeAt(0)),"application/zip")});
(async()=>{try{engine=await call("init");for(const p of engine.presets){const opt=document.createElement("option");opt.value=p;opt.textContent=p;$("preset").append(opt)}$("preset").value="Relaxed walk";showConcepts(await call("concepts"));$("runtime").textContent="● Motor hazır";status("Ücretsiz örneklerden başlayabilir veya LLM sağlayıcısı seçebilirsiniz.");lock(false)}catch(e){$("runtime").textContent="Motor yüklenemedi";status(e.message);lock(false)}})();
