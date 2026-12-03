"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const paths = {
  projects: "M3 6h7l2 2h9v12H3z",
  studio: "m12 3 9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5",
  animation:
    "M3 6h18v14H3z M3 10h18 M6 6l3 4 M12 6l3 4 M18 6l3 4 M10 13l5 2-5 3z",
  library: "M3 4h7v7H3z M14 4h7v7h-7z M3 15h7v6H3z M14 15h7v6h-7z",
  export: "M12 3v12 m-5-5 5 5 5-5 M4 16v5h16v-5",
  settings: "M4 6h16 M4 12h16 M4 18h16 M8 3v6 M16 9v6 M9 15v6",
  chev: "m9 5 7 7-7 7",
  down: "m6 9 6 6 6-6",
  spark:
    "m13 3 2.2 6.8L22 12l-6.8 2.2L13 21l-2.2-6.8L4 12l6.8-2.2z M4 2v4 M2 4h4",
  eye: "M2 12q10-15 20 0-10 15-20 0z M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  frame: "M9 4H4v5 M15 4h5v5 M4 15v5h5 M20 15v5h-5",
  plus: "M5 12h14 M12 5v14",
  minus: "M5 12h14",
  lock: "M6 10h12v11H6z M8 10V7a4 4 0 0 1 8 0v3",
  upload: "M12 16V3 m-5 5 5-5 5 5 M4 17v4h16v-4",
  edit: "m4 15 12-12 5 5-12 12-6 1z M13 6l5 5",
  redo: "M4 10a8 8 0 1 1 1 8 M4 4v6h6",
  play: "m7 3 14 9-14 9z",
  pause: "M8 4v16 M16 4v16",
  code: "m8 7-5 5 5 5 m8-10 5 5-5 5",
  folder: "M3 6h7l2 2h9v12H3z",
  grid: "M3 3h18v18H3z M9 3v18 M15 3v18 M3 9h18 M3 15h18",
  check: "m3 12 6 6L21 5",
  close: "m6 6 12 12 M18 6 6 18",
  arr: "M4 12h16 m-6-6 6 6-6 6",
  layers: "M2 4h20v16H2z M7 4v16 M16 4v16",
  bolt: "m14 2-10 12h7l-1 8 10-13h-7z",
};
const icon = (n) =>
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="' +
  (paths[n] || paths.frame) +
  '"/></svg>';
const pages = {
  Projects: "projects",
  "Character Studio": "studio",
  "Animation Studio": "animation",
  "Asset Library": "library",
  Export: "export",
  Settings: "settings",
};
const dirs = ["Front", "Side", "Back", "Three-quarter"],
  sizes = ["16", "32", "48", "64", "96", "128", "256", "Custom"];
let home,
  p,
  page = "Character Studio",
  selected = 0,
  dir = 0,
  zoom = 6,
  ai = 0,
  fi = 0,
  playing = null,
  job = null,
  msg = "",
  expanded = false,
  onion = false,
  refs = [],
  keyReady = false;
const cfg = {
  provider: "Mock",
  limit: 24,
  budget: 10,
  iterations: 0,
  target: "Sprite pack",
  layout: "Grid",
  columns: 4,
  modular: false,
  artistic_passes: false,
};
let form = {};
function reset() {
  selected = 0;
  dir = 0;
  fi = 0;
  ai = Math.max(0, p.animations.length - 1);
  refs = [];
  form = {
    brief: p.brief,
    engine: p.engine,
    designMode: p.concepts?.some((v) => v.dna?.version === "character-dna/2")
      ? "Progressive V5"
      : "Classic",
    profile: "Stylized RPG",
    cameraYaw: "",
    size: "48",
    w: 48,
    h: 48,
    preset: "Idle",
    motion: "",
    count: 8,
    fps: 12,
    direction: "Front",
    loop: true,
    intensity: 1,
    style: "Adventure RPG",
    colors: 0,
  };
  if (p.animations[ai]?.motion?.version === "artistic-motion/1") selectClip(ai);
}
function note(text) {
  $("#toast").textContent = text;
  clearTimeout(note.timer);
  note.timer = setTimeout(() => ($("#toast").textContent = ""), 5200);
}
async function api(path, body) {
  const r = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Studio": "1" },
          body: JSON.stringify(body),
        },
  );
  if (!r.ok) {
    let e = await r.json().catch(() => ({}));
    throw Error(typeof e.detail === "string" ? e.detail : "Request failed");
  }
  return r.json();
}
const route = (s) => "projects/" + p.id + "/" + s;
async function load(id) {
  p = await api("projects/" + id);
  reset();
}
function btn(act, label, ic = "", cls = "", attrs = "") {
  return (
    '<button type="button" class="' +
    cls +
    '" data-act="' +
    act +
    '" ' +
    attrs +
    ">" +
    (ic ? icon(ic) : "") +
    label +
    "</button>"
  );
}
function field(label, html) {
  return "<div><label>" + label + "</label>" + html + "</div>";
}
function choices(k, opts, obj = form) {
  return (
    '<select aria-label="' +
    k +
    '" data-k="' +
    k +
    '">' +
    opts
      .map(
        (v) =>
          "<option " +
          (String(obj[k]) === String(v) ? "selected" : "") +
          ">" +
          esc(v) +
          "</option>",
      )
      .join("") +
    "</select>"
  );
}
function number(k, obj, min, max) {
  return (
    '<input aria-label="' +
    k +
    '" type="number" min="' +
    min +
    '" max="' +
    max +
    '" data-k="' +
    k +
    '" value="' +
    esc(obj[k]) +
    '">'
  );
}
function textArea(k, placeholder) {
  return (
    '<textarea aria-label="' +
    k +
    '" data-k="' +
    k +
    '" maxlength="2500" placeholder="' +
    esc(placeholder) +
    '">' +
    esc(form[k]) +
    "</textarea>"
  );
}
const bar = (title, ic, end = "") =>
  '<div class="bar"><h2>' + icon(ic) + title + "</h2>" + end + "</div>";
const badge = (s) => '<span class="num">' + esc(s) + "</span>";
const empty = (t, b = "") =>
  '<div class="empty"><p>' + esc(t) + "</p>" + b + "</div>";
function go(to) {
  stop();
  page = to;
  draw();
}
function dialog(title, body) {
  const d = $("#modal");
  d.innerHTML =
    bar(
      esc(title),
      "studio",
      btn("close", "", "close", "ghost", 'aria-label="Close"'),
    ) +
    '<div class="form">' +
    body +
    "</div>";
  if (!d.open) d.showModal();
}
function stop() {
  clearInterval(playing);
  playing = null;
}
const c = () => p.concepts[selected],
  a = () => p.animations[ai];
function shell(inner) {
  const nav = Object.keys(pages)
    .filter((n) => n !== "Settings")
    .map((n) =>
      btn(
        "nav",
        "<span>" + n + "</span>",
        pages[n],
        page === n ? "active" : "",
        'data-page="' + n + '" title="' + n + '"',
      ),
    )
    .join("");
  return (
    '<div class="shell"><aside><div class="brand"><span class="brandmark"><svg viewBox="0 0 24 24"><path d="M8 2h9v3h4v12h-3v4H6v-3H3V8h3V5h2zm1 7v4h3V9zm6 0v4h3V9z" fill-rule="evenodd"/></svg></span><span>2D Sprite Maker<em>.</em></span></div>' +
    btn(
      "projects",
      "<span>" + esc(p.name) + "</span>",
      "folder",
      "projectnav",
      'title="Switch project"',
    ) +
    '<div class="kicker">Workspace</div><div class="nav">' +
    nav +
    '</div><div class="sidebottom">' +
    btn(
      "nav",
      "<span>Settings</span>",
      "settings",
      page === "Settings" ? "active" : "",
      'data-page="Settings" title="Settings"',
    ) +
    '<div class="connection"><i class="led"></i>' +
    esc(cfg.provider === "Mock" ? "Development mode" : "OpenAI provider") +
    '</div></div></aside><main><div class="topbar"><span>' +
    icon("folder") +
    "Workspace " +
    icon("chev") +
    " <b>" +
    esc(p.name) +
    '</b></span><span><i class="led"></i> Local workspace <b class="avatar">SM</b></span></div><div class="content">' +
    (job
      ? '<div class="status between"><span>' +
        esc(msg) +
        "</span>" +
        btn("cancel", "Cancel") +
        "</div>"
      : "") +
    inner +
    "</div></main></div>"
  );
}
const title = (t, sub, action = "") =>
  '<div class="title"><div><h1>' +
  esc(t) +
  "</h1><p>" +
  esc(sub) +
  "</p></div>" +
  action +
  "</div>";
