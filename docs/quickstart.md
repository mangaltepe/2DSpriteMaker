# PixelAsset MCP — v1.0 release candidate

Local, MIT-licensed procedural pixel-art game asset engine. 30 MCP tools for editable 3D character geometry, animation choreography and layered standalone VFX. The engine uses CPU rendering and does not need an AI API key; your MCP host supplies its own model and authentication.

## Windows / Docker Desktop — test locally

Install Git, Docker Desktop (Linux containers), and an authenticated Codex CLI or Claude Code. Clone the development branch:

```powershell
git clone -b feature/pixelasset-mcp https://github.com/mangaltepe/2DSpriteMaker.git PixelAsset
cd PixelAsset
powershell -ExecutionPolicy Bypass -File .\scripts\setup-pixelasset.ps1 -Client codex -Build
```

For Claude Code, use `-Client claude`. You can use a different folder with `-Output "D:\PixelAssetOutput"`. If pixelasset is already registered, inspect it with your CLI and remove that specific entry before registering again. Restart the agent session after configuration.

Instead of building, download the `pixelasset-mcp-linux-amd64` artifact from a successful [verification run](https://github.com/mangaltepe/2DSpriteMaker/actions), extract its outer ZIP and verify the tar.gz against SHA256SUMS. Run `docker load -i pixelasset-mcp-linux-amd64.tar.gz`, then run the setup script without -Build. Artifact is Linux amd64, intended for x86-64 PCs with Docker Desktop. ARM64 is not verified.

## Linux / macOS

```sh
git clone -b feature/pixelasset-mcp https://github.com/mangaltepe/2DSpriteMaker.git PixelAsset
cd PixelAsset
bash scripts/setup-pixelasset.sh codex "$HOME/PixelAssetOutput" --build
```

Use claude instead of codex to register with Claude Code. The local build is native to your Docker platform; only Linux amd64 has CI coverage.

## First real task

Ask the agent:

> Use PixelAsset MCP tools only to create an original burgundy adult mage, not a chibi character. Use create_design and original geometry, render and inspect multiple views, revise the design if necessary, then create a 16-frame spell-casting animation and a separate layered fire effect. Save PNG sprite sheets and editable source data. Tell me actual asset IDs and relative output paths. Do not claim you inspected images unless you can see them.

Your files are stored under PixelAssetOutput. The engine creates separate asset IDs for edits; it cannot write outside the dedicated mounted folder by design. No network access or host credentials are passed into the container. The selected AI client still needs its normal authentication.

## Verify and report

[Agent benchmark](agent-benchmark.md) contains the three fixed prompts and objective checks. [Issue tracker](https://github.com/mangaltepe/2DSpriteMaker/issues) is the place for sanitized bug reports. Include OS, Docker version, client/model, tool name, error and sanitized asset JSON if useful. Do not include credentials, home paths or private projects.

## Stable release gate

This is a release candidate, not a stable production claim. Run actual Codex/Claude and visual checks first. Review and merge the development PR only when ready. Then update package version to 1.0.0, create an explicit v1.0.0 tag on main, and CI will publish the exact tested amd64 image to GHCR. Check package visibility before advertising a public pull command. Optional Docker Hub distribution needs repository secrets DOCKERHUB_USERNAME and DOCKERHUB_TOKEN (configure a Docker Hub repository and scoped token). Never commit tokens. No registry image is published by the candidate workflow. Source is public and existing web studio remains available.

Known limitations: no verified live client compatibility yet, standalone VFX graphs do not attach automatically to character rigs, art quality requires human inspection, and current export is PNG/JSON rather than native Unity/Godot assets. No telemetry.
