# Browser Studio (beta)

Public URL: https://mangaltepe.github.io/sprite-maker/

A standalone Turkish responsive studio using Pyodide 0.27.7, the pinned Python rig/render engine at d44870809cfd5cce76dc57cc1d9a8702a6b51776, and local browser rendering. No hosted Python server is required. The first visit downloads WebAssembly dependencies and Python source. Cloud LLM calls are optional and direct to the selected vendor; keys are not persisted. Use restricted temporary keys; browser extensions and third-party scripts can access page state. For production use the existing server-side studio instead.

Supports Mock (five fixtures), OpenAI, Anthropic, Gemini, Groq and loopback Ollama (configure OLLAMA_ORIGINS for the exact Pages origin; browser local-network access and provider CORS may restrict calls). Browser mode supports the volume/1 concept schema, importing character-dna/2 JSON, validated organic/1 choreography, V4 rendering, camera, frame count, transparent sprite sheets and ZIP export. It does not replace the full progressive V5 component editor, SQLite project storage, or Image Engine.

The website is published as an isolated public/sprite-maker directory in the existing mangaltepe.github.io Astro site; existing portfolio content is untouched. Live browser rendering and authenticated vendor calls require validation on a real browser.
