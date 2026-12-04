"""PixelAsset MCP: a local stdio server for MCP-compatible agents."""
from typing import Literal, Any
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP, Image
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
    return {"version":"0.2.0", "character_schema":DNA.model_json_schema(),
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
def preview_asset(asset_id: str, sheet: bool = False) -> Image:
    """Return actual PNG image content for visual inspection by image-capable MCP clients. Set sheet=true for all animation frames."""
    return Image(path=str(ws.file(asset_id, "sheet.png" if sheet else "preview.png")))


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


if __name__ == "__main__":
    mcp.run(transport="stdio")
