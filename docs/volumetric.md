# Volumetric character engine

**Try it.** In Character Studio select **Volumetric engine**, a pixel profile and **96** for the canvas. With the Mock provider, enter *knight*, *wizard* or *rogue* to get a family of five authored variations. Other descriptions open a mixed lineup. Open **Inspect** to compare the unpainted mesh and finished sprite, change equipment, hide a layer, or edit pigments, roughness, highlights and emission. Render changes and lock a concept. In Animation Studio select a preset, set the frame count and optionally enter a custom camera yaw. Use **Resample saved motion** to create another clip from the saved intent and master at a new frame count, FPS, intensity or angle. This uses zero provider requests. Pixel replacements and per-frame motion overrides stay with the original clip. The Export panel can include the hierarchical GLB and transparent layer plates.

New clips use the organic sampler described in the [motion guide and benchmarks](organic-motion.md). The original visual benchmark and legacy intent format are retained below.

## Backend decision and reference analysis

The existing Rig engine interprets local 2D patches and poses. The Image engine conditions image requests on saved views. Both expose design and animation operations, and the project document holds the locked master and a separate snapshot per clip. The third engine uses these same API, SQLite, timeline and export contracts. A volume concept adds a `dna` field alongside its PNG views. Old 2D character and image records remain readable.

