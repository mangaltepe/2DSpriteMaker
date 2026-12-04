# PixelAsset agent benchmark v1

Compare the same fixed prompts against the same local engine image. The CI scripted baseline validates engine and evaluator functionality; it is not a Codex/Claude score.

## Live agent protocol

1. Build PixelAsset MCP from the same commit for every run. Set up Codex or Claude Code as described in [pixelasset-mcp.md](pixelasset-mcp.md). Use a fresh dedicated workspace per run, and the same permissions. Do not give the agent access to benchmark reference outputs.
2. Print fixed tasks: `python -m pixelasset_mcp.benchmark tasks`. Start a fresh chat for each of the three prompts, run them unchanged, retain the actual returned asset IDs. Use only PixelAsset for asset creation. Record client/model/version and whether image content was visible. Use the same effort/time/tool budget across models; if a task fails, leave its role blank rather than invent IDs.
3. Create submission JSON: `python -m pixelasset_mcp.benchmark template > manifest.json`. Fill in actual model, client, task asset IDs and optionally measured time/tool calls. These fields are self-reported.
4. Evaluate from the repository root with dependencies installed:

```sh
python -m pixelasset_mcp.benchmark evaluate --workspace /path/to/output --manifest manifest.json --output report.json
```

Technical score: 19 binary checks over editable geometry, identity preservation, choreography, layer edits, lineage and actual frame contents. Missing or invalid task outputs earn zero for that task; no visual points are fabricated. Do not use a technical score as an aesthetics score.

## Blind visual assessment

An independent reviewer should evaluate native-resolution sprites and nearest-neighbor enlarged previews, plus animations at their declared FPS, without knowing model labels. Use each task's three visual rubric criteria; rate each 1–5 (1 unusable, 3 adequate, 5 polished). Record all raw scores and qualitative reasons separately. Report visual score only when all nine criteria are rated; repeat with at least three independent runs per model before drawing comparisons. The benchmark does not automatically verify the agent's visual reasoning or measure originality beyond the requested source structure.

## CI baseline

The existing Docker demo also writes benchmark-manifest.json and the evaluator produces benchmark-report.json. Both, along with generated assets, appear in the pixelasset-demo workflow artifact. No live model credentials or API calls are used in CI.