function viewer(anim = false) {
  const d = c(),
    clip = a(),
    img = anim ? stageImage() : d?.views[dir],
    name = anim ? clip?.name : d?.name;
  if (!img)
    return (
      '<section class="panel">' +
      bar("Viewport", "frame") +
      empty(
        anim
          ? "Generate an animation to preview its frames."
          : "Generate concepts to open the character viewport.",
      ) +
      "</section>"
    );
  const dims = anim
    ? clip.size
    : [
        ...(() => {
          const s = d.size || d.source?.canvas;
          return s || [form.size, form.size];
        })(),
      ];
  return (
    '<section class="panel">' +
    bar(
      anim ? "Animation viewport" : "Character viewport",
      "frame",
      '<span class="pill"><i class="led"></i> ' +
        esc(anim ? clip.master.engine : p.engine) +
        "</span>",
    ) +
    '<div class="viewer check ' +
    (expanded ? "previewgrow" : "") +
    '"><div class="viewinfo"><span>' +
    esc(
      anim
        ? "FRAME " + String(fi + 1).padStart(2, "0")
        : dirs[dir].toUpperCase(),
    ) +
    "</span><span>" +
    esc(dims.join(" × ")) +
    "</span></div>" +
    btn("expand", "", "frame", "viewbutton", 'title="Expand viewport"') +
    '<div class="artbox" style="width:' +
    zoom * 48 +
    "px;height:" +
    zoom * 48 +
    'px">' +
    (anim && onion && clip.frames.length > 1
      ? '<img style="opacity:.25" src="' +
        clip.frames[(fi + clip.frames.length - 1) % clip.frames.length] +
        '" alt="">'
      : "") +
    '<img id="stageimg" src="' +
    img +
    '" alt="' +
    esc(name) +
    ' sprite">' +
    (anim ? skeletonOverlay() : "") +
    '</div></div><div class="viewerbar">' +
    (anim
      ? '<div class="row">' +
        btn("prev", "‹") +
        btn("play", playing ? "Pause" : "Play", playing ? "pause" : "play") +
        btn("next", "›") +
        "</div>"
      : '<div class="seg">' +
        dirs
          .map((v, i) =>
            btn("dir", v, "", i === dir ? "on" : "", 'data-i="' + i + '"'),
          )
          .join("") +
        "</div>") +
    '<div class="zoom">' +
    btn("minus", "", "minus", "", 'aria-label="Zoom out"') +
    zoom +
    "×" +
    btn("plus", "", "plus", "", 'aria-label="Zoom in"') +
    '</div></div><div class="caption"><div><div class="small">' +
    (anim
      ? "Animation clip"
      : "Concept " + String(selected + 1).padStart(2, "0")) +
    "</div><strong>" +
    esc(name) +
    '</strong></div><div class="swatches">' +
    (anim ? clip.master : d).palette
      .slice(0, 8)
      .map(
        (col) =>
          '<i title="' +
          esc(col) +
          '" style="background:' +
          esc(col) +
          '"></i>',
      )
      .join("") +
    "</div></div></section>"
  );
}
function resolution() {
  return (
    field("Canvas size", choices("size", sizes)) +
    (form.size === "Custom"
      ? '<div class="twocol">' +
        field("Width", number("w", form, 16, 256)) +
        field("Height", number("h", form, 16, 256)) +
        "</div>"
      : "")
  );
}
function studio() {
  const concepts = p.concepts
    .map(
      (d, i) =>
        '<button class="card ' +
        (i === selected ? "active" : "") +
        '" data-act="concept" data-i="' +
        i +
        '"><div class="thumb"><img alt="" src="' +
        d.views[0] +
        '"></div><span class="num">' +
        String(i + 1).padStart(2, "0") +
        "</span><b>" +
        esc(d.name) +
        "</b></button>",
    )
    .join("");
  return (
    title(
      "Character Studio",
      "Design, compare, and refine your pixel characters.",
      btn("lock", "Lock character", "lock", "primary", !c() ? "disabled" : ""),
    ) +
    '<div class="workspace"><div class="stack">' +
    viewer() +
    '<section class="panel">' +
    bar("Concept lineup", "layers", badge(p.concepts.length + " concepts")) +
    (concepts
      ? '<div class="cards">' + concepts + "</div>"
      : empty("Your five design sheets will appear here.")) +
    '</section></div><div class="stack"><section class="panel">' +
    bar("Design controls", "settings") +
    '<div class="form">' +
    field(
      "Character description",
      textArea("brief", "Describe your character, clothing and equipment…"),
    ) +
    field(
      "Reference images",
      '<label class="upload">' +
        icon("upload") +
        (refs.length
          ? refs.length + " attached · replace"
          : "Upload references") +
        '<input id="refs" type="file" accept="image/png,image/jpeg,image/webp" multiple></label>',
    ) +
    '<div class="line"></div>' +
    field(
      "Generation engine",
      choices("engine", ["Rig engine", "Image engine", "Volumetric engine"]),
    ) +
    '<div class="twocol">' +
    field(
      "Pixel style",
      form.engine === "Volumetric engine"
        ? choices("profile", volumeProfiles)
        : choices("style", [
            "Adventure RPG",
            "Retro 8-bit",
            "Dark fantasy",
            "Sci-fi",
          ]),
    ) +
    resolution() +
    "</div>" +
    (form.engine === "Volumetric engine"
      ? field(
          "Character design",
          choices("designMode", ["Classic", "Progressive V5"]),
        )
      : "") +
    btn("design", "Generate concepts", "spark", "primary full") +
    "</div></section>" +
    (c()
      ? '<section class="panel">' +
        bar("Concept tools", "edit") +
        '<div class="form"><div class="row">' +
        btn("inspect", "Inspect", "code") +
        btn("regen", "Regenerate", "redo") +
        (c().history ? designStageTools() : "") +
        "</div></div></section>"
      : "") +
    "</div></div>"
  );
}
let motionDebug = null,
  scoreDraft = null,
  playbackRate = 1,
  showLegacy = false;
const organic = () => a()?.motion?.version === "organic/1";
let artView = null,
  artViewRequest = 0;