We inspected PixelFX at revision `5294518ce7c72e48b6100a744596e0acf57f2826`, including its rig solver, posed actor, timed actions, frame painter, mathematical helpers, particle and light buffers, authoring guide and license notices. Three ideas informed this implementation: shade the posed surface, preserve the attachment of a detail to its owner, and review a sequence at sprite resolution before refining it. PixelFX separates additive light from color and samples seeded effects by age; these are useful precedents for a later effects pass. All geometry, characters, rig code, shaders and animations here are original. PixelFX is MIT-licensed with specific notices for third-party code and a separately licensed gallery font. No source, model, font or artwork was copied. [PixelFX repository](https://github.com/patch-gg/pixelfx/tree/5294518ce7c72e48b6100a744596e0acf57f2826)

Blender 4.3.2 ran headlessly on this host. A cold startup probe took about two seconds. The interactive path uses the in-process NumPy triangle rasterizer to sample one fragment per output pixel, with explicit control over silhouettes, depth and material ramps. The `Backend` protocol and injected renderer factory isolate it from planning. Pillow writes the resulting sprites. No GPU, graphics context or new runtime package is required.

The optional inspection command exports the same character to GLB and runs a trusted Blender script using Cycles on CPU. The generated reference image shows the mesh with ordinary 3D illumination for comparison. Install Blender 4.x through the system package manager or select its executable with `BLENDER_BIN`. The standard Docker image includes the complete pixel renderer. Blender is optional for the inspection command.

```sh
python -m examples.benchmark_volume
python -m studio.volume.blender_preview examples/volumetric/sentinel/dna.json knight-mesh.png
```

The Blender process uses factory settings, disables automatic script execution, uses two threads, and runs in a private temporary directory. A 90-second timeout, interruption or error ends the subprocess. Its script and argument list are application-owned. The web API does not launch Blender.

## Source data, geometry and motion

| Part | Implemented contract |
|---|---|
| Character DNA | `volume/1` stores identity, seed, build, height, breadth, face width, hair, headwear, cloak, weapon, profile, pigments, finishes, lighting and hidden layers. The version selects the canonical humanoid hierarchy and construction rules. Pydantic validates the vocabulary and ranges. Each benchmark directory contains a complete DNA document. |
| Geometry | Cross-section lofts vary their centre and radii along an axis. Pleated skirts use angular modulation. The cape is a shaped fabric panel. Relief plates have closed sides and a raised ridge. These generators build the face, helmet, hair locks, sleeves, boots, belt, shield, blade, grimoire, staff and crystal. Seeded variation affects hair length and tailoring. |
| Rig | Sixteen parent-first joints compose quaternion rotations and local translations. Bind-space attachments keep equipment on the hand and armor on its limb. Most meshes are rigid. The wizard's lower robe blends between pelvis and hip transforms. The three builds share named joints, so the same motion can be retargeted across them. |
| Motion | `volume-motion/1` describes action, anticipation, twist, reach, cycle count and optional joint tracks. Ordered rotation keys use eased shortest-arc quaternion interpolation. Offline presets include idle, walk, run, jump, attack, defend, cast, hurt, death and dodge. Locomotion uses two-link sagittal leg IK, stride phase and hip/shoulder counter-motion. Cape sway follows the phase. |
| Camera and raster | Four turnarounds share one mesh. Optional yaw accepts −180° to 180°. Orthographic projection uses fixed framing and integer output sample locations. A per-pixel depth comparison selects the visible triangle. Interpolated normals drive directional light, rim and specular response. Nearby depth differences darken contacts. |
| Pixel finish | The renderer maps intensity into fixed material ramps with cool shadows and warm highlights, binary alpha and selective edges. Retro adds grid-locked dithering. Six profiles change ramp count, shadow color or contrast. Color choices stay fixed throughout a sequence. |
| Semantic layers | Eight independently toggleable categories span the skeleton. Material edits affect the selected pigment or finish. Rendering a concept edit rebuilds meshes from its saved DNA and refreshes the views locally, with zero AI requests. Locked masters and existing animations retain their snapshots. |

Coordinates use centimetres, +Y up, +Z forward. The GLB uses metres. The JSON schemas are available from `studio.volume.spec.DNA.model_json_schema()` and `Intent.model_json_schema()`. Request a particular shoulder or hand pose by placing a normalized-time rotation track under its joint name. Angles are degrees. Exported sampling metadata records the original count, timeline edits, camera and per-frame motion overrides. Replaced raster frames are preserved as PNGs.

**AI workflow.** With OpenAI enabled, each concept uses a structured DNA request. Each animation uses one motion-planning request before local sampling. An enabled critic receives actual views or an eight-pose contact sheet and can propose a bounded typed patch. A design review can change pigments, headwear, cloak and light settings. A motion review can change timing, reach and twist. The motion critic has no path to mutate DNA. Invalid responses fail the job. The existing call and estimated-cost budgets apply. The offline path uses the authored parameter space; it does not interpret arbitrary prose.

**Resource bounds.** There are three build templates and bounded geometry generators, a 30,000-triangle check, canvases up to 256×256 and clips up to 64 frames. The web job manager limits active generations, checks project ownership and commits complete results atomically. Frames are scheduled individually off the event loop. Cancelling stops subsequent sampling and discards the result. An already-running CPU frame can finish. Production deployments continue to use one application worker. There is no separate OS sandbox or hard per-job memory quota for the in-process renderer.

## Export

All existing PNG, GIF, sheet, Unity and Godot formats use the same rendered frames. Volume ZIPs include DNA, intent and sampling JSON. The **Include GLB model and turnaround layers** option adds a portable rest-pose mesh hierarchy and visible-pixel plates of the four master views. Compositing all visible plates exactly reproduces the corresponding render. Plates record occlusion, so removing an occluding layer in an image editor cannot reveal hidden pixels. Disable it in the studio and rerender to reveal the geometry below. The GLB exposes rigid attachment nodes and material groups; it contains no baked clips or deforming skin.

## Visual benchmark

[Turnarounds](../examples/volumetric/turnarounds.png) · [Matched Rig/Volume comparison](../examples/volumetric/rig-comparison.png) · [Sampled motion contact sheet](../examples/volumetric/motion-contact.png) · [Blender inspection render](../examples/volumetric/sentinel/blender-preview.png)

Three adult-proportioned characters were rendered at 64, 96 and 128 pixels. Each has four turnaround views and 12-frame Idle, Walk and Attack clips at 12 FPS. The benchmark contains 27 transparent motion sheets and 27 GIFs. Clip exports retain the full frame count, including repeated poses. The comparison uses the existing Ember Knight, Tide Oracle and Dusk Strider fixtures at matching resolution. Only the side-by-side stills are normalized to the same bounding-box height. Animation sheets retain their native canvas and ground reference.

| Native resolution | Volume CPU ms/frame | Existing Rig CPU ms/frame |
|---|---:|---:|
| 64×64 | 4.41 | 0.66 |
| 96×96 | 6.01 | 0.63 |
| 128×128 | 8.35 | 0.65 |

These are medians of nine 12-frame sequence means per resolution on the development machine, excluding model construction, PNG/GIF encoding, network and storage. The benchmark used zero provider requests. Meshes ranged from 4,556 to 5,842 triangles. Raw timings, unique frame counts and triangle counts are recorded per run. [Measurements](../examples/volumetric/measurements.json)

**Visual findings.** The knight's stepped shoulder plates, shield and rear cape read as separate depths through rotation. The wizard's brim overlaps the face from the front and exposes the crown and hair from behind. The turquoise staff crystal remains identifiable against the darker robe. The rogue's asymmetric shoulder, sash and tapering cape distinguish the lighter silhouette. The older rig fixtures retain clearer large facial pixels. The slender volume characters use fewer pixels for eyes, fingers and edge-on blades. At 64 pixels these details can disappear for individual poses. Walk sequences preserve outfit identity and palette. Small moving highlights can still flicker. The motion contact sheet also shows the rigid chest and limited cloth response during attacks.

## Verification and remaining work

Automated tests cover bounded DNA, invalid model responses, deterministic rendering, joint attachment, camera projection, depth ordering, layer compositing, shared palettes, retiming, 8 versus 32 frames for one planning request, export metadata, cancellation during frame sampling and compatibility with the prior engines. Chromium exercised five concepts, material and layer editing, an 11-frame clip at 47° yaw, project reopening and modular ZIP download. The non-root Docker image rendered all four wizard views. Blender imported the GLB and produced the inspection PNG. Live OpenAI character generation and subjective critic quality have not been validated with a user key.

The present rig is a humanoid family. Free-form anatomy, arbitrary skeleton creation, general collision-aware skinning, full cloth simulation, procedural VFX events and animated GLB export remain future work. Contact shading is screen-space. Emissive materials brighten their own pixels; local light transport to adjacent surfaces is not implemented. Geometric detail and armor are editable through the available generators and semantic categories. Per-instance mesh sculpting and per-frame modular animation plates are outside this foundation.
