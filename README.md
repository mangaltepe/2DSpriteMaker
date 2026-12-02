# 2D Sprite Maker

A browser-based pixel character and animation editor with a 2D rig engine, a volumetric CPU renderer, a reference-conditioned image engine, and portable game-asset exports. Open the studio to inspect five original development characters. Lock one as a master, animate its joints, and export the result.

![Bramble Warden walking in eleven frames](examples/bramble-warden-walk.png)

## Volumetric character workflow

Select **Volumetric engine** in Character Studio and choose **96** for the canvas. With the local Mock provider, generate five concepts, inspect a mesh beside its pixel rendering, edit the materials or hide an equipment layer, then lock a master. Animation Studio can sample the same motion at different frame counts and camera angles. The optional modular ZIP includes the character GLB and four-view layer plates.

![Knight, wizard and rogue turnarounds](examples/volumetric/turnarounds.png)

[Engine guide and measured visual benchmark](docs/volumetric.md) · [Side-by-side comparison with the 2D Rig engine](examples/volumetric/rig-comparison.png)

## Run locally

Use Python 3.12. Run these commands from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn studio.app:app --host 127.0.0.1 --port 3000
```

Open the studio on port 3000 in a browser. On Windows, use `.venv\Scripts\activate` to activate the environment.

## Make an asset

1. Open **Settings**. **Mock** runs authored fixtures and procedural volume variations offline. To generate from your own description, enter your OpenAI key and select **OpenAI**. The server checks the key against the models endpoint. Your account needs access to `gpt-4.1` for planning and vision and `gpt-image-1` for images.
2. In **Projects**, create a project. Describe a character, optionally attach up to three references, choose an engine and generate five concepts. The rig engine asks for layered geometry. The image engine asks for four-view turnarounds. The volumetric engine constructs all views from a validated character DNA document.
3. Compare concepts and switch views. **Inspect** opens the portrait, turnaround, bone transforms, visibility, palette and editable source. To revise one design, change the description and use **Regenerate**. **Lock character** saves a snapshot for animation.
4. In **Animation Studio**, choose a preset or custom description, frame count, dimensions, FPS or duration, facing direction, looping and intensity. Play the clip, scrub frames or use onion skinning. Regenerate a frame, replace it with an uploaded image or delete it. Review a clip to mark it approved or rejected. Existing clips retain their original master.
5. Use **Asset Library** to reopen a clip. In **Export**, select the target and layout. Download the ZIP. Every pack includes the PNG sequence, sprite sheet, JSON and GIF. Rig exports also include the editable definition, motion, skeleton, palette, layers and timeline. Uploaded replacement pixels are in the PNG sequence.
6. For **Godot 4**, extract the pack inside a project and assign `animation.tres` to an AnimatedSprite2D. For **Unity 2022.3 LTS**, extract into an Assets subfolder, select `animation.json`, and choose **Assets → Import Sprite Maker Animation**. Keep one copy of the Editor script in the project. Each engine ZIP includes its import instructions.

## Organic animation

In Animation Studio, try a 12-frame **Heavy sword attack**, **Relaxed walk** or **Dodge** with a locked volumetric character. **Inspect motion** shows support, skeleton and trajectories. **Edit key poses** adjusts timing and pose curves. **Resample saved motion** renders a new variation locally. [Old/new visual comparison](examples/organic/comparison.png) · [Technical report and benchmarks](docs/organic-motion.md)

## Development and verification

```sh
python -m unittest discover -s tests -v
python -m examples.generate
```

The example generator writes three original character sources, three motion sources, transparent stills and nine sheets into [examples](examples/). Idle has six frames, walk eleven and attack nine. Compare these outputs after a renderer change. For quick development, the frontend is served directly by FastAPI with no frontend build step.

See the [architecture](docs/architecture.md), [character and animation DSL](docs/dsl.md) and [verification record](docs/verification.md).

## Deployment

Run one Uvicorn worker per instance. Keys, active jobs and cancellation handles are process-local. Put an HTTPS reverse proxy in front of port 3000 and persist the SQLite directory. The application reads exported environment variables. To load the example configuration in a POSIX shell, copy `.env.example` to `.env`, edit it, and run `set -a; . ./.env; set +a` before starting Uvicorn. Keep API keys in the studio's session settings.

```sh
docker build -t sprite-maker .
docker volume create sprite-data
docker run --rm -p 127.0.0.1:3000:3000 -v sprite-data:/app/data -e SPRITE_HTTPS=1 sprite-maker
```

Use `SPRITE_HTTPS=1` behind TLS. For local HTTP testing use its default value of 0. The cloud start command binds to `0.0.0.0`. Live generation needs outbound HTTPS to `api.openai.com`. Projects are private to the browser's HttpOnly ownership cookie, which lasts for 90 days. Preserve that cookie to reopen projects. Losing it loses access through the UI. Provider keys are held in server memory for one hour. A restart clears those keys and stops in-flight work. Completed projects survive in SQLite.

## Limits

The editor accepts 1–64 frames, 1–60 FPS, 16–256 pixels per dimension, and up to three concurrent jobs by default. It caps image uploads, geometry, request counts, visual feedback iterations and estimated cost per job. Each provider call reserves the configurable amount in `.env.example` against the job budget. These are local estimates. Actual charges depend on provider pricing, and a cancelled request can still incur charges.

Mock mode demonstrates rendering, editing and export with fixed designs and preset motions. Custom prompt interpretation requires the real provider. AI artwork and turnaround accuracy depend on model output. Use the view controls, visual critique, source editor and frame replacement to inspect results. The 2D Rig engine uses articulated 2D geometry. The Volumetric engine solves full-body humanoid choreography, planted steps and inertial secondary motion on CPU. The image engine preserves a shared canvas and aligns grounded poses, but cannot guarantee consistent anatomy across model calls. This MVP uses browser ownership rather than cross-device accounts. See the verification record for the integrations exercised in this environment.

For a managed build proxy with a private CA, supply the trusted bundle as a BuildKit secret, for example `docker build --secret id=build_ca,src=/etc/ssl/certs/ca-certificates.crt -t sprite-maker .`. The certificate mount exists only during dependency installation.
