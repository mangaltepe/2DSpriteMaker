"""PixelAsset MCP: a local stdio server for MCP-compatible agents."""
from typing import Literal, Any
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP, Image
from . import __version__
from . import vfx
from . import motion as motion_editor
from . import design as designer
from studio.volume.design.atelier import Draft
from studio.volume.design.spec import Component, Pigment
from studio.volume.design.workflow import Patch
from studio.volume.spec import Profile
from .review import inspect_asset as inspect_saved, list_assets as list_saved, review_asset as review_saved
from .core import (
    Workspace, SIZES, STYLES, EFFECTS, PRESETS, create_character as create,
    edit_character as edit, inspect_motion, render_animation as animate,
    render_effect as effect,
)

mcp = FastMCP("PixelAsset MCP", instructions=(
    "Discover tools and call list_capabilities for supported options. Create a character and retain its asset_id. "
    "Use preview_asset to inspect an image, edit_character to create a revision, "
    "analyze_animation before complex animation, then render_animation. Use review_asset for measurable output issues; inspect preview_asset visually if supported. "
    "For standalone spell effects use render_effect. Output paths are relative to "
    "the mounted asset workspace. Never invent asset IDs. No external AI API is used."
))
ws = Workspace()


class CharacterResult(BaseModel):
    asset_id: str
    kind: Literal['character']
    name: str
    files: list[str]


class ClipResult(BaseModel):
    asset_id: str
    kind: Literal['animation', 'effect']
    frames: int
    size: int
    fps: int
    loop: bool
    files: list[str]


@mcp.tool()
def list_capabilities() -> dict[str, Any]:
    """Discover actual supported character fields, motion presets, styles and effects."""
    from studio.volume.spec import DNA
    from studio.volume.motion.plan import Controls, Choreography
    return {"version":__version__, "advanced_vfx":"Create original layered effects using create_effect, edit_effect, inspect_effect and preview_effect.", "advanced_motion":"Use create_motion, edit_motion, inspect_motion_draft, preview_motion and render_motion for persistent editable choreography.", "creative_design":"Use create_design for original editable geometry; get_design_schema for bounded component and patch schemas. Compose pieces support twist/taper/bend modifiers, fit and ray surface placement; boolean solids support union/difference/intersection. Use inspect_geometry_overlaps for approximate rest-space overlap candidates. Pigment.details supports up to six procedural bind-space shading layers: stripes, crosshatch, cells, grain, cracks and gradient. Discover material fields via get_design_schema. Use get_creative_context for original asset workflows, inspect_creative_anatomy and compile_creative_attachment for rig-aware attachments, and compile_creative_composition for relative placement. Use get_creative_shape_schema and compile_creative_shape to author normalized silhouettes without computing mesh coordinates.", "character_schema":DNA.model_json_schema(),
            "controls_schema":Controls.model_json_schema(), "motion_presets":PRESETS,
            "styles":STYLES, "effect_types":EFFECTS, "sizes":SIZES,
            "frames_max":32, "custom_motion":"Call get_motion_schema if necessary.",
            "output_root":"Mounted workspace; returned file paths are relative to it."}


@mcp.tool()
def get_motion_schema() -> dict[str, Any]:
    """Get the schema for optional experimental custom motion scores, not needed for presets."""
    from studio.volume.motion.plan import Choreography
    return Choreography.model_json_schema()


@mcp.tool()
def create_character(
    name: str, seed: int = 139,
    build: Literal["sentinel","arcanist","scout"] = "arcanist",
    headwear: Literal["visor","hat","hood","bare"] = "hood",
    weapon: Literal["sword","staff","dagger"] = "staff",
    cloak: Literal["split","mantle","none"] = "mantle",
    hair: Literal["swept","braided","silver beard"] = "swept",
    colors: dict[str,str] | None = None, height: float = 1.0,
    breadth: float = 1.0, size: int = 96, yaw: float = 90
) -> CharacterResult:
    """Create one editable character DNA and transparent PNG. Colors are #RRGGBB; use list_capabilities for allowed materials."""
    return CharacterResult.model_validate(create(ws, name=name, seed=seed, build=build, headwear=headwear, weapon=weapon,
                  cloak=cloak, hair=hair, colors=colors, height=height, breadth=breadth, size=size, yaw=yaw))


@mcp.tool()
def inspect_character(asset_id: str) -> dict[str, Any]:
    """Read saved character DNA for a previous character or animation asset."""
    return ws.dna(asset_id).model_dump(mode="json")


