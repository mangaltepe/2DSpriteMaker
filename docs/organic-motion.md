# Organic motion for volumetric characters

The volumetric animation job now saves a versioned choreography alongside the locked character DNA. The same score drives the preview, an edited clip and the exported frames. It runs on the existing CPU renderer. The Rig and Image engines keep their own animation paths.

## Try it

1. Generate volumetric concepts in Mock mode, then lock a knight, wizard or rogue.
2. In Animation Studio choose **Heavy sword attack**, **Relaxed walk** or **Dodge**. Start at 96×96 and 12 frames. **Performance direction** controls posture, weight, preparation time, follow-through, accessory response and grounding.
3. Scrub the timeline. **Inspect motion** displays the solved skeleton, support foot, root path (green), centre of mass (yellow) and equipment tip (pink). **Show legacy** renders the corresponding previous preset at the same camera angle and sample times. A custom action may have no legacy counterpart. A replaced PNG carries no pose measurements of its own.
4. Open **Edit key poses**. Select a phase, adjust pelvis height, torso twist, hand height, weight distribution or tangent, and render a new clip. The curve shows the authored pelvis channel before constraints. The original remains in the clip list.
5. **Resample saved motion** uses the selected clip's master and score with the chosen frame count, intensity, FPS, camera and loop setting. Frame replacements and overrides belong to their original timeline. Export includes the PNG sequence, sheet, GIF, engine-specific metadata and editable JSON in the existing locations.

## How the engine produces a frame

| Stage | Implementation |
|---|---|
| Choreography | A validated score contains 2–32 timed beats over normalized time, duration in seconds, root trajectory, weight distribution, torso and gaze orientation, both hand targets, weapon orientation, impact markers, knee and elbow limits, and a gait or up to 12 explicit footsteps. Footstep offsets accumulate in centimetres. |
| Pose curves | Nonuniform cubic Hermite interpolation shares a derivative on each side of a pose. A beat can override individual channel tangents in units per normalized cycle. Tension scales the automatically computed slopes. Equal endpoint values and zero tangents create a deliberate hold. The wrist follows a normalized cubic quaternion curve with hemisphere alignment. |
| Coordination | Root, lower spine, chest, neck, clavicles and head distribute lean and twist. The chest reads an offset phase to produce overlap. Character personality changes posture, arm carriage, stride and weight. The arcanist has a shorter stride and steadies the staff. |
| Constraints | Each arm and leg uses a three-dimensional two-link reach solution and a bend plane. Pelvis height respects reachable leg lengths. Lateral balance correction increases continuously as the opposite foot leaves the ground. A simple chest clearance protects cross-body hand targets. |
| Contact | Gaits prescribe a stance fraction and virtual travel per cycle. During stance the active sole landmark remains fixed relative to the moving belt. The foot rolls from heel through flat to toe. The swing curve matches horizontal belt velocity at handoff. Authored steps use stationary world anchors between lifts. |
| Secondary motion | The compiler samples the solved body on a fixed physical clock, derives accelerations at the head, cape hanger, hips, sleeve and grip, and integrates damped springs. Cycles solve the discrete periodic fixed point for displacement and velocity rather than warming up and forcing the last sample to match. Random-access rendering uses cubic Hermite interpolation of both states. |
| Deformation | Vertex weights blend adjacent influences at flexible shoulders, elbows, hips, knees, chest and cape. The hem, loose sleeves, hair and beard receive weighted offsets. Rigid plates and hand-held objects retain their attachment transforms. The layered palette, depth buffer and material renderer are shared with archived clips. |

The organic pose has 23 joint transforms. It includes the original 16 attachment names plus chest, neck, distal cape, two clavicles and two toes. Root serves as pelvis and the existing spine serves as lower spine. The older `volume-motion/1` format still dispatches to the original sampler. New clips use `organic/1`. The optional GLB remains a rest-pose asset.

## Authoring and provider integration

Coordinates use X anatomical right, Y up and Z forward. Root positions are offsets from the resting pelvis. Hands are relative to the shoulder in chest space. Torso, gaze and equipment orientation use degrees. A positive support value shifts weight to the right. The committed demonstration scores are complete, editable authoring examples. [Knight score](../examples/organic/sentinel/choreography.json) · [Wizard score](../examples/organic/arcanist/choreography.json) · [Rogue score](../examples/organic/scout/choreography.json)

The director receives the prompt, character DNA, requested action and schema. It returns one complete score or selects a local preset and personality. A caller can also supply a validated score directly. Sixteen offline performances cover breathing, three walks, run, sprint, jump, landing, two attacks, two spell actions, defense, dodge, hit reaction and death. A score can use its own action name.

Looping clips omit the repeated last sample. One-shots include their endpoint. Explicitly looping a one-shot closes its curves, solves the periodic spring state and adds a return phase if the endpoint or foot placement differs. Playing a collapsed death pose back to standing needs that return interval. FPS controls exposure time in the export. The authored duration defines the time scale for the spring solve.

The optional critic receives the approved view, ordered pose sheet, marked impacts, phase and joint trajectories, support and mass data, reach errors and weapon tips. It can revise performance controls or one validated beat per iteration. This shares the existing per-job budget and limit of two reviews. Resampling works offline. Mock mode uses the presets and accepts explicit scores. Real provider planning and critique were exercised with injected responses only.

## Visual benchmark and engineering findings

Each adjacent pair shows the original volumetric sampler on the left and organic motion on the right. The character DNA, canvas, material configuration, 38° camera, frame times and renderer match. Three representative action pairs span 64, 96, 128 and 256 pixels and 8, 12, 16, 24, 32 and 64 frames. The 72 GIFs and 72 transparent comparison sheets contain 1,872 paired exposures. Sixteen additional 12-frame GIFs show the preset vocabulary. [Contact sheet](../examples/organic/comparison.png) · [Preset previews](../examples/organic/presets/)

