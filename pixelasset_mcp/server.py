"""PixelAsset MCP: a local stdio server for MCP-compatible agents."""
from typing import Literal
from mcp.server.fastmcp import FastMCP, Image
from .core import (
    Workspace, SIZES, STYLES, EFFECTS, PRESETS, create_character as create,
    edit_character as edit, inspect_motion, render_animation as animate,
    render_effect as effect,
)

mcp = FastMCP("PixelAsset MCP", instructions=(
    "Use list_capabilities first. Create a character and retain its asset_id. "
    "Use preview_asset to inspect an image, edit_character to create a revision, "
    "analyze_animation before complex animation, then render_animation. "
    "For standalone spell effects use render_effect. Output paths are relative to "
    "the mounted asset workspace. Never invent asset IDs. No external AI API is used."
))
ws = Workspace()


@mcp.tool()
def list_capabilities() -> dict:
    """Discover actual supported character fields, motion presets, styles and effects."""
    from studio.volume.spec import DNA
    from studio.volume.motion.plan import Controls, Choreography
    return {"version":"0.1.0", "character_schema":DNA.model_json_schema(),
            "controls_schema":Controls.model_json_schema(), "motion_presets":PRESETS,
            "styles":STYLES, "effect_types":EFFECTS, "sizes":SIZES,
            "frames_max":32, "custom_motion":"Call get_motion_schema if necessary.",
            "output_root":"Mounted workspace; returned file paths are relative to it."}


@mcp.tool()
def get_motion_schema() -> dict:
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
) -> dict:
    """Create one editable character DNA and transparent PNG. Colors are #RRGGBB; use list_capabilities for allowed materials."""
    return create(ws, name=name, seed=seed, build=build, headwear=headwear, weapon=weapon,
                  cloak=cloak, hair=hair, colors=colors, height=height, breadth=breadth, size=size, yaw=yaw)


@mcp.tool()
def inspect_character(asset_id: str) -> dict:
    """Read saved character DNA for a previous character or animation asset."""
    return ws.dna(asset_id).model_dump(mode="json")


@mcp.tool()
def edit_character(asset_id: str, changes: dict, size: int = 96, yaw: float = 90) -> dict:
    """Create a new revision without overwriting the original. Change name, build, headwear, weapon, cloak, hair, colors, height or breadth."""
    return edit(ws, asset_id, changes, size, yaw)


@mcp.tool()
def preview_asset(asset_id: str, sheet: bool = False) -> Image:
    """Return actual PNG image content for visual inspection by image-capable MCP clients. Set sheet=true for all animation frames."""
    return Image(path=str(ws.file(asset_id, "sheet.png" if sheet else "preview.png")))


@mcp.tool()
def analyze_animation(asset_id: str, preset: str = "Relaxed walk",
                      controls: dict | None = None, score: dict | None = None) -> dict:
    """Sample a preset or validated custom motion at 17 time points; report foot slip, penetration, and reach diagnostics."""
    return inspect_motion(ws, asset_id, preset, controls, score)


@mcp.tool()
def render_animation(asset_id: str, preset: str = "Relaxed walk", frames: int = 16,
                     size: int = 96, yaw: float = 90, fps: int = 12,
                     loop: bool = False, style: str = "Cinematic Pixel Art",
                     controls: dict | None = None, score: dict | None = None) -> dict:
    """Render a character animation to transparent PNG frames, sprite sheet, DNA and animation metadata. Prefer supported presets; score is optional custom choreography."""
    return animate(ws, asset_id, preset, frames, size, yaw, fps, loop, style, controls, score)


@mcp.tool()
def render_effect(kind: Literal["fire","lightning","shield","burst"], frames: int = 16,
                  size: int = 96, fps: int = 12, color: str = "#FF8030",
                  seed: int = 139, intensity: float = 1.0) -> dict:
    """Generate a standalone procedural spell effect with transparent pixel-art frames and sprite sheet. No character needed."""
    return effect(ws, kind, frames, size, fps, color, seed, intensity)


if __name__ == "__main__":
    mcp.run(transport="stdio")