@mcp.tool()
def edit_character(asset_id: str, changes: dict, size: int = 96, yaw: float = 90) -> CharacterResult:
    """Create a new revision without overwriting the original. Change name, build, headwear, weapon, cloak, hair, colors, height or breadth."""
    return CharacterResult.model_validate(edit(ws, asset_id, changes, size, yaw))


@mcp.tool()
def inspect_visual_design(asset_id: str) -> dict[str, Any]:
    """Return measurable preview diagnostics, component IDs and render metadata; not aesthetic scoring."""
    from .visual import inspect_visual
    return inspect_visual(ws,asset_id)


@mcp.tool()
def preview_design_view(asset_id: str, view: Literal["preview","design-sheet","clay"] = "preview") -> Image:
    """Return actual saved design image, multi-angle sheet or clay view to an image-capable client."""
    return Image(path=str(ws.file(asset_id,view+".png")))


@mcp.tool()
def inspect_visual_region(asset_id: str, box: tuple[int,int,int,int], zoom: int = 3) -> Image:
    """Crop a preview using pixel coordinates [left,top,right,bottom] and nearest-neighbor zoom."""
    from io import BytesIO
    from .visual import crop_preview
    buf=BytesIO()
    crop_preview(ws,asset_id,box,zoom).save(buf,format="PNG")
    return Image(data=buf.getvalue(),format="png")


@mcp.tool()
def identify_visual_components(asset_id: str, box: tuple[int,int,int,int] | None = None) -> dict[str, Any]:
    """Identify visible editable component IDs in a preview region, using depth-tested geometry rather than image recognition."""
    from .visual import region_components
    return region_components(ws,asset_id,box)


@mcp.tool()
def compare_visual_designs(before: str, after: str) -> dict[str, Any]:
    """Compare two editable revisions by component changes and measurable pixel diagnostics."""
    from .visual import compare_designs
    return compare_designs(ws,before,after)


@mcp.prompt()
def visual_refinement_workflow(asset_id: str, goal: str) -> str:
    """Guide bounded host-model visual refinement without autonomous model calls."""
    return ("Refine asset "+asset_id+" for this goal: "+goal+
            ". Inspect visual diagnostics and actual preview/design-sheet/clay images. "
            "If images are unavailable, report that limitation. Use identify_visual_components on the region of interest to identify specific component IDs, "
            "inspect their geometry, and use adjust_component or patch_design to create a revision. "
            "Compare revisions with identical camera and resolution. Repeat at most three times "
            "unless the user authorizes more; retain the best revision based on actual visual evidence.")


@mcp.tool()
def preview_asset(asset_id: str, sheet: bool = False) -> Image:
    """Return actual PNG image content for visual inspection by image-capable MCP clients. Set sheet=true for all animation frames."""
    return Image(path=str(ws.file(asset_id, "sheet.png" if sheet else "preview.png")))


@mcp.tool()
def adapt_creative_motion(score: dict, momentum: float = 0.65, adaptive_reach: float = 1.0, balance: float = 0.65, pole_stability: float = 0.5) -> dict[str, Any]:
    """Enable bounded momentum response and anatomy-aware reach limiting on an editable choreography score."""
    from .motion_creative import adapt_motion_score
    return adapt_motion_score(score,momentum,adaptive_reach,balance,pole_stability)


@mcp.tool()
def compile_asset_motion_transition(source_id: str, target_id: str, duration: float = 0.5) -> dict[str, Any]:
    """Create a rig-specific editable transition between two saved motions of the same character."""
    from .motion_creative import compile_asset_transition
    return compile_asset_transition(ws,source_id,target_id,duration)


@mcp.tool()
def compile_motion_transition(source: dict, target: dict, duration: float = 0.5, recovery_steps: bool = False) -> dict[str, Any]:
    """Compile an editable transition between choreography boundaries, including nominal gait foot tracks and endpoint velocities."""
    from .motion_creative import compile_transition
    return compile_transition(source,target,duration,recovery_steps)


@mcp.tool()
def analyze_animation(asset_id: str, preset: str = "Relaxed walk",
                      controls: dict | None = None, score: dict | None = None) -> dict[str, Any]:
    """Sample a preset or validated custom motion at 17 time points; report foot slip, penetration, and reach diagnostics."""
    return inspect_motion(ws, asset_id, preset, controls, score)


