# Verification record

The original 13 tests passed in a clean Python 3.12 virtual environment installed from requirements.txt. The suite exercises three authored masters and nine animations, repeatable pixel output, forward and inverse kinematics, full-count GIF encoding, invalid primitives, malformed AI JSON, missing joints, provider failures, request limits, cancellation, owner isolation, both mock generation workflows, frame deletion, metadata, transparency and sprite-sheet pixel round trips.

Chromium exercised creating a project, generating five mock concepts, editing an arm angle, locking a master, animating an eleven-frame walk, playback, onion skinning, approval, downloading a Godot ZIP, reloading the project and reopening the clip. The character workspace also fit a 390-pixel viewport without horizontal page overflow.

Godot 4.7.2 imported an exported project headlessly. A SceneTree script loaded the SpriteFrames resource and verified an eleven-frame walk at 13 FPS with looping disabled.

OpenAI requests were tested with injected responses and failures. This environment had no user key and its initial outbound policy denied api.openai.com. Live generation quality, model entitlement, billing and vision refinement remain unverified. The Unity ZIP contents and importer generation were tested, but the Unity Editor was unavailable for an import run. The Docker image built with a trusted CA supplied as a BuildKit secret. Its default command started as a non-root user, initialized SQLite and served a seeded project and animation presets from the running container. No character-sheet reference image accompanied the pasted specification.


The volumetric extension passed the expanded 21-test suite. Its benchmark includes 324 sampled frames at three resolutions, comparison sheets, optional GLB inspection in Blender, Chromium workflow verification and a non-root Docker render. [Detailed results](volumetric.md)

The organic animation extension passed 31 tests. Its benchmark compares both volumetric samplers at 72 settings and records stance, reach, mass and equipment trajectories. Chromium exercised pose editing, diagnostics, source comparison, resampling and export. Godot opened the edited clip. [Technical report](organic-motion.md)
