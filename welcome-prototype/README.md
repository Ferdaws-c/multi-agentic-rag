# Space web workspace

On Windows, follow the [Windows setup guide](../docs/WINDOWS_SETUP.md), then
run `.\start.ps1 -Web` from the repository root.

On macOS, follow [local setup](../LOCAL_SETUP.md) and start the web UI from the repository root:

```sh
./welcome-prototype/start.command
```

Open [Space](http://127.0.0.1:8502/). The web workspace shares the project's
chat history, document index, and connected sources with the Streamlit app.
Use **Chat settings** to choose AI-generated answers or exact quotes. AI
answers use the local Foundry model configured in the project. The model
checks every chat turn using recent context. It can reply conversationally,
ask for clarification, or start source research. The first chat message may
need to download or load the model. **Automatic** can answer short definitions from a
named saved page with a citation. When the entire question matches a single FAQ
in the Library, Space shows its original answer with a citation. Other source
questions use the multi-agent workflow. Choose **Deep research** to request that workflow or **Quick search** for the existing
single-pass document and named-page lookup.

**Library** sits beneath **New chat**. It supports indexing and previewing
documents, browsing and querying SQLite databases read-only, saving public
HTTPS pages, and copying the local MCP configuration. Saved conversations
appear under **Recent chats**, where you can open or delete them.

To run a separate instance with isolated data, pass both a port and a
workspace folder:

```sh
./welcome-prototype/start.command --port 8504 --workspace /path/to/test-workspace
```

## Hero artwork

The built-in ImageGen tool produced the image in `dist/assets/orbit.webp`,
which was compressed to WebP. A WebGL layer rotates the planet's cloud
texture and moves light and dust along the original rings. The still image
remains available for
reduced motion and browsers without WebGL.

ImageGen prompt:

> Use case: stylized-concept. Generate a widescreen 3:2 or wider cinematic web hero background, a photorealistic orbital view of a ringed exoplanet, seen against very dark near-black violet outer space with tiny precise pinprick stars. Right-biased composition for a website: the round planet's center at 74% width and 52% height, diameter 49% of image height, rings very broad angled diagonally from bottom-left to upper-right, photographic and physically dimensional. The planet is stormy dark purple with a narrow sunlit magenta-lilac rim across its upper left and warm coral light grazing the far upper edge. The great dark bands of icy rings have fine dusty texture and a bright raspberry/peach grazing glint. On the far right and behind the rings a restrained muted chestnut-magenta nebula. Keep left 42% almost entirely dark, sparsely starred negative space for a large white text overlay. Leave breathing room at edges. Modern sci-fi film still, ultra polished, luminous without blowing out, black shadows, no bright areas behind the left half, no text, letters, logos, UI, diagrams, people, illustration outlines, or watermarks.

## Space icon

The built-in ImageGen tool created the transparent brand mark. A 192 px copy
is used in the header, start button, and chat. A 64 px copy is the favicon.

> Use case: logo-brand. Create one simple premium app icon glyph for Space, a cinematic private RAG research workspace with a dark plum, pink and coral ringed planet hero. A single round softly shaded orchid-purple planet with one bold continuous diagonal orbit ring (rising lower left to upper right). Highlight the top-left of the sphere ivory-pink and the ring pale blush, with a restrained peach highlight. One tiny bright ivory circular satellite on the upper-right orbit edge if readable. Angular tilt and glyph silhouette reminiscent of the ringed planet in a sci-fi sky but extremely simple, iconic, almost flat with only two or three main shades. Should stay instantly recognizable at 16 pixels and look polished at 128 pixels. Center the compact mark, fill about 80 percent of a square canvas. Transparent background, no background tile, no drop shadow around glyph, no excessive halo, no starscape, no letters, no text, no watermark. Clean crisp vector-like edges in a raster image. One icon only.


## Atmosphere texture

The built-in ImageGen tool created the cloud map in `dist/assets/planet-clouds.webp`.
The renderer wraps the map around a sphere and makes one turn every 24 seconds.

> Use case: stylized-concept. Create a single wide rectangular cylindrical (equirectangular) cloud texture atlas for the surface of a fictional ringed gas giant in a cinematic astronomy website. This is the FLAT material unwrapped on a rectangle so it can be mapped onto a 3D sphere, NOT a photograph of a globe. Entire canvas is 100 percent covered with swirling, nearly horizontal bands of violet, mauve, deep orchid, and lavender cloud weather. Rich fine detail, layered wisps, a few medium elliptical storms, irregular dusky purple belts, and a few pale pink highlights. Smooth flat unlit material, evenly exposed from left to right without a light source. Clear detail in the midtones. Make the cloud band structure and approximate colors match at the far left and right to allow wrapping, with natural unobtrusive transition. The bands flow gently from left to right; never diagonal at a global scale. Fine realistic fluid atmospheric texture, no text, grid, borders, solid edges, glow, background, stars, ring, or circle. Wide landscape orientation.