const artistic = () => a()?.motion?.version === "artistic-motion/1";
function stageImage() {
  if (artView && artView.clip === a()) return artView.frames[fi];
  return (showLegacy && currentDebug()?.frames[fi]?.legacy) || a()?.frames[fi];
}
function artOptions(items, current) {
  return items
    .map(
      (v) =>
        '<option value="' +
        esc(v) +
        '" ' +
        (String(v) === String(current) ? "selected" : "") +
        ">" +
        esc(v === "0" ? "Profile default" : v) +
        "</option>",
    )
    .join("");
}
function artControls() {
  const s = form.artSettings || {};
  const sel = (k, label, values, def) =>
    field(
      label,
      '<select data-art="' +
        k +
        '">' +
        artOptions(values, s[k] ?? def) +
        "</select>",
    );
  const range = (k, label, def) =>
    field(
      label,
      '<input data-art="' +
        k +
        '" type="range" min="0" max="1" step=".05" value="' +
        (s[k] ?? def) +
        '">',
    );
  return (
    "<details" +
    (form.artOn ? " open" : "") +
    '><summary>Artistic direction</summary><div class="form"><label><input id="art-enabled" type="checkbox" ' +
    (form.artOn ? "checked" : "") +
    "> Enable V4 artistic motion</label>" +
    (form.artOn
      ? sel(
          "profile",
          "Art style",
          [
            "Cinematic Pixel Art",
            "Dark Fantasy",
            "Stylized Action",
            "Retro",
            "Minimalist",
            "High Detail",
          ],
          "Cinematic Pixel Art",
        ) +
        sel(
          "expression",
          "Expression",
          [
            "Grounded",
            "Powerful",
            "Elegant",
            "Fatigued",
            "Fearful",
            "Confident",
          ],
          "Grounded",
        ) +
        sel("exposure", "Exposures", ["ones", "twos", "mixed"], "mixed") +
        sel("element", "Spell element", ["fire", "lightning"], "fire") +
        '<div class="twocol">' +
        [
          ["pose", "Pose exaggeration", 0.75],
          ["timing", "Holds and impact", 0.8],
          ["impact", "Impact emphasis", 1],
          ["deform", "Flexible deformation", 0.6],
          ["smear", "Weapon smear", 0.8],
          ["particles", "Effect density", 0.65],
          ["lighting", "Local light", 0.8],
          ["rim", "Rim light", 0.55],
          ["shadow", "Contact shadow", 0.55],
          ["outline", "Outline accent", 0.35],
          ["stabilize", "Pixel stabilization", 0.65],
        ]
          .map((x) => range(...x))
          .join("") +
        "</div>" +
        sel(
          "palette_steps",
          "Material ramp steps",
          ["0", "3", "4", "5", "6", "7"],
          String(s.palette_steps ?? 0),
        )
      : "") +
    "</div></details>"
  );
}
function cueTimeline(cues) {
  return cues
    .map(
      (c, i) =>
        '<button type="button" class="cue-track" data-act="jumpcue" data-i="' +
        i +
        '"><span>' +
        esc(c.event) +
        '</span><i><b style="left:' +
        100 * c.time +
        "%;width:" +
        100 * Math.min(c.span, 1 - c.time) +
        "%;background:" +
        esc(c.color) +
        '"></b></i></button>',
    )
    .join("");
}
function eventEditor() {
  const cues = form.artSettings?.events || [];
  const kinds = [
    "trail",
    "charge",
    "fire",
    "lightning",
    "projectile",
    "sparks",
    "dust",
    "shockwave",
    "shield",
  ];
  return (
    '<div id="cue-timeline" aria-label="Event timing">' +
    cueTimeline(cues) +
    "</div>" +
    cues
      .map(
        (c, i) =>
          '<fieldset data-cue="' +
          i +
          '"><legend>' +
          esc(c.event) +
          '</legend><div class="twocol">' +
          field(
            "Start phase",
            '<input data-cuefield="time" type="range" min="0" max="1" step=".005" value="' +
              c.time +
              '"><output>' +
              c.time.toFixed(3) +
              "</output>",
          ) +
          field(
            "Duration in phases",
            '<input data-cuefield="span" type="number" min=".005" max="1" step=".005" value="' +
              c.span +
              '">',
          ) +
          field(
            "Effect",
            '<select data-cuefield="kind">' +
              artOptions(kinds, c.kind) +
              "</select>",
          ) +
          field(
            "Attachment",
            '<select data-cuefield="attachment">' +
              artOptions(
                [
                  "weapon_tip",
                  "right_hand",
                  "left_hand",
                  "left_foot",
                  "right_foot",
                  "root",
                ],
                c.attachment,
              ) +
              "</select>",
          ) +
          field(
            "Colour",
            '<input type="color" data-cuefield="color" value="' +
              c.color +
              '">',
          ) +
          field(
            "Strength",
            '<input type="range" data-cuefield="strength" min="0" max="1" step=".05" value="' +
              c.strength +
              '">',
          ) +
          "</div>" +
          btn("dropcue", "Remove effect", "", "", 'data-i="' + i + '"') +
          "</fieldset>",
      )
      .join("") +
    btn("addcue", "Add effect", "+") +
    btn("applyart", "Render as new clip", "check", "primary")
  );
}

