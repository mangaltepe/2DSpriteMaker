# PixelAsset V2 development preview

Not a stable release. Do not merge or tag until validation passes.

## Windows PowerShell

```powershell
git clone -b feature/creative-geometry-v1.1 https://github.com/mangaltepe/2DSpriteMaker.git
cd 2DSpriteMaker
docker build -f Dockerfile.mcp --build-arg PIXELASSET_VERSION=2.0.0-preview -t pixelasset-mcp:2.0-preview .
New-Item -ItemType Directory -Force "$HOME/PixelAssetOutput"
$path = "$HOME/PixelAssetOutput".Replace('\','/')
codex mcp add pixelasset-v2 -- docker run --rm -i --mount "type=bind,source=$path,target=/assets" pixelasset-mcp:2.0-preview
codex mcp list
```

Restart Codex and ask it to call list_capabilities, then get_creative_context. Use original geometry rather than templates. Keep the previous MCP configuration available for comparison.

## Release gates

- Full regression suite, Docker build and MCP handshake pass.
- End-to-end original geometry, motion, visual refinement, scene and export smoke tests pass.
- Unity and Godot import verified in actual editors.
- Compare same-model outputs with and without PixelAsset using identical briefs and comparable budgets.
- Continuous gait transitions remain unsupported; recovery footsteps are standalone proposals.
- Visual review requires an image-capable client. No aesthetic score or model training is provided.