@mcp.tool()
def render_animation(asset_id: str, preset: str = "Relaxed walk", frames: int = 16,
                     size: int = 96, yaw: float = 90, fps: int = 12,
                     loop: bool = False, style: str = "Cinematic Pixel Art",
                     controls: dict | None = None, score: dict | None = None) -> ClipResult:
    """Render a character animation to transparent PNG frames, sprite sheet, DNA and animation metadata. Prefer supported presets; score is optional custom choreography."""
    return ClipResult.model_validate(animate(ws, asset_id, preset, frames, size, yaw, fps, loop, style, controls, score))


@mcp.tool()
def render_effect(kind: Literal["fire","lightning","shield","burst"], frames: int = 16,
                  size: int = 96, fps: int = 12, color: str = "#FF8030",
                  seed: int = 139, intensity: float = 1.0) -> ClipResult:
    """Generate a standalone procedural spell effect with transparent pixel-art frames and sprite sheet. No character needed."""
    return ClipResult.model_validate(effect(ws, kind, frames, size, fps, color, seed, intensity))


@mcp.tool()
def list_assets(limit: int = 30) -> dict[str, Any]:
    """Discover previously generated assets after a restart. Read-only; returns at most 100 entries."""
    return list_saved(ws, limit)


@mcp.tool()
def inspect_asset(asset_id: str) -> dict[str, Any]:
    """Discover files and animation metadata for an existing asset ID. Read-only."""
    return inspect_saved(ws, asset_id)


@mcp.tool()
def review_asset(asset_id: str) -> dict[str, Any]:
    """Check rendered alpha bounds, empty frames, duplicate frames and possible edge clipping. Not an aesthetic or physical-quality score."""
    return review_saved(ws, asset_id)


@mcp.prompt()
def character_workflow(description: str) -> str:
    """Guide an agent through creating, reviewing and animating a reusable character."""
    return ("Create a game character for this brief: " + description +
            ". Call list_capabilities, create_character, preview_asset and review_asset. "
            "If changes are needed, edit_character creates a new revision. "
            "Use the returned asset ID and supported preset for analyze_animation and render_animation. "
            "Report exact output paths and do not claim visual inspection unless image content was available.")


@mcp.prompt()
def effect_workflow(description: str) -> str:
    """Guide an agent through standalone pixel-art spell effects."""
    return ("Create a standalone pixel-art effect for this brief: " + description +
            ". Discover supported effect types with list_capabilities, then call render_effect. "
            "Inspect the sprite sheet with preview_asset and run review_asset. "
            "If a revision is needed, generate a new asset with adjusted parameters. "
            "Report the saved sheet and metadata paths, and explain any unsupported request.")


@mcp.tool()
def get_design_schema(kind: Literal["draft","component","patch","material"] = "component") -> dict[str, Any]:
    """Get only the requested bounded schema for original geometry. Geometry is data, not executable code."""
    return {"draft":Draft,"component":Component,"patch":Patch,"material":Pigment}[kind].model_json_schema()


@mcp.tool()
def get_creative_shape_schema() -> dict[str, Any]:
    """Discover normalized silhouette and optional deformation/relief parameters."""
    from .creative import ShapeBrief
    return ShapeBrief.model_json_schema()


@mcp.tool()
def compile_creative_shape(brief: dict) -> dict[str, Any]:
    """Compile an original silhouette into editable geometry. Each silhouette row is [height_fraction,width_fraction,depth_fraction], from height 0 to 1. No asset template required."""
    from .creative import compile_shape
    return compile_shape(brief)


@mcp.tool()
def get_creative_composition_schema() -> dict[str, Any]:
    """Discover named relative placement parameters; piece uses native Compose piece schema."""
    from .creative import CompositionBrief
    from studio.volume.design.geometry import Piece
    return {"composition": CompositionBrief.model_json_schema(), "piece": Piece.model_json_schema()}


@mcp.tool()
def compile_creative_composition(brief: dict) -> dict[str, Any]:
    """Arrange original authored pieces relative to earlier named parts using their bounds. Returns editable geometry, not a saved asset."""
    from .creative import compile_composition
    return compile_composition(brief)


@mcp.tool()
def inspect_creative_anatomy(asset_id: str) -> dict[str, Any]:
    """Discover actual joints, sockets and local attachment offsets for an editable design."""
    from .creative import anatomy_context
    return anatomy_context(designer.get_design(ws, asset_id))


@mcp.tool()
def compile_creative_attachment(asset_id: str, component: dict, attachment: str,
                                offset: tuple[float,float,float] = (0,0,0)) -> dict[str, Any]:
    """Prepare a validated authored component patch for a named joint or socket. Does not save an asset."""
    from .creative import compile_attachment
    return compile_attachment(designer.get_design(ws, asset_id), component, attachment, offset)


