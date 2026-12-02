# Editable source formats, version 1

Both definitions use JSON. The executable schema is in `studio/geometry.py`. Run `python -c 'import json; from studio.geometry import Character; print(json.dumps(Character.model_json_schema(), indent=2))'` to inspect it. Substitute `Motion` for the animation schema. Unknown fields and primitive types are rejected. Complete, renderable documents are in [the examples directory](../examples/).

## Character

A character contains a name, canvas dimensions, a palette mapping single alphanumeric symbols to six-digit RGB colors, and a parent-first list of bones. Canvas coordinates grow right and down. The joint arrangement and component geometry encode proportions. Each bone has a unique ID, an optional parent, local joint position, local pivot, rotation in degrees, positive XY scale, visibility, z-order, geometry and optional replacement geometry for individual directions. Use an empty view list to hide a component from that direction.

```json
{"version":1,"name":"Pendant","canvas":[32,32],"palette":{"a":"#f0cd75","b":"#805638"},"bones":[
  {"id":"chain","position":[16,8],"geometry":[{"type":"line","points":[[0,0],[0,6]],"color":"b"}]},
  {"id":"gem","parent":"chain","position":[0,6],"geometry":[{"type":"patch","points":[[-2,0]],"rows":["..a..",".aba.","abbba",".aba.","..a.."]}]}
]}
```

Pixel and cluster primitives draw points. Lines join successive points. Polygons fill their enclosed area. Rectangles and ellipses accept top-left and bottom-right bounds. A curve samples a quadratic Bézier from three points. Patches and textures draw rectangular arrays of palette symbols at one local origin. A dot skips a pixel. A mask clears marked pixels from the current component. Render order is stable at equal z. A joint inherits its parent's matrix. The local matrix translates the joint, rotates and scales it, then offsets the local pivot. Attached details therefore share the transform. Draw order and visibility affect compositing independently of joint hierarchy.

## Animation

Each track names an existing bone. Keys have normalized, strictly increasing times in [0,1]. They specify additive angle and XY translation, a visibility flag, z-offset, and an optional view override. Use a view override to select previously authored alternate geometry at that pose. Motion can be sampled at a new resolution or frame count without writing to the character.

```json
{"version":1,"name":"Swing","interpolation":"linear","tracks":{"gem":[{"t":0,"angle":-18},{"t":0.5,"angle":18},{"t":1,"angle":-18}]}}
```

Linear interpolation blends numeric transforms. Step interpolation holds each key. Discrete properties hold until the next key. Looping clips sample frame i at i/N. One-shot clips include both endpoints and sample at i/(N−1), with a single frame at time zero. FPS controls playback and export timing. Intensity multiplies animated angles and translations.

The ZIP stores the locked character in `source/character.json`, motion in `source/animation.json`, and edited ordering, original sample count, per-frame motion overrides and raster replacement indices in `source/timeline.json`. The root `animation.json` describes the exported pixels, dimensions, timing, loop flag, normalized bottom-center pivot and top-left sheet rectangles. GIF frame durations round cumulative playback time to centiseconds. Full-frame GIF encoding preserves repeated exposures and the exact frame count.

Optional `reaches` constraints solve a two-segment chain analytically after key sampling. Set `upper`, `lower`, and `tip` to connected joint IDs, choose a bend sign of 1 or -1, and specify target keys with normalized time and `dx`/`dy` in the upper joint parent's coordinates. The two solved segments use unit scales. Reach angles override their sampled rotations. Out-of-range targets clamp to the closest reachable distance. Use this for aimed hands or authored planted feet.
