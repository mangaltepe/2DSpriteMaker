# PixelAsset MCP — 1.0.0-rc.1 (release candidate)

Start with the [quickstart](quickstart.md) for Windows/Linux setup, test image downloads and release status.

Local game-asset engine for MCP-compatible agents. No model API key, hosted backend or browser required. Existing web studio remains unchanged.

## Build locally

From the repository root:

```sh
docker build -f Dockerfile.mcp -t pixelasset-mcp:dev .
```

Create a dedicated output directory on the host. The container runs as UID 10001 by default; ensure the mounted directory is writable by that user, or on Linux use `--user "$(id -u):$(id -g)"`. Do not mount your entire home directory. The MCP host starts the container over stdin/stdout (no HTTP port, no TTY).

## Codex CLI

Replace the absolute path with your output directory. On Linux, add the numeric host UID/GID if needed.

```sh
codex mcp add pixelasset -- docker run --rm -i --network none --read-only --tmpfs /tmp --mount type=bind,source=/ABSOLUTE/OUTPUT,target=/assets pixelasset-mcp:dev
```

## Claude Code

```sh
claude mcp add --transport stdio pixelasset -- docker run --rm -i --network none --read-only --tmpfs /tmp --mount type=bind,source=/ABSOLUTE/OUTPUT,target=/assets pixelasset-mcp:dev
```

For Windows, use an absolute Docker Desktop-accessible directory, e.g. C:/Users/you/PixelAssetOutput. Do not pass -t to docker run. The output folder persists across restarts. Tool results contain paths relative to it. Read access to that host folder is separately controlled by the agent/client.

## Try it

Ask your agent: "Use PixelAsset to create a burgundy mage with a silver staff, preview it, make a 16-frame walk and spell casting animation, and generate an orange fire effect. Save all sprites in the output workspace."

Tools: list_capabilities, get_motion_schema, create_character, inspect_character, edit_character, preview_asset, analyze_animation, render_animation, render_effect.

Character revisions create new IDs instead of overwriting. Animation and effect outputs contain a transparent spritesheet, individual PNG frames and animation.json. Animation also includes reusable character and motion data. The image preview is actual MCP image content; whether the agent can view it depends on client/model support. Character creation currently uses the existing volume/1 modular character library. Four standalone VFX types are preliminary procedural effects, not an unrestricted VFX authoring system.

## Development tests

```sh
python -m pip install -r requirements-mcp.txt
python -m unittest discover -s tests -p test_pixelasset_mcp.py
python -m pixelasset_mcp.smoke
```

No external APIs are used by these tests. Use the SDK v1 compatibility line for the first preview. The release candidate is available from source and, after CI passes, as a downloadable test image artifact. Registry publication is gated on a stable tag.

## Agent-ready workflow

The new `list_assets`, `inspect_asset`, and `review_asset` tools let clients recover previous outputs and check image bounds, missing frames, and repeated frames. MCP prompts `character_workflow` and `effect_workflow` provide suggested tool sequences (client prompt support varies). CI exercises a scripted MCP client through character creation, revision, walk, spell casting and four VFX types. Download `pixelasset-demo` from a completed verification run to inspect actual PNGs and the scenario report. This is not a live Codex or Claude test and does not establish aesthetic quality.

## Creative geometry (v0.3)

Use `create_design` for character-dna/2 rather than the legacy catalog. `get_design_schema` exposes draft, component, patch and material schemas separately. A draft can specify original bounded loft/extrude/bezier/revolve/mesh/compose geometry. `inspect_design` lists the actual components and joints. `patch_design` adds and removes geometry, materials and rig elements. `edit_component` changes one component, `set_lighting` controls lighting, and `preview_design` returns multi-view or clay images. Each edit creates a separate asset ID with lineage in design-review.json. Existing render_animation accepts the new DNA format. These tools enable agent-driven geometry authoring, not automatic visual quality guarantees.

## Editable animation (v0.4)

`create_motion` saves a character snapshot and editable choreography from a preset or a custom score. Use `inspect_motion_draft` to obtain indexed beats, sampled contacts and diagnostics, `edit_motion` to revise beats/steps/controls and artistic settings, and `preview_motion` to inspect posed or rig contact sheets. `render_motion` exports the saved draft as transparent sprites and preserves its source. New revisions never overwrite old assets. Loop endpoints are validated and invalid edits rejected. Metrics describe sampled physical behavior, not an automatic guarantee of natural animation.

## Layered standalone VFX (v0.5)

Use `get_effect_schema` then `create_effect` to author original layered effects using particles, rings, orbs, bolts, arcs and beams. Coordinates are normalized to the sprite canvas (x right, y down); layer times are normalized to the clip. Layers are composited in list order, with normal alpha or additive blending. Bounded opacity and scale curves control each layer; seeded particles are deterministic. `inspect_effect`, `edit_effect` and `preview_effect` support immutable revisions and isolated layer previews. Output includes `vfx-source.json`, PNG frames and sheet. Existing render_effect presets and character-attached Art cues remain separate; the standalone VFX graph does not automatically attach to character rigs. Effects are single-shot in this version. Visual quality requires actual image review.

## Agent benchmark (v0.6)

See [agent benchmark](agent-benchmark.md) for fixed prompts, the manifest, 19 objective checks, and a separate blind visual rubric. A scripted Docker baseline runs in CI. Live Codex and Claude runs must be performed with an authenticated local client; their results are not implied by CI success.
