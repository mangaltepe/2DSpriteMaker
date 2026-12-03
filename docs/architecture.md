# Architecture

A single FastAPI process serves the editor and owns generation jobs. The browser uses same-origin requests with an HttpOnly cookie. SQLite stores project documents containing the brief, concept sheets, locked master, clips and frame PNGs. A random cookie is hashed before it is used as the owner ID. Asset bytes are served only through owner-checked routes. Static files contain only the interface.

## Generation

The engine adapters registered in `studio/engines.py` implement asynchronous design and animation operations. All three produce the same four ordered views, portrait, palette and normalized frame sequence. The OpenAI adapter in `studio/providers.py` handles JSON-mode chat completions, image input for vision, transparent image generation and reference-conditioned image edits. It tracks requests and response usage and maps remote failures to sanitized messages. Keys stay in server memory and never enter the project documents. Mock mode supplies deterministic local fixtures and is identified in Settings and the workspace sidebar.

The procedural designer receives a character brief, references, schema and names of prior concepts. It returns data validated by Pydantic. The renderer interprets supported shapes and poses. The animation planner receives a snapshot of the full master plus the motion schema. The designer and planner can each use a bounded vision loop. The critic receives a rendered turnaround or a sampled contact sheet and can propose a replacement definition. Each revision passes validation before rendering.

The image designer generates a 2×2 turnaround and extracts its views from equal-sized cells. Each animation image request uses the approved direction view, requested movement, framing and phase. Optional critique selects individual frames for refinement. The processing pipeline uses a fixed field of view, binary alpha and nearest-neighbor resampling. Grounded motions can use a common baseline. Optional sequence-wide quantization shares one palette.

The job manager serializes mutations for each project, caps active generations, and publishes a new complete project document only on success. Cancellation and failures leave saved assets intact. One job result contains request counts, provider usage and a sanitized outcome. A project retains its last successful usage summary. The most recent preview is saved in the same transaction as its character or animation definition.

## Rendering and export

`studio/geometry.py` validates local geometry, compiles component rasters once per renderer, evaluates keyframes and composes world transforms. `studio/pixels.py` handles common image operations. `studio/exporting.py` packs the edited sequence and computes top-left frame rectangles and ground pivots from that exact layout. It builds Godot AtlasTexture subresources and packages a Unity Editor importer. Export names are sanitized and archive paths are generated internally.

PixelFX's README, MIT license and rig organization informed the choice to animate reusable components and render poses for inspection. The renderer, patches, characters and animations in this repository are original implementations. [PixelFX](https://github.com/patch-gg/pixelfx)


## Volumetric extension

The registry exposes a third adapter. The character architect returns versioned DNA and the motion director returns versioned full-body choreography. A backend factory compiles a trusted anatomical model into packed triangle buffers. The CPU backend samples the pose and orthographic camera for each frame, resolves depth and maps surface lighting into a sequence-wide palette. Rendered views and character DNA share the project snapshot; clips retain their master, motion and camera. Optional GLB and visible-layer exports are assembled from the locked master. A separate trusted Blender CLI can inspect the exported geometry on CPU.

Implementation, source formats, reference analysis, deployment choices and measured results are documented in the [volumetric engine guide](volumetric.md).

The CPU backend dispatches each saved motion by version. The organic sampler separates authored curves, limb constraints, deterministic spring compilation and mesh deformation. The Animation Studio inspection route uses the saved clip snapshot and its edited timeline. [Organic motion design and measurements](organic-motion.md)

## Artistic motion

The optional artistic score embeds the original organic choreography. Camera-dependent staging and the exposure clock feed the organic solver, then a surface hook adjusts flexible meshes and discrete lighting. Analytic emitters and swept ribbons share the character camera and depth buffer. The editor and export service replay the same saved plan. The pass manifest specifies how to reconstruct the final RGBA sprite. [V4 architecture and measurements](artistic-motion.md)

## Progressive character design

Character Studio selects V5 within the existing volumetric adapter. Projects persist a cheap five-concept lineup, then commit validated patches to the selected concept after each stage. Humanoid assets share the CPU renderer, organic sampler, artistic passes and export paths with earlier volumetric assets. Standalone skeletons can render and export independently of a clip. A version dispatcher reads both character formats. The renderer takes compiled meshes, attachment data and materials from either source. [V5 authoring, locking and rendering contract](generative-design.md)
