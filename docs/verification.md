# Verification record

The original 13 tests passed in a clean Python 3.12 virtual environment installed from requirements.txt. The suite exercises three authored masters and nine animations, repeatable pixel output, forward and inverse kinematics, full-count GIF encoding, invalid primitives, malformed AI JSON, missing joints, provider failures, request limits, cancellation, owner isolation, both mock generation workflows, frame deletion, metadata, transparency and sprite-sheet pixel round trips.

Chromium exercised creating a project, generating five mock concepts, editing an arm angle, locking a master, animating an eleven-frame walk, playback, onion skinning, approval, downloading a Godot ZIP, reloading the project and reopening the clip. The character workspace also fit a 390-pixel viewport without horizontal page overflow.

Godot 4.7.2 imported an exported project headlessly. A SceneTree script loaded the SpriteFrames resource and verified an eleven-frame walk at 13 FPS with looping disabled.

OpenAI requests were tested with injected responses and failures. This environment had no user key and its initial outbound policy denied api.openai.com. Live generation quality, model entitlement, billing and vision refinement remain unverified. The Unity ZIP contents and importer generation were tested, but the Unity Editor was unavailable for an import run. The Docker image built with a trusted CA supplied as a BuildKit secret. Its default command started as a non-root user, initialized SQLite and served a seeded project and animation presets from the running container. No character-sheet reference image accompanied the pasted specification.


The volumetric extension passed the expanded 21-test suite. Its benchmark includes 324 sampled frames at three resolutions, comparison sheets, optional GLB inspection in Blender, Chromium workflow verification and a non-root Docker render. [Detailed results](volumetric.md)

The organic animation extension passed 31 tests. Its benchmark compares both volumetric samplers at 72 settings and records stance, reach, mass and equipment trajectories. Chromium exercised pose editing, diagnostics, source comparison, resampling and export. Godot opened the edited clip. [Technical report](organic-motion.md)

The V4 suite passed 40 tests. All 48 three-generation comparison GIFs were played in Chromium at their encoded durations. The browser workflow exercised a 12-frame lightning spell, baseline and effect previews, editing an event, saving a second clip, restoring artistic settings after reload and downloading the pass sequences. Alpha-compositing the five ordered PNGs reconstructed each exported frame byte for byte. Godot 4.7.2 loaded the edited spell at 12 FPS with the expected 12 frames and one-shot playback. A second render compared each of the 1,728 V2/V3/V4 RGBA tiles against its saved comparison sheet. Every pixel matched. The CPU Docker image built and rendered a 96-pixel spell as its non-root user. The container reconstructed the frame exactly from its exported passes. Live provider quality and Unity Editor playback remain unverified. [V4 benchmark and limitations](artistic-motion.md)