| Character | Observed in the rendered comparison | Evidence |
|---|---|---|
| Cinder Vow, knight | The original attack largely extends an arm. In the new wind-up the shield lifts and the hips drop. The lead foot steps first, the chest turns through the strike and the cape trails during recovery. The blade is easiest to read in the wind-up. It can merge with the shield or dark cloth during the carry. | [GIF](../examples/organic/sentinel/96/12.gif) · [Trajectories](../examples/organic/sentinel/trajectories.png) |
| Meridian Seer, wizard | The staff stays more upright while the torso shifts over the support foot. The robe hem changes shape as a foot passes underneath. The long robe still conceals much of the heel-to-toe movement at native resolution. | [GIF](../examples/organic/arcanist/96/12.gif) · [Trajectories](../examples/organic/arcanist/trajectories.png) |
| Thorn Courier, rogue | The previous dodge leans the figure sideways. The new dodge compresses both legs, travels laterally, catches on the leading foot, then recovers while the cape continues moving. | [GIF](../examples/organic/scout/96/12.gif) · [Skeleton](../examples/organic/scout/skeleton.png) · [Trajectories](../examples/organic/scout/trajectories.png) |

Reviewing the initial velocity graphs exposed spikes when support changed from one foot to two. Blending support according to foot clearance removed that jump. A second visual pass separated the knight's raised blade from its torso during anticipation and shortened the staff-side arm swing. The plots overlay both systems. For the older rig the chest uses the equivalent point on its single spine. The skeleton sheets and raw 121-sample traces come from the organic solver.

## Reproduction

Use the normal application dependencies. For the benchmark generator install Matplotlib in the development environment, then run the following from the repository root.

```sh
python -m unittest discover -s tests -v
python -m examples.benchmark_motion
```

The generator records render-call timings, peak process RSS and request counts. Each unique time is rendered once per character and resolution. Reused times retain their measurement. The first organic render for a character includes spring compilation. PNG/GIF encoding and disk I/O are outside the frame timers. Peak process RSS includes model buffers, encoding, plots and cached images. [Raw measurements](../examples/organic/measurements.json)

| Native canvas | Legacy ms/frame | Organic ms/frame |
|---|---:|---:|
| 64×64 | 4.77 | 9.74 |
| 96×96 | 5.86 | 6.62 |
| 128×128 | 7.62 | 8.44 |
| 256×256 | 21.59 | 22.56 |

These are medians of the 18 sequence means per resolution on this host. The first size bears the one-time compilation cost. Peak benchmark process RSS was 185.1 MiB. All 72 comparisons used zero provider requests. In each 121-sample trace the maximum drift of the tracked stance landmark, ankle target error during stance and ground penetration measured 0.0000 cm at the recorded precision. The knight's estimated mass centre moved 15.55 cm laterally and vertically. The rogue covered 32.51 cm laterally. These are model-space diagnostic measurements. Pixel rounding and robe overlap affect what the eye sees.

The 31-test suite covers schema bounds, interpolation derivatives and explicit tangents, reach singularities and limits, ground contact and foot sliding, deterministic spring and pose sampling, identity and grip preservation, editing, provider response validation, original-engine compatibility and export round trips. Chromium exercised an organic clip from master lock to pose edit, replay, Godot export, reload and local resampling. Godot 4.7.2 opened the edited 12-frame asset at 12 FPS with looping off. Unity package contents were checked. Unity Editor integration and a live OpenAI run remain unverified.

## Remaining limitations

- The mass estimate and balance correction use a humanoid proxy. Ground is flat. The solver limits elbows and knees, guards the chest and validates planted targets. It does not simulate terrain, external forces, collisions between all surfaces, or contact of a weapon with another actor. A sole landmark on the ground cannot guarantee that every cloth vertex clears the ground.
- The cape has two articulated sections. Other soft details use limited skin weights and acceleration-driven offsets. Separate tangling strands, chain links, full cloth collisions and muscle corrective shapes remain open. Gaze is an orientation channel. There is no scene-object tracking.
- At 64 pixels a thin blade, moving highlights and small hand details can disappear on individual frames. Armor and long robes obscure joints in some views. Three shots were compared across the full matrix. The other presets have 12-frame previews and numerical tests. Professional animation quality across all prompts and views remains an artistic review task.
- Compression and extension come from pelvis travel, bent limbs and weighted geometry. The engine keeps bone lengths fixed. It has no volume-preserving muscle or squash-and-stretch model.
- The pose editor covers selected controls. The remaining channels and constraints are available through the schema. Project storage and package exports include the score and rendered pixels. Export of a skinned, animated 3D clip remains open.
- PixelFX's staged actions, stepped exposures, interpolation and impact timing informed the analysis. The character motions, code and assets here were authored for this engine. No PixelFX artwork, code or dependencies were imported. [Reference revision and license](https://github.com/patch-gg/pixelfx/tree/5294518ce7c72e48b6100a744596e0acf57f2826)

### Continuous foot roll

Gait heel strike, flat stance, toe-off and swing now meet with zero angular speed at each pivot transition. The existing stance anchor, lift curve and stride displacement remain unchanged. This avoids sudden ankle velocity at contact without adding frame-history dependence.

### Anatomical clearance and gait balance

Cross-body hand targets use a smooth clearance window near the torso rather than a hard height threshold. Gait receives a small fore/aft balance correction from the contact-weighted support interval and a COM proxy. The correction fades near leg reach limits and is disabled by grounding=0; authored non-gait steps remain unchanged. This is a heuristic, not a full rigid-body dynamics simulation.