@mcp.tool()
def get_creative_context() -> dict[str, Any]:
    """Read the model-independent original-asset production guide."""
    from .creative import CREATIVE_GUIDE
    return {"guide":CREATIVE_GUIDE}


@mcp.prompt()
def original_asset_workflow(description: str) -> str:
    """Guide original asset authoring with editable geometry and visual iteration."""
    from .creative import CREATIVE_GUIDE
    return "Asset brief: " + description + "\n\n" + CREATIVE_GUIDE


@mcp.tool()
def create_design(draft: dict | None = None, template: int = 0, seed: int = 139,
                  profile: Profile = "Cinematic", size: int = 128, yaw: float = 45,
                  finish_template: bool = True) -> CharacterResult:
    """Create an editable character-dna/2 design with real volumetric geometry. Use a template 0–4 for a quick base, or provide an original Draft from get_design_schema. Templates are optional; the draft may define its own skeleton and shapes. Returns preview, multi-view sheet, clay image and DNA."""
    return CharacterResult.model_validate(designer.create_design(ws,draft=draft,template=template,seed=seed,profile=profile,size=size,yaw=yaw,finish_template=finish_template))


@mcp.tool()
def inspect_design(asset_id: str, component_id: str | None = None) -> dict[str, Any]:
    """List component IDs, rig attachments, materials and anatomy; request a specific ID for exact geometry."""
    return designer.inspect_design(ws,asset_id,component_id)


@mcp.tool()
def inspect_geometry_overlaps(asset_id: str, tolerance: float = 0.05) -> dict[str, Any]:
    """Report approximate rest-space bounding-box overlap candidates, not exact collisions. Intentional clothing and armor overlaps are normal."""
    from studio.volume.design.collision import inspect_collisions
    return inspect_collisions(designer.get_design(ws, asset_id), tolerance)


@mcp.tool()
def patch_design(asset_id: str, patch: dict, size: int = 128, yaw: float = 45) -> CharacterResult:
    """Add or replace components, remove components, adjust proportions, add materials, joints and sockets. Use get_design_schema('patch'). Validates mesh budget and hierarchy; creates a new asset ID."""
    return CharacterResult.model_validate(designer.patch_design(ws,asset_id,patch,size,yaw))


@mcp.tool()
def edit_component(asset_id: str, component_id: str, changes: dict, size: int = 128, yaw: float = 45) -> CharacterResult:
    """Edit one existing component's geometry, transform, material, visibility, detail threshold or deformation. Transform fields merge with existing fields. Preserves source asset."""
    return CharacterResult.model_validate(designer.adjust_component(ws,asset_id,component_id,changes,size,yaw))


@mcp.tool()
def set_lighting(asset_id: str, changes: dict, size: int = 128, yaw: float = 45) -> CharacterResult:
    """Change light_yaw, rim or outline on a design. Creates a new revision."""
    return CharacterResult.model_validate(designer.adjust_lighting(ws,asset_id,changes,size,yaw))


@mcp.tool()
def preview_design(asset_id: str, view: Literal["sheet","clay","preview"] = "sheet") -> Image:
    """Return multi-view PNG, neutral clay render, or regular preview of a generative design."""
    return Image(path=str(ws.file(asset_id,{"sheet":"design-sheet.png","clay":"clay.png","preview":"preview.png"}[view])))


class MotionResult(BaseModel):
    asset_id: str
    kind: Literal["motion"]
    action: str
    duration: float
    periodic: bool
    beat_count: int
    diagnostics: dict[str, Any]
    files: list[str]


@mcp.tool()
def get_animation_schema(kind: Literal["score","patch","art","beat"] = "patch") -> dict[str, Any]:
    """Get one bounded schema for choreography, editing, artistic controls or individual beats."""
    return {"score":motion_editor.Choreography,"patch":motion_editor.MotionPatch,"art":motion_editor.Art,"beat":motion_editor.Beat}[kind].model_json_schema()


@mcp.tool()
def create_motion(asset_id: str, preset: str = "Relaxed walk", controls: dict | None = None,
                  score: dict | None = None, art: dict | None = None, size: int = 96, yaw: float = 90) -> MotionResult:
    """Save an editable motion draft for a character. Start from a preset or original score; score times are normalized 0–1, positions cm, rotations degrees. Optional art controls expression, timing, secondary effects and explicit VFX events."""
    return MotionResult.model_validate(motion_editor.create_motion(ws,asset_id,preset,controls,score,art,size,yaw))


