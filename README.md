<div align="center">

# PixelAsset MCP

**2D Sprite Maker · Web Studio & PixelAsset MCP**

Design a character once, animate it across poses, and export transparent sprites. Use the browser studio directly or give an AI agent the same editing workflow through MCP.

![Release candidate](https://img.shields.io/badge/version-1.0.0--rc.1-8b344d)
![MCP](https://img.shields.io/badge/MCP-30%20tools-5865F2)
![Docker](https://img.shields.io/badge/Docker-local-2496ED)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Quickstart](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/quickstart.md) · [Source](https://github.com/mangaltepe/2DSpriteMaker/tree/feature/pixelasset-mcp) · [CI](https://github.com/mangaltepe/2DSpriteMaker/actions) · [Benchmark](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/agent-benchmark.md)

</div>

> **Release candidate:** PixelAsset MCP is currently available on the **feature/pixelasset-mcp** branch. The previous web studio remains on main. Automated Linux amd64 engine, Docker and MCP integration tests passed; live Codex/Claude testing and visual evaluation are still pending. A public registry image has not been published yet.

## Choose your starting point

| Goal | Where to start | First thing to try |
| --- | --- | --- |
| Design in the browser | [Web Studio guide · Türkçe](WEB-STUDIO.md) on `main` | Choose **Progressive V5 → Mock** to explore five local character designs, then lock one and animate it. |
| Work with an AI agent | [MCP quickstart](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/quickstart.md) on `feature/pixelasset-mcp` | Build the local Docker image, register the MCP server, and ask your agent to render a character preview. |
| Inspect the artwork | [Character turnarounds](examples/generative/turnarounds.png) and [motion studies](examples/artistic/) | Compare silhouettes across views and follow the timing of a strike, spell or dodge. |

## What is PixelAsset?

PixelAsset is a local game-asset engine that gives AI agents structured tools to build, inspect, revise and export pixel-art assets. Instead of generating unrelated images for every frame, it saves a character's geometry, materials and rig as reusable data and renders that same character across poses and camera angles.

- **Characters:** original volumetric geometry, modular anatomy, clothing, equipment, material palettes and lighting.
- **Animation:** 16 motion presets or authored choreography, inverse kinematics, foot contacts, editable beats and artistic controls.
- **VFX:** six composable procedural primitives, up to 16 layers and 768 particles, with editable curves and seeded effects.
- **Local execution:** CPU rendering, Docker isolation, no engine-side AI API key or hosted rendering service.
- **Repeatable outputs:** transparent PNG sprites, sprite sheets, animation metadata and editable JSON sources. Edits produce new asset IDs rather than overwriting the original.

Your MCP client supplies the AI model; any subscription or model charges depend on that client.

## Engine gallery

The following are existing renders from the underlying engine, not new live Codex or Claude benchmark outputs.

![Five independently designed characters using the same walk animation](examples/generative/walk.gif)

| Heavy sword attack | Spell casting | Dodge |
| :---: | :---: | :---: |
| <img src="examples/artistic/heavy-strike/performance.gif" width="160" alt="Heavy sword attack"> | <img src="examples/artistic/fire-release/performance.gif" width="160" alt="Spell casting"> | <img src="examples/artistic/dodge/performance.gif" width="160" alt="Dodge"> |

[Character turnarounds](examples/generative/turnarounds.png) · [Artistic motion examples](examples/artistic/) · [Original geometry design](docs/generative-design.md)

## Quickstart

Requirements: Git, Docker (Linux containers), and an installed, authenticated MCP-compatible client such as Codex CLI or Claude Code.

Clone the release-candidate branch:

```sh
git clone -b feature/pixelasset-mcp https://github.com/mangaltepe/2DSpriteMaker.git PixelAsset
cd PixelAsset
```

### Windows / Docker Desktop

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-pixelasset.ps1 -Client codex -Build
```

For Claude Code, use `-Client claude` instead. For a different output folder, use `-Output "D:\PixelAssetOutput"`.

### Linux / macOS

```bash
bash scripts/setup-pixelasset.sh codex "$HOME/PixelAssetOutput" --build
```

Replace `codex` with `claude` for Claude Code. Only Linux amd64 has automated container coverage at present.

Restart the client after registration. The default output directory is `PixelAssetOutput` in your home directory (or the directory you supplied on Linux/macOS). Do not mount your entire home directory.

### Prebuilt test image

A successful [verification run](https://github.com/mangaltepe/2DSpriteMaker/actions/runs/47327386249) provides a Linux amd64 Docker image artifact and sample assets. Download `pixelasset-mcp-linux-amd64`, extract the ZIP, verify the archive against SHA256SUMS, then run:

```sh
docker load -i pixelasset-mcp-linux-amd64.tar.gz
```

Run the setup script without the build option afterwards. GitHub Actions artifacts expire; if the download is unavailable, use the source build above.

[Full setup instructions](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/quickstart.md)

## Try your first prompt

> Use PixelAsset MCP to create an original adult fantasy mage with burgundy clothing and a silver staff. Design editable geometry, inspect multiple angles and revise the character if necessary. Then produce a 16-frame walk, 24-frame spell-casting animation and a separate layered fire effect. Preserve the character identity, export transparent PNG sprite sheets and report the actual asset IDs and output paths.

The agent should use the engine's tools rather than generate unrelated images or invent output files.

## How it works

```mermaid
flowchart LR
    U["User"] --> A["Codex / Claude / MCP client"]
    A <-->|"MCP stdio"| S["PixelAsset Docker container"]
    S --> C["Character geometry + rig"]
    S --> M["Choreography + animation"]
    S --> V["Layered VFX"]
    C --> R["CPU renderer"]
    M --> R
    V --> R
    R --> O["Local PNG + JSON workspace"]
```

The agent can iterate: create, inspect a rendered preview, edit the underlying data, and render again. Preview images are available through MCP; whether the model can see them depends on its client.

## MCP tool catalog

| Group | Tools |
| --- | --- |
| Discovery and workspace (4) | `list_capabilities`, `list_assets`, `inspect_asset`, `review_asset` |
| Basic character tools (4) | `create_character`, `inspect_character`, `edit_character`, `preview_asset` |
| Creative geometry (7) | `get_design_schema`, `create_design`, `inspect_design`, `patch_design`, `edit_component`, `set_lighting`, `preview_design` |
| Animation (9) | `get_motion_schema`, `analyze_animation`, `render_animation`, `get_animation_schema`, `create_motion`, `edit_motion`, `inspect_motion_draft`, `preview_motion`, `render_motion` |
| VFX (6) | `render_effect`, `get_effect_schema`, `create_effect`, `inspect_effect`, `edit_effect`, `preview_effect` |

**30 tools** in total. Creative geometry supports loft, extrude, Bézier, revolve, mesh and compose. Standalone effects support particles, ring, orb, bolt, arc and beam.

## Output format

Each generated asset is stored under its own ID. Files vary by asset type:

```text
PixelAssetOutput/
└── <asset-id>/
    ├── preview.png
    ├── sheet.png
    ├── animation.json
    ├── frames/
    ├── character.json
    ├── design-sheet.png
    ├── motion-draft.json
    └── vfx-source.json
```

Use the PNGs and frame metadata in your game engine. MCP exports are currently PNG/JSON, not native Unity or Godot animation assets. Character DNA and motion/FX source files allow further edits.

## Verification and roadmap

| Milestone | Status |
| --- | --- |
| MCP and Docker foundation | Automated tests passed |
| Agent tools and asset inspection | Automated tests passed |
| Creative geometry and material editing | Automated tests passed |
| Editable motion and animation | Automated tests passed |
| Layered VFX | Automated tests passed |
| Scripted agent benchmark | 19/19 technical checks passed |
| v1.0 release candidate | Automated tests passed |
| Live Codex and Claude tests | Pending |
| Independent visual quality assessment | Pending |
| Public Docker registry release | Pending |

The scripted benchmark uses the MCP SDK, not a live LLM. Technical success is not a guarantee of artistic quality. See the [benchmark protocol](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/agent-benchmark.md) to run your own comparison.

## Security and limitations

The recommended container configuration disables network access, uses a read-only container filesystem and mounts only a dedicated output directory. The engine accepts bounded structured data, not arbitrary executable code. There is no telemetry. AI client authentication remains outside the engine. Standalone VFX cannot yet attach automatically to the character rig. Windows registration and ARM64 runtime behavior have not been verified in CI.

## Documentation

- [Installation and testing](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/quickstart.md)
- [MCP engine and API guide](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/pixelasset-mcp.md)
- [Agent benchmark](https://github.com/mangaltepe/2DSpriteMaker/blob/feature/pixelasset-mcp/docs/agent-benchmark.md)
- [Legacy web studio documentation (Türkçe)](WEB-STUDIO.md)
- [Architecture](docs/architecture.md)

## Contributing

Test the candidate with your agent and open a [GitHub issue](https://github.com/mangaltepe/2DSpriteMaker/issues) with the client/model, OS, Docker version and reproducible error or visual feedback. Never include API keys or private project data.

## License

[MIT](LICENSE).