function selectClip(index) {
  ai = index;
  fi = 0;
  showLegacy = false;
  motionDebug = null;
  const clip = a();
  artView = null;
  artViewRequest++;
  form.artOn = artistic();
  form.artSettings = artistic() ? structuredClone(clip.motion.art) : null;
  const source = clip?.motion?.base || clip?.motion;
  form.motionSettings = source?.controls ? { ...source.controls } : null;
  if (!clip?.master?.dna) return;
  Object.assign(form, {
    count: clip.count,
    fps: clip.fps,
    loop: clip.loop,
    intensity: clip.intensity,
    direction: clip.direction,
    cameraYaw: clip.camera_yaw ?? "",
    preset: [...home.organic_presets, ...home.presets].includes(source.action)
      ? source.action
      : "Custom",
    motion: clip.brief,
  });
  const [w, h] = clip.size;
  form.size =
    w === h && [32, 48, 64, 96, 128, 256].includes(w) ? String(w) : "Custom";
  form.w = w;
  form.h = h;
}
function currentDebug() {
  return motionDebug && motionDebug.clip === a() ? motionDebug.data : null;
}
function skeletonOverlay() {
  const data = currentDebug(),
    f = data?.frames[fi];
  if (!f || f.edited || showLegacy) return "";
  const line = (arr, color) =>
    '<polyline points="' +
    arr.map((p) => p.join(",")).join(" ") +
    '" fill="none" stroke="' +
    color +
    '" stroke-width=".65"/>';
  let svg = data.links
    .map(([a, b]) => line([f.joints[a], f.joints[b]], "#6fe5e1"))
    .join("");
  for (const [k, color] of [
    ["com", "#ffd464"],
    ["weapon", "#ff83bf"],
    ["root", "#a3ef84"],
  ]) {
    const pts = data.frames.map((x) => (k === "root" ? x.joints.root : x[k]));
    svg += line(pts, color);
    svg +=
      '<circle cx="' +
      pts[fi][0] +
      '" cy="' +
      pts[fi][1] +
      '" r="1.6" fill="' +
      color +
      '"/>';
  }
  for (const side of f.planted) {
    const p = f.soles[side];
    svg +=
      '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="2.2" fill="#94f788"/>';
  }
  return (
    '<svg class="motion-overlay" viewBox="0 0 ' +
    data.size.join(" ") +
    '" aria-label="Skeleton, support, centre of mass, root and weapon paths">' +
    svg +
    "</svg>"
  );
}
function motionControls() {
  const c = form.motionSettings || {};
  const range = (key, label, start, min, max) =>
    field(
      label,
      '<input type="number" step=".05" min="' +
        min +
        '" max="' +
        max +
        '" value="' +
        (c[key] ?? start) +
        '" data-motion="' +
        key +
        '">',
    );
  return (
    '<details><summary>Performance direction</summary><div class="form">' +
    field(
      "Personality",
      '<select data-motion="personality">' +
        ["Natural", "Confident", "Heavy", "Tired", "Alert", "Agile"]
          .map(
            (v) =>
              "<option " +
              (c.personality === v ? "selected" : "") +
              ">" +
              v +
              "</option>",
          )
          .join("") +
        "</select>",
    ) +
    '<div class="twocol">' +
    range("weight", "Weight", 1, 0.5, 1.6) +
    range("anticipation", "Anticipation", 1, 0.5, 1.5) +
    range("follow_through", "Follow-through", 1, 0, 1.5) +
    range("secondary", "Secondary motion", 1, 0, 1.8) +
    range("grounding", "Grounding", 1, 0, 1) +
    "</div></div></details>"
  );
}
function poseFields(index) {
  const k = scoreDraft.beats[index];
  const times = scoreDraft.beats.map((b) => b.t);
  const values = scoreDraft.beats.map((b) => b.root[1]);
  const slopes = values.map((v, i) => {
    if (scoreDraft.beats[i].tangents?.root)
      return scoreDraft.beats[i].tangents.root[1];
    let deriv = 0;
    if (i > 0 && i < values.length - 1)
      deriv = (values[i + 1] - values[i - 1]) / (times[i + 1] - times[i - 1]);
    else if (scoreDraft.periodic)
      deriv = (values[1] - values.at(-2)) / (1 + times[1] - times.at(-2));
    return deriv * (1 - scoreDraft.beats[i].tension);
  });
  const pts = [];
  for (let i = 0; i < values.length - 1; i++)
    for (let j = 0; j <= 15; j++) {
      const u = j / 15,
        dt = times[i + 1] - times[i];
      const y =
        (2 * u ** 3 - 3 * u * u + 1) * values[i] +
        (u ** 3 - 2 * u * u + u) * dt * slopes[i] +
        (-2 * u ** 3 + 3 * u * u) * values[i + 1] +
        (u ** 3 - u * u) * dt * slopes[i + 1];
      pts.push([(times[i] + dt * u) * 300, 45 - y * 0.7]);
    }
  const input = (key, v, min, max, step) =>
    '<input type="number" data-pose="' +
    key +
    '" value="' +
    v +
    '" min="' +
    min +
    '" max="' +
    max +
    '" step="' +
    step +
    '">';
  return (
    '<div class="hint">Pelvis height over normalized time</div><svg class="pose-curve" viewBox="0 0 300 100"><polyline fill="none" stroke="#c2f477" stroke-width="2" points="' +
    pts.map((p) => p.join(",")).join(" ") +
    '"/></svg><div class="twocol">' +
    field("Pose time", input("t", k.t, 0, 1, 0.01)) +
    field("Tangent tension", input("tension", k.tension, 0, 1, 0.05)) +
    field(
      "Pelvis Y tangent (auto if empty)",
      input("rootTangent", k.tangents?.root?.[1] ?? "", -800, 800, 0.1),
    ) +
    field("Pelvis height (cm)", input("root.1", k.root[1], -80, 60, 1)) +
    field("Torso twist (°)", input("torso.1", k.torso[1], -120, 120, 1)) +
    field("Lead hand height (cm)", input("right.1", k.right[1], -50, 50, 1)) +
    field("Support (L − / R +)", input("support", k.support, -1, 1, 0.05)) +
    "</div>"
  );
}
function animations() {
  const clip = a(),
    master = p.master;
  return (
    title(
      "Animation Studio",
      master
        ? "Master character · " + master.name
        : "Lock a character to begin animating.",
    ) +
    '<div class="workspace"><div class="stack">' +
    viewer(true) +
    '<section class="panel">' +
    bar(
      "Timeline",
      "animation",
      badge((clip?.frames.length || 0) + " frames"),
    ) +
    (clip
      ? '<div class="film">' +
        clip.frames
          .map((im, i) =>
            btn(
              "frame",
              '<img src="' +
                im +
                '" alt=""><span>' +
                String(i + 1).padStart(2, "0") +
                "</span>",
              "",
              i === fi ? "active" : "",
              'data-i="' + i + '"',
            ),
          )
          .join("") +
        '</div><div class="toolbar"><label><input type="checkbox" id="onion" ' +
        (onion ? "checked" : "") +
        "> Onion skin</label>" +
        btn("regenframe", "Regenerate") +
        btn("replace", "Replace") +
        btn("delete", "Delete") +
        btn("review", clip.review || "Review clip", "check") +
        (artistic()
          ? field(
              "Render pass",
              '<select id="art-pass">' +
                artOptions(
                  [
                    "Final",
                    "V2",
                    "V3",
                    "character-lit",
                    "character",
                    "effects",
                    "emissive",
                    "trail",
                    "particles",
                    "shadow",
                    "body-anatomy",
                    "body-face",
                    "body-hair",
                    "body-clothes",
                    "body-armor",
                    "body-cape",
                    "body-equipment",
                    "body-ornament",
                  ],
                  artView?.clip === clip ? artView.layer : "Final",
                ) +
                "</select>",
            ) +
            btn("editevents", "Edit events and effects", "edit") +
            btn("editpose", "Edit organic key poses", "edit")
          : "") +
        (organic()
          ? btn(
              "inspectmotion",
              currentDebug() ? "Hide diagnostics" : "Inspect motion",
              "eye",
            ) + btn("editpose", "Edit key poses", "edit")
          : "") +
        (currentDebug()?.frames[fi]?.legacy
          ? btn("legacy", showLegacy ? "Show organic" : "Show legacy")
          : "") +
        field(
          "Playback speed",
          '<select id="playrate">' +
            [0.25, 0.5, 1, 1.5, 2]
              .map(
                (v) =>
                  '<option value="' +
                  v +
                  '" ' +
                  (v === playbackRate ? "selected" : "") +
                  ">" +
                  v +
                  "×</option>",
              )
              .join("") +
            "</select>",
        ) +
        (currentDebug()
          ? '<span class="hint" id="phase-label">' +
            esc(currentDebug().frames[fi].phase) +
            " · support " +
            esc(currentDebug().frames[fi].planted.join("+") || "air") +
            "</span>"
          : "") +
        '<input hidden type="file" id="replacefile" accept="image/png,image/webp"></div>'
      : empty("No frames yet.")) +
    '</section></div><section class="panel">' +
    bar("Animation controls", "settings") +
    '<div class="form">' +
    (p.animations.length
      ? field(
          "Saved clip",
          '<select id="clip">' +
            p.animations
              .map(
                (v, i) =>
                  '<option value="' +
                  i +
                  '" ' +
                  (i === ai ? "selected" : "") +
                  ">" +
                  esc(v.name) +
                  " · " +
                  (i + 1) +
                  "</option>",
              )
              .join("") +
            "</select>",
        )
      : "") +
    field(
      "Motion preset",
      choices("preset", [
        ...new Set([
          ...(master?.dna ? home.organic_presets : []),
          ...home.presets,
        ]),
        "Custom",
      ]),
    ) +
    (master?.dna ? motionControls() + artControls() : "") +
    field(
      "Animation description",
      textArea("motion", "Describe the movement…"),
    ) +
    '<div class="twocol">' +
    field("Frames · 1–64", number("count", form, 1, 64)) +
    field("FPS · 1–60", number("fps", form, 1, 60)) +
    "</div>" +
    resolution() +
    field("Direction", choices("direction", dirs)) +
    (master?.dna
      ? field(
          "Custom camera yaw (degrees)",
          '<input aria-label="Custom camera yaw" type="number" min="-180" max="180" placeholder="Use selected direction" data-k="cameraYaw" value="' +
            esc(form.cameraYaw) +
            '">',
        )
      : "") +
    (master?.engine === "Image engine"
      ? field(
          "Palette limit · 0 keeps colors",
          choices("colors", [0, 8, 16, 32]),
        )
      : "") +
    field("Intensity", number("intensity", form, 0, 2)) +
    field(
      "Duration (seconds)",
      '<input id="duration" type="number" step="any" min="0.016" max="64" value="' +
        (+form.count / +form.fps).toFixed(3) +
        '">',
    ) +
    '<label><input data-k="loop" type="checkbox" ' +
    (form.loop ? "checked" : "") +
    "> Loop animation</label>" +
    btn(
      "animate",
      "Generate animation",
      "spark",
      "primary",
      master ? "" : "disabled",
    ) +
    (clip?.master.dna
      ? btn("resample", "Resample saved motion", "animation")
      : "") +
    "</div></section></div>"
  );
}
function others() {
  if (page === "Projects")
    return (
      title(
        page,
        "Open a saved workspace or start a new project.",
        btn("new", "New project", "plus", "primary"),
      ) +
      '<section class="panel detailpanel">' +
      bar("Your projects", "folder") +
      '<div class="list">' +
      home.projects
        .map(([id, n]) =>
          btn("open", esc(n), "folder", "listitem", 'data-id="' + id + '"'),
        )
        .join("") +
      "</div></section>"
    );
  if (page === "Settings")
    return (
      title(page, "Manage your generation provider and request budgets.") +
      '<section class="panel detailpanel">' +
      bar("Provider settings", "bolt") +
      '<div class="form">' +
      field("Provider", choices("provider", ["Mock", "OpenAI"], cfg)) +
      "<p>Mock uses handcrafted development fixtures. OpenAI uses your key for character design, animation and image generation.</p>" +
      field(
        "OpenAI API key",
        '<input type="password" id="secret" autocomplete="off" placeholder="' +
          (keyReady ? "Key configured for this session" : "sk-…") +
          '">',
      ) +
      '<div class="row">' +
      btn("key", "Save key", "lock") +
      btn("clearkey", "Clear key") +
      '</div><div class="twocol">' +
      field("Requests per job · 1–128", number("limit", cfg, 1, 128)) +
      field("Visual critique passes · 0–2", number("iterations", cfg, 0, 2)) +
      "</div>" +
      field("Estimated job budget · USD", number("budget", cfg, 0.01, 100)) +
      (p.last_job
        ? "<p>Last job · " +
          esc(p.last_job.provider) +
          " · " +
          p.last_job.requests +
          " calls · " +
          p.last_job.usage.reduce((n, v) => n + (v.total_tokens || 0), 0) +
          " reported tokens</p>"
        : "") +
      "<p>Keys expire after one hour. Each image-engine animation frame uses one image request.</p></div></section>"
    );
  if (page === "Asset Library")
    return (
      title(page, "Saved characters and animation clips in " + p.name + ".") +
      '<section class="panel detailpanel">' +
      bar("Project assets", "library") +
      '<div class="list">' +
      (p.master
        ? '<div class="row"><img class="libimg" src="' +
          p.master.views[0] +
          '"><div><b>' +
          esc(p.master.name) +
          "</b><p>Master character · " +
          esc(p.master.engine) +
          "</p></div></div>"
        : "") +
      p.animations
        .map((v, i) =>
          btn(
            "asset",
            "<span>" +
              esc(v.name) +
              " · " +
              esc(v.master.name) +
              "</span><small>" +
              v.frames.length +
              " frames · " +
              esc(v.master.engine) +
              " · " +
              new Date(v.created * 1000).toLocaleDateString() +
              "</small>",
            "animation",
            "listitem",
            'data-i="' + i + '"',
          ),
        )
        .join("") +
      (!p.master
        ? empty(
            "Lock a character to add it to this library.",
            btn(
              "nav",
              "Character Studio",
              "studio",
              "",
              'data-page="Character Studio"',
            ),
          )
        : "") +
      "</div></section>"
    );
  return (
    title("Export", "Package a saved animation for your game engine.") +
    '<section class="panel detailpanel">' +
    bar("Export assets", "export") +
    (a()
      ? '<div class="form">' +
        field(
          "Animation",
          '<select id="clip">' +
            p.animations
              .map(
                (v, i) =>
                  '<option value="' +
                  i +
                  '" ' +
                  (i === ai ? "selected" : "") +
                  ">" +
                  esc(v.name) +
                  " · " +
                  v.frames.length +
                  " frames</option>",
              )
              .join("") +
            "</select>",
        ) +
        field(
          "Target",
          choices("target", ["Sprite pack", "Unity", "Godot"], cfg),
        ) +
        field(
          "Sheet layout",
          choices("layout", ["Grid", "Horizontal", "Vertical"], cfg),
        ) +
        (cfg.layout === "Grid"
          ? field("Columns", number("columns", cfg, 1, 64))
          : "") +
        (artistic()
          ? '<label><input data-k="artistic_passes" type="checkbox" ' +
            (cfg.artistic_passes ? "checked" : "") +
            "> Include artistic PNG passes</label>"
          : "") +
        (a().master.dna
          ? '<label><input type="checkbox" data-k="modular" ' +
            (cfg.modular ? "checked" : "") +
            "> Include GLB model and turnaround layers</label>"
          : "") +
        '<p>Includes a transparent PNG sequence, packed sheet, GIF preview, metadata and available editable sources.</p><a class="download primary" href="/api/' +
        route("export/" + ai) +
        "?" +
        new URLSearchParams({
          layout: cfg.layout,
          target: cfg.target,
          columns: cfg.columns,
          modular: Boolean(cfg.modular),
          artistic_passes: Boolean(cfg.artistic_passes),
        }) +
        '">' +
        icon("export") +
        "Download ZIP</a></div>"
      : empty(
          "Generate an animation to export a sprite pack.",
          btn(
            "nav",
            "Animation Studio",
            "animation",
            "",
            'data-page="Animation Studio"',
          ),
        )) +
    "</section>"
  );
}
function draw() {
  if (!p) return;
  $("#app").innerHTML = shell(
    page === "Character Studio"
      ? studio()
      : page === "Animation Studio"
        ? animations()
        : others(),
  );
}
async function generate(
  action,
  index,
  score = null,
  target = null,
  instruction = "",
) {
  if (job) throw Error("A generation job is already running.");
  const size =
      form.size === "Custom" ? [+form.w, +form.h] : [+form.size, +form.size],
    design = action === "design",
    developing = ["advance", "complete", "component"].includes(action);
  if (design && !form.brief.trim())
    throw Error("Describe your character first.");
  if (
    !design &&
    !developing &&
    action !== "resample" &&
    form.preset === "Custom" &&
    !form.motion.trim()
  )
    throw Error("Describe the custom movement.");
  const b = {
    action,
    generative_design: form.designMode === "Progressive V5",
    revision: developing ? c().revision : null,
    component_id: target,
    instruction,
    index: index ?? null,
    engine: form.engine,
    provider: cfg.provider,
    brief: design
      ? form.brief +
        "\nPixel style: " +
        (form.engine === "Volumetric engine" ? form.profile : form.style)
      : form.motion || form.preset,
    refs: design ? refs : [],
    size,
    preset: form.preset,
    count: +form.count,
    fps: +form.fps,
    loop: form.loop,
    intensity: +form.intensity,
    direction: form.direction,
    colors: +form.colors,
    iterations: +cfg.iterations,
    limit: +cfg.limit,
    budget: +cfg.budget,
    profile: form.profile,
    camera_yaw: form.cameraYaw === "" ? null : +form.cameraYaw,
    animation: ai,
    score,
    artistic_enabled: !!form.artOn,
    artistic: form.artOn ? form.artSettings || {} : null,
    motion_controls: form.motionSettings || null,
  };
  const pid = p.id;
  const res = await api(route("jobs"), b);
  job = res.id;
  msg = "Starting generation…";
  draw();
  try {
    let j;
    do {
      await new Promise((r) => setTimeout(r, 350));
      j = await api("jobs/" + job);
      msg = j.progress;
      draw();
    } while (j.status === "running");
    if (j.status !== "done") {
      if (developing && p.id === pid) p = await api("projects/" + pid);
      throw Error(j.error || "Generation cancelled.");
    }
    if (p.id === pid) {
      p = await api("projects/" + pid);
      if (action === "animate" || action === "resample") {
        selectClip(p.animations.length - 1);
      }
      if (design) {
        selected = index ?? 0;
        dir = 0;
      }
    }
    note("Saved · " + j.requests + " provider requests");
  } finally {
    job = null;
    draw();
  }
}
function fileURI(f) {
  if (!f || f.size > 5_000_000) throw Error("Choose an image under 5 MB.");
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.onerror = () => reject(Error("Could not read image"));
    r.readAsDataURL(f);
  });
}
function playback() {
  if (playing) {
    stop();
    draw();
    return;
  }
  if (fi === a().frames.length - 1) fi = 0;
  playing = setInterval(
    () => {
      if (!a().loop && fi >= a().frames.length - 1) {
        stop();
        draw();
        return;
      }
      fi = (fi + 1) % a().frames.length;
      $("#stageimg").src = stageImage();
      $(".motion-overlay")?.remove();
      $(".artbox").insertAdjacentHTML("beforeend", skeletonOverlay());
      if ($("#phase-label") && currentDebug())
        $("#phase-label").textContent =
          currentDebug().frames[fi].phase +
          " · support " +
          (currentDebug().frames[fi].planted.join("+") || "air");
      $(".viewinfo span").textContent =
        "FRAME " + String(fi + 1).padStart(2, "0");
      document
        .querySelectorAll(".film button")
        .forEach((el, i) => el.classList.toggle("active", i === fi));
      const ghost = $(".artbox img:not(#stageimg)");
      if (ghost)
        ghost.src =
          a().frames[(fi + a().frames.length - 1) % a().frames.length];
    },
    1000 / (a().fps * playbackRate),
  );
  draw();
}
const volumeProfiles = [
  "Dark fantasy",
  "Cinematic",
  "Stylized RPG",
  "Retro",
  "High detail",
  "Minimalist",
];
const volumeLayers = [
  "anatomy",
  "face",
  "hair",
  "clothes",
  "armor",
  "cape",
  "equipment",
  "ornament",
];
const volumeColors = {
  skin: "#be8467",
  hair: "#49374a",
  cloth: "#72506c",
  lining: "#464360",
  leather: "#775043",
  steel: "#76889e",
  gold: "#d5a554",
  wood: "#996d49",
  crystal: "#65eee3",
  ink: "#302d40",
  bone: "#f3d7a7",
};
function volumeFields(d) {
  const scalar = (key, min, max, step) =>
    '<input data-volume="' +
    key +
    '" type="number" step="' +
    step +
    '" min="' +
    min +
    '" max="' +
    max +
    '" value="' +
    d[key] +
    '">';
  const select = (key, items) =>
    '<select data-volume="' +
    key +
    '">' +
    items
      .map(
        (v) =>
          "<option " + (v === d[key] ? "selected" : "") + ">" + v + "</option>",
      )
      .join("") +
    "</select>";
  const materialSelect =
    '<select id="material-select">' +
    Object.keys(volumeColors)
      .map((k) => "<option>" + k + "</option>")
      .join("") +
    "</select>";
  return (
    '<div class="volume-compare"><figure><img src="' +
    c().clay +
    '"><figcaption>Unpainted mesh</figcaption></figure><figure><img src="' +
    c().views[3] +
    '"><figcaption>Pixel render</figcaption></figure></div>' +
    field("Pixel profile", select("profile", volumeProfiles)) +
    '<details><summary>Character construction</summary><div class="twocol">' +
    field("Build", select("build", ["sentinel", "arcanist", "scout"])) +
    field("Headwear", select("headwear", ["visor", "hat", "hood", "bare"])) +
    field("Height", scalar("height", 0.88, 1.07, 0.01)) +
    field("Breadth", scalar("breadth", 0.78, 1.22, 0.01)) +
    field("Cloak", select("cloak", ["split", "mantle", "none"])) +
    field("Equipment", select("weapon", ["sword", "staff", "dagger"])) +
    "</div></details>" +
    '<details open><summary>Visible layers</summary><div class="twocol">' +
    volumeLayers
      .map(
        (l) =>
          '<label><input type="checkbox" data-layer="' +
          l +
          '" ' +
          (!d.hidden.includes(l) ? "checked" : "") +
          "> " +
          l +
          "</label>",
      )
      .join("") +
    "</div></details>" +
    '<details><summary>Materials and lighting</summary><div class="twocol">' +
    Object.entries({ ...volumeColors, ...d.colors })
      .map(([k, v]) =>
        field(
          k,
          '<input type="color" data-pigment="' +
            k +
            '" value="' +
            esc(v) +
            '">',
        ),
      )
      .join("") +
    field("Surface", materialSelect) +
    '<div id="surface-controls"></div>' +
    field("Light yaw", scalar("light_yaw", -180, 180, 1)) +
    field("Rim strength", scalar("rim", 0, 1, 0.05)) +
    field("Outline", scalar("outline", 0, 1, 0.05)) +
    "</div></details>" +
    btn("savevolume", "Render changes", "check", "primary")
  );
}
function surfaceControls() {
  const el = $("#material-select");
  if (!el) return;
  const d = c().dna,
    name = el.value,
    metal = ["steel", "gold"].includes(name);
  const f = JSON.parse(el.dataset.edits || "{}")[name] ||
    d.finishes?.[name] || {
      roughness: metal ? 0.3 : 0.68,
      specular: metal ? 0.58 : 0.12,
      emission: name === "crystal" ? 0.78 : 0,
    };
  $("#surface-controls").innerHTML = Object.entries(f)
    .map(([k, v]) =>
      field(
        k,
        '<input data-finish="' +
          k +
          '" type="number" min="0" max="1" step=".01" value="' +
          v +
          '">',
      ),
    )
    .join("");
}
const designStages = [
  "Anatomy",
  "Wardrobe",
  "Equipment",
  "Face and hair",
  "Surface details",
  "Materials",
  "Native pixel review",
  "Final review",
];
function designStageTools() {
  const cpt = c(),
    n = cpt.stage;
  return (
    "</div><p>" +
    esc(cpt.dna.blueprint.silhouette) +
    "</p><p>" +
    n +
    " / " +
    designStages.length +
    ' stages</p><div class="row">' +
    (n < designStages.length
      ? btn("advdesign", "Develop · " + designStages[n], "plus") +
        btn("finishdesign", "Finish selected design", "spark")
      : "") +
    btn("undodesign", "Undo", "", "", cpt.cursor === 0 ? "disabled" : "") +
    btn(
      "redodesign",
      "Redo",
      "",
      "",
      cpt.cursor + 1 >= cpt.history.length ? "disabled" : "",
    )
  );
}
function editGenerated(id) {
  const item = c().dna.components.find((v) => v.id === id);
  $("#v5-source").value = JSON.stringify(item, null, 2);
  $("#v5-pigment-name").value = item.material;
  $("#v5-pigment").value = JSON.stringify(
    c().dna.materials[item.material],
    null,
    2,
  );
  $("#v5-visible").textContent = item.visible ? "Hide" : "Show";
  $("#v5-lock").textContent = item.locked ? "Unlock" : "Lock";
}
function generatedFields() {
  const d = c().dna,
    options = d.components
      .map(
        (v) =>
          '<option value="' +
          esc(v.id) +
          '">' +
          esc(v.layer + " / " + (v.parent ? v.parent + " / " : "") + v.id) +
          "</option>",
      )
      .join("");
  return (
    '<img class="design-clay" src="' +
    c().clay +
    '" alt="Clay preview">' +
    '<a class="download" href="/api/' +
    route("design/" + selected + "/export") +
    '" download>Download character design</a>' +
    field("Design component", '<select id="v5-part">' + options + "</select>") +
    '<div class="row"><button id="v5-visible" data-act="v5visibility">Hide</button><button id="v5-lock" data-act="v5lock">Lock</button></div>' +
    field(
      "Revision instruction",
      '<input id="v5-instruction" maxlength="1200" placeholder="Describe the change to this component">',
    ) +
    btn("redesignpart", "Regenerate component", "redo") +
    '<details><summary>Component geometry and material</summary><textarea id="v5-source" spellcheck="false"></textarea>' +
    btn("v5replace", "Apply component", "check") +
    btn("v5add", "Add as new component", "plus") +
    btn("v5remove", "Remove component", "minus") +
    "</details>" +
    "<details><summary>Material and pattern</summary>" +
    field("Material name", '<input id="v5-pigment-name" maxlength="48">') +
    '<textarea id="v5-pigment" spellcheck="false"></textarea>' +
    btn("v5pigment", "Save material", "check") +
    "</details>" +
    "<details><summary>Saved stages and revision history</summary>" +
    field(
      "Stage snapshot",
      '<select id="v5-checkpoint">' +
        Object.keys(c().checkpoints)
          .map(
            (k) =>
              '<option value="' +
              Number(k) +
              '">' +
              esc(k === "0" ? "Foundation" : designStages[Number(k) - 1]) +
              "</option>",
          )
          .join("") +
        "</select>",
    ) +
    btn("v5checkpoint", "Restore stage", "redo") +
    "<ol>" +
    c()
      .history.map((v) => "<li>" + esc(v.provider + " · " + v.note) + "</li>")
      .join("") +
    "</ol></details>"
  );
}
function geometryFields() {
  if (c().history) return generatedFields();
  if (c().dna) return volumeFields(c().dna);
  const d = c().source;
  if (!d) return "";
  return (
    field(
      "Component",
      '<select id="joint">' +
        d.bones.map((b) => "<option>" + esc(b.id) + "</option>").join("") +
        "</select>",
    ) +
    '<div id="bonefields"></div>' +
    field(
      "Palette",
      '<div class="row" style="flex-wrap:wrap">' +
        Object.entries(d.palette)
          .map(
            ([k, v]) =>
              '<input style="width:28px;height:27px;padding:1px" type="color" title="Palette ' +
              esc(k) +
              '" data-color="' +
              esc(k) +
              '" value="' +
              esc(v) +
              '">',
          )
          .join("") +
        "</div>",
    ) +
    '<details><summary>Character JSON</summary><textarea id="source" spellcheck="false">' +
    esc(JSON.stringify(d, null, 2)) +
    "</textarea></details>" +
    btn("savegeometry", "Apply geometry", "check", "primary")
  );
}
function boneFields() {
  if (!$("#joint")) return;
  const doc = JSON.parse($("#source").value),
    b = doc.bones.find((row) => row.id === $("#joint").value);
  $("#bonefields").innerHTML =
    '<div class="twocol">' +
    ["X", "Y", "Angle"]
      .map((name, i) =>
        field(
          name,
          '<input type="number" data-bone="' +
            i +
            '" value="' +
            (i === 2 ? b.rotation : b.position[i]) +
            '">',
        ),
      )
      .join("") +
    '<label><input type="checkbox" data-bone="visible" ' +
    (b.visible ? "checked" : "") +
    "> Visible</label></div>";
}
document.addEventListener("input", (e) => {
  const k = e.target.dataset.k;
  if (e.target.id === "duration") {
    const duration = +e.target.value;
    if (duration > 0) {
      form.fps = Math.min(60, Math.max(1, form.count / duration));
      $('[data-k="fps"]').value = form.fps;
    }
  }
  if (!k) return;
  const obj = Object.hasOwn(cfg, k) ? cfg : form;
  obj[k] = e.target.type === "checkbox" ? e.target.checked : e.target.value;
  if (k === "preset" && form.artSettings) delete form.artSettings.events;
  if (k === "preset" && p?.master?.dna && form.preset !== "Custom") {
    form.loop = [
      "Idle",
      "Idle breathing",
      "Walk",
      "Relaxed walk",
      "Confident walk",
      "Heavy armored walk",
      "Run",
      "Sprint",
    ].includes(form.preset);
    const toggle = $('[data-k="loop"]');
    if (toggle) toggle.checked = form.loop;
  }
  if (["count", "fps"].includes(k) && $("#duration"))
    $("#duration").value = (form.count / form.fps).toFixed(3);
  if (
    ["columns", "modular", "artistic_passes"].includes(k) &&
    $("a.download")
  ) {
    const url = new URL($("a.download").href);
    url.searchParams.set(k, cfg[k]);
    $("a.download").href = url;
  }
});
document.addEventListener("change", async (e) => {
  try {
    if (e.target.id === "v5-part") editGenerated(e.target.value);
    if (e.target.id === "art-enabled") {
      form.artOn = e.target.checked;
      draw();
      return;
    }
    if (e.target.dataset.art) {
      form.artSettings ??= {};
      const key = e.target.dataset.art;
      form.artSettings[key] =
        e.target.type === "range" || key === "palette_steps"
          ? Number(e.target.value)
          : e.target.value;
      if (key === "element" && form.artSettings.events)
        for (const cue of form.artSettings.events) {
          if (["fire", "lightning"].includes(cue.kind))
            cue.kind = e.target.value;
          if (["charge", "fire", "lightning"].includes(cue.kind))
            cue.color = e.target.value === "fire" ? "#ff9953" : "#81c9ff";
        }
    }
    if (e.target.dataset.cuefield) {
      const key = e.target.dataset.cuefield,
        row = e.target.closest("[data-cue]");
      form.artSettings.events[+row.dataset.cue][key] = [
        "time",
        "span",
        "strength",
      ].includes(key)
        ? +e.target.value
        : e.target.value;
      $("#cue-timeline").innerHTML = cueTimeline(form.artSettings.events);
      if (key === "time")
        row.querySelector("output").textContent = Number(
          e.target.value,
        ).toFixed(3);
    }
    if (e.target.id === "art-pass") {
      stop();
      const clip = a(),
        layer = e.target.value,
        token = ++artViewRequest;
      if (layer === "Final") artView = null;
      else {
        const frames = await api(
          route("art-pass/" + ai + "?layer=" + encodeURIComponent(layer)),
        );
        if (clip !== a() || token !== artViewRequest) return;
        artView = { clip, layer, frames };
      }
      draw();
      return;
    }
    if (e.target.dataset.motion) {
      form.motionSettings ??= {};
      form.motionSettings[e.target.dataset.motion] =
        e.target.type === "number" ? +e.target.value : e.target.value;
    }
    if (e.target.id === "playrate") {
      stop();
      playbackRate = +e.target.value;
      draw();
    }
    if (e.target.id === "pose-index")
      $("#pose-fields").innerHTML = poseFields(+e.target.value);
    if (e.target.dataset.pose) {
      const i = +$("#pose-index").value,
        [k, j] = e.target.dataset.pose.split("."),
        v = +e.target.value;
      const indices =
        scoreDraft.periodic &&
        (i === 0 || i === scoreDraft.beats.length - 1) &&
        k !== "t"
          ? [0, scoreDraft.beats.length - 1]
          : [i];
      for (const idx of indices) {
        if (k === "rootTangent") {
          const beat = scoreDraft.beats[idx];
          beat.tangents ??= {};
          if (e.target.value === "") delete beat.tangents.root;
          else
            beat.tangents.root = [
              beat.tangents.root?.[0] ?? 0,
              v,
              beat.tangents.root?.[2] ?? 0,
            ];
        } else if (j !== undefined) scoreDraft.beats[idx][k][+j] = v;
        else scoreDraft.beats[idx][k] = v;
      }
      const preview = document.createElement("div");
      preview.innerHTML = poseFields(i);
      $(".pose-curve").replaceWith(preview.querySelector(".pose-curve"));
    }
    if (e.target.id === "material-select") surfaceControls();
    if (e.target.dataset.finish) {
      const el = $("#material-select"),
        edits = JSON.parse(el.dataset.edits || "{}");
      edits[el.value] = Object.fromEntries(
        [...document.querySelectorAll("[data-finish]")].map((f) => [
          f.dataset.finish,
          +f.value,
        ]),
      );
      el.dataset.edits = JSON.stringify(edits);
    }
    if (e.target.id === "joint") boneFields();
    if (e.target.dataset.bone || e.target.dataset.color) {
      const doc = JSON.parse($("#source").value);
      if (e.target.dataset.color)
        doc.palette[e.target.dataset.color] = e.target.value;
      else {
        const b = doc.bones.find((row) => row.id === $("#joint").value),
          k = e.target.dataset.bone;
        if (k === "visible") b.visible = e.target.checked;
        else if (k === "2") b.rotation = +e.target.value;
        else b.position[+k] = +e.target.value;
      }
      $("#source").value = JSON.stringify(doc, null, 2);
    }
    if (e.target.id === "refs") {
      if (e.target.files.length > 3)
        throw Error("Use up to three reference images.");
      refs = await Promise.all([...e.target.files].map(fileURI));
      draw();
    }
    if (e.target.id === "clip") {
      stop();
      selectClip(+e.target.value);
      draw();
    }
    if (e.target.id === "onion") {
      onion = e.target.checked;
      draw();
    }
    if (e.target.id === "replacefile") {
      p = await api(route("frames/" + ai), {
        frame: fi,
        image: await fileURI(e.target.files[0]),
      });
      draw();
    }
    if (
      ["layout", "target", "size", "provider", "engine"].includes(
        e.target.dataset.k,
      )
    )
      draw();
  } catch (err) {
    note(err.message);
  }
});
document.addEventListener("click", async (e) => {
  const el = e.target.closest("[data-act]");
  if (!el) return;
  const act = el.dataset.act,
    i = +el.dataset.i;
  try {
    switch (act) {
      case "nav":
        go(el.dataset.page);
        break;
      case "projects":
        go("Projects");
        break;
      case "new":
        dialog(
          "New project",
          field(
            "Project name",
            '<input id="newname" maxlength="80" placeholder="Untitled project">',
          ) + btn("create", "Create project", "plus", "primary"),
        );
        break;
      case "create": {
        const n = $("#newname").value.trim();
        if (!n) throw Error("Enter a project name.");
        p = await api("projects", { name: n });
        home = await api("home");
        reset();
        $("#modal").close();
        go("Character Studio");
        break;
      }
      case "open":
        await load(el.dataset.id);
        go("Character Studio");
        break;
      case "close":
        $("#modal").close();
        break;
      case "concept":
        selected = i;
        dir = 0;
        break;
      case "dir":
        dir = i;
        break;
      case "plus":
        zoom = Math.min(14, zoom + 1);
        break;
      case "minus":
        zoom = Math.max(1, zoom - 1);
        break;
      case "expand":
        expanded = !expanded;
        break;
      case "lock":
        p = await api(route("lock"), { index: selected });
        note(p.master.name + " locked as master character");
        go("Animation Studio");
        break;
      case "design":
        await generate("design");
        break;
      case "regen":
        await generate("design", selected);
        break;
      case "animate":
        stop();
        await generate("animate");
        break;
      case "resample":
        stop();
        await generate("resample");
        break;
      case "inspectmotion": {
        stop();
        const clip = a();
        if (currentDebug()) motionDebug = null;
        else {
          const data = await api(route("inspection/" + ai));
          if (a() === clip) motionDebug = { clip, data };
        }
        showLegacy = false;
        break;
      }
      case "legacy":
        showLegacy = !showLegacy;
        break;
      case "editevents":
        stop();
        form.artOn = true;
        form.artSettings ??= structuredClone(a().motion.art);
        form.artSettings.events ??= structuredClone(
          a().motion.art.events || [],
        );
        dialog(
          "Animation events",
          '<div id="cue-list">' + eventEditor() + "</div>",
        );
        break;
      case "jumpcue":
        document.querySelector('[data-cue="' + i + '"] input').focus();
        return;
      case "dropcue":
        form.artSettings.events.splice(i, 1);
        $("#cue-list").innerHTML = eventEditor();
        break;
      case "addcue":
        if (form.artSettings.events.length >= 16)
          throw Error("A plan supports 16 events.");
        form.artSettings.events.push({
          event: "impact",
          time: 0.5,
          span: 0.2,
          kind: "sparks",
          attachment: "right_hand",
          color: "#ffd685",
          strength: 0.8,
        });
        $("#cue-list").innerHTML = eventEditor();
        break;
      case "applyart":
        await generate("resample");
        $("#modal").close();
        break;
      case "editpose":
        stop();
        scoreDraft = structuredClone(a().motion.base || a().motion);
        dialog(
          "Motion key poses",
          field(
            "Phase",
            '<select id="pose-index">' +
              scoreDraft.beats
                .map(
                  (k, i) =>
                    '<option value="' +
                    i +
                    '">' +
                    esc(k.phase) +
                    " · " +
                    k.t +
                    "</option>",
                )
                .join("") +
              "</select>",
          ) +
            '<div id="pose-fields">' +
            poseFields(0) +
            "</div>" +
            btn("applypose", "Render as new clip", "check", "primary"),
        );
        break;
      case "applypose":
        await generate("resample", null, scoreDraft);
        $("#modal").close();
        break;
      case "review":
        dialog(
          "Review animation",
          "<p>" +
            esc(a().name) +
            " · " +
            a().frames.length +
            " frames</p>" +
            (a().critique || []).map((v) => "<p>" + esc(v) + "</p>").join("") +
            '<div class="row">' +
            btn("approve", "Approve", "check", "primary") +
            btn("reject", "Reject") +
            "</div>",
        );
        break;
      case "approve":
      case "reject":
        p = await api(route("review/" + ai), {
          status: act === "approve" ? "Approved" : "Rejected",
        });
        $("#modal").close();
        break;
      case "regenframe":
        stop();
        await generate("regenerate", fi);
        break;
      case "cancel":
        await api("jobs/" + job + "/cancel", {});
        break;
      case "frame":
        stop();
        fi = i;
        break;
      case "prev":
      case "next":
        stop();
        fi =
          (fi + (act === "prev" ? -1 : 1) + a().frames.length) %
          a().frames.length;
        break;
      case "play":
        playback();
        break;
      case "replace":
        stop();
        $("#replacefile").click();
        break;
      case "delete":
        stop();
        p = await api(route("frames/" + ai), { frame: fi });
        fi = Math.min(fi, a().frames.length - 1);
        break;
      case "inspect":
        dialog(
          c().name,
          '<div class="galleryviews">' +
            c()
              .views.map(
                (im, i) => '<img src="' + im + '" alt="' + dirs[i] + '">',
              )
              .join("") +
            '<img src="' +
            c().portrait +
            '" alt="Portrait"></div>' +
            (c().critique || []).map((n) => "<p>" + esc(n) + "</p>").join("") +
            geometryFields(),
        );
        boneFields();
        surfaceControls();
        if ($("#v5-part")) editGenerated($("#v5-part").value);
        break;
      case "advdesign":
      case "finishdesign":
        await generate(act === "advdesign" ? "advance" : "complete", selected);
        break;
      case "redesignpart": {
        const id = $("#v5-part").value,
          instruction = $("#v5-instruction").value;
        $("#modal").close();
        await generate("component", selected, null, id, instruction);
        break;
      }
      case "undodesign":
      case "redodesign":
      case "v5replace":
      case "v5visibility":
      case "v5lock":
      case "v5add":
      case "v5remove":
      case "v5checkpoint":
      case "v5pigment": {
        const action = {
          undodesign: "undo",
          redodesign: "redo",
          v5replace: "replace",
          v5visibility: "visibility",
          v5lock: "lock",
          v5add: "add",
          v5remove: "remove",
          v5pigment: "pigment",
          v5checkpoint: "checkpoint",
        }[act];
        p = await api(route("design-edit"), {
          index: selected,
          revision: c().revision,
          action,
          checkpoint:
            action === "checkpoint" ? Number($("#v5-checkpoint").value) : null,
          component_id:
            action === "pigment"
              ? $("#v5-pigment-name").value
              : action === "add"
                ? null
                : $("#v5-part")?.value || null,
          pigment:
            action === "pigment" ? JSON.parse($("#v5-pigment").value) : null,
          component: ["replace", "add"].includes(action)
            ? JSON.parse($("#v5-source").value)
            : null,
        });
        $("#modal").close();
        break;
      }
      case "savevolume": {
        const dna = structuredClone(c().dna);
        for (const el of document.querySelectorAll("[data-volume]"))
          dna[el.dataset.volume] = el.type === "number" ? +el.value : el.value;
        for (const el of document.querySelectorAll("[data-pigment]"))
          dna.colors[el.dataset.pigment] = el.value;
        dna.finishes = {
          ...dna.finishes,
          ...JSON.parse($("#material-select").dataset.edits || "{}"),
        };
        dna.hidden = [
          ...document.querySelectorAll("[data-layer]:not(:checked)"),
        ].map((el) => el.dataset.layer);
        p = await api(route("volume"), { index: selected, dna });
        $("#modal").close();
        note("Volumetric concept updated");
        break;
      }
      case "savegeometry":
        p = await api(route("edit"), {
          index: selected,
          source: JSON.parse($("#source").value),
        });
        $("#modal").close();
        note("Concept updated");
        break;
      case "asset":
        selectClip(i);
        go("Animation Studio");
        break;
      case "key":
      case "clearkey": {
        const k = act === "key" ? $("#secret").value : "";
        const result = await api("key", { key: k });
        keyReady = result.configured;
        cfg.provider = keyReady ? "OpenAI" : "Mock";
        note(keyReady ? "Key saved for this session" : "Key cleared");
        break;
      }
    }
    draw();
  } catch (err) {
    note(err.message);
  }
});
(async () => {
  try {
    home = await api("home");
    keyReady = home.key;
    if (keyReady) cfg.provider = "OpenAI";
    await load(home.projects[0][0]);
    draw();
  } catch (e) {
    $("#app").textContent = e.message;
  }
})();