@mcp.tool()
def edit_motion(asset_id: str, patch: dict, size: int = 96, yaw: float = 90) -> MotionResult:
    """Revise one or more beats by original zero-based index, insert or remove beats, edit controls/gait/steps/duration/art. Saves a separate draft. For loops preserve identical endpoint channels; no arbitrary executable code."""
    return MotionResult.model_validate(motion_editor.edit_motion(ws,asset_id,patch,size,yaw))


@mcp.tool()
def inspect_motion_draft(asset_id: str, samples: int = 17) -> dict[str, Any]:
    """Read complete editable score and art plus sampled foot contacts, center of mass, weapon trajectory and physics diagnostics."""
    return motion_editor.inspect_motion_draft(ws,asset_id,samples)


@mcp.tool()
def preview_motion(asset_id: str, times: list[float], size: int = 96, yaw: float = 90, rig: bool = False) -> Image:
    """Return up to eight sampled poses as a transparent contact sheet; rig=true displays the solved skeleton and contacts. Frames appear in requested order."""
    return Image(data=motion_editor.preview_motion(ws,asset_id,times,size,yaw,rig),format="png")


@mcp.tool()
def render_motion(asset_id: str, frames: int = 16, size: int = 96, yaw: float = 90,
                  fps: int | None = None, loop: bool = False) -> ClipResult:
    """Render a saved motion draft with its original character and art. FPS defaults to frame count divided by duration; preserves editable source alongside PNGs."""
    return ClipResult.model_validate(motion_editor.render_motion(ws,asset_id,frames,size,yaw,fps,loop))


@mcp.tool()
def export_game_asset(asset_id: str, engine: Literal["unity","godot"] = "godot",
                      pixels_per_unit: int = 100) -> dict[str, Any]:
    """Export a rendered clip to a new workspace folder. Godot 4 SpriteFrames resource or Unity PNG bundle with import instructions."""
    from .export import export_clip
    return export_clip(ws,asset_id,engine,pixels_per_unit)


@mcp.tool()
def get_scene_schema() -> dict[str, Any]:
    """Discover synchronized motion and screen-space effect track parameters."""
    from .unified import Scene
    return Scene.model_json_schema()


@mcp.tool()
def render_unified_scene(scene: dict, frames: int = 16, size: int = 96,
                         yaw: float = 90, fps: int | None = None, loop: bool = False) -> dict[str, Any]:
    """Render an editable motion with up to four timed front/behind VFX tracks into a sprite sheet."""
    from .unified import render_scene
    return render_scene(ws,scene,frames,size,yaw,fps,loop)


@mcp.tool()
def get_effect_schema(kind: Literal["effect","layer","curve"] = "effect") -> dict[str, Any]:
    """Get the bounded schema for layered VFX, individual layers or animation curves. Coordinates are normalized to canvas, positive Y down."""
    return {"effect":vfx.Effect,"layer":vfx.Layer,"curve":vfx.Curve}[kind].model_json_schema()


@mcp.tool()
def create_effect(spec: dict, size: int = 96, frames: int = 16, fps: int | None = None) -> ClipResult:
    """Create original transparent VFX with up to 16 layers. Combine particles, rings, orbs, bolts, arcs and beams; control timing, velocity, gravity, color ramps, opacity/scale curves, and blend mode. Saves editable source and sprite sheet."""
    return ClipResult.model_validate(vfx.create_effect(ws,spec,size,frames,fps))


@mcp.tool()
def inspect_effect(asset_id: str) -> dict[str, Any]:
    """Read the persistent layered VFX source, including all editable parameters."""
    return vfx.read_effect(ws,asset_id).model_dump(mode="json")


@mcp.tool()
def edit_effect(asset_id: str, changes: dict | None = None, upsert: list[dict] | None = None,
                remove: list[str] | None = None, size: int = 96, frames: int = 16,
                fps: int | None = None) -> ClipResult:
    """Create a revision of a layered effect. Merge existing layer parameters by ID, add new layers or remove selected layers. Original output is preserved."""
    return ClipResult.model_validate(vfx.edit_effect(ws,asset_id,changes,upsert,remove,size,frames,fps))


@mcp.tool()
def preview_effect(asset_id: str, times: list[float], size: int = 96, layer_id: str | None = None) -> Image:
    """Render up to 8 sampled times as a contact sheet; optionally isolate one VFX layer for visual debugging."""
    return Image(data=vfx.preview_effect(ws,asset_id,times,size,layer_id),format="png")


if __name__ == "__main__":
    mcp.run(transport="stdio")
