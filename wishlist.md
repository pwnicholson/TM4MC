# Timeline Maps for Minecraft (TM4MC) — Wishlist

A backlog of ideas to revisit after core stability and correctness are solid.

## Problems to fix
- Complete block recognition & `palette.json` overhaul using `PyMCTranslate` Java `26.2` + Bedrock `26.30` + Universal catalogs and all 62 official Mojang `MapColor` values.
- Authentic hill shading modes:
  - `none`: flat unshaded map colors.
  - `normal`: authentic Minecraft in-game map shading + water-depth shading (using stored `top_y` and `dry_y`).
  - `strong`: steeper multi-block drop contrast.
- **Strip-processed hill shading (1,024-row strips):** process hill shading in horizontal strips of `1024` rows with a 1-row border overlap above/below (writing shaded `uint8` back into `rgb` in-place) to eliminate full-canvas `float32` allocations and drop peak per-frame RAM dramatically for 16 GB PCs. Once implemented, lower the RAM-aware frame-render cap threshold accordingly (~6 GB per concurrent frame).
- Check remaining unknown blocks (`3` unknown block types reported in `unknown_blocks.json` on the End run; `34` reported on the Overworld sample run).


## Rendering speed & efficiency
- For a cache refresh/create mode, have it check hashes of the world backup to make sure the world file hasn't changed, then skip that file for cache creation, moving on to look for files that have either updated (hashes don't match) or are new with no caches
- Recovery from interrupted cache process
- Option to Enable Progressive outputs: generate an animated GIF as soon as 2 frames exist, then update/overwrite the GIF each time a new frame completes (so partial results are viewable if a run is cancelled).

## Crop / camera tools
- Condense mode for far-apart regions: collapse very large empty X/Z gaps between occupied areas, and draw divider markers so users can tell where space was removed.
- Auto-pan/auto-zoom through the timelapse to highlight regions of build activity (detect changes between consecutive frames).

## Color, palettes, and visuals
- Biome tint toggle: Off / Basic / Accurate.
  - Off: treat tintable textures as their default (roughly "plains").
  - Basic: apply a single fixed biome tint (plains) everywhere (faster).
  - Accurate: read biome data per column and apply biome-specific grass/foliage/water tint (slower).
- Flowers rendering toggle (render as full pixel vs treat as transparent) to reduce noise, while still allowing colorful flower fields.
- Torch rendering toggle (turn off torches)
- "Night mode" (advanced): dim all blocks except within a radius of light sources, accounting for light level falloff.

## Higher detail rendering
- "super resolution" mode (eg, 3x3 pixels per block) to show thin structures (fences, rails, flowers/torches as a small mark) based on block orientation/state. (would require caches to cache top 2 blocks, not just top block)

## Output formats & quality
- Based on dates derived from file data or file name, render with accurate relative timing, with timeline rendered at the bottom
- File size estimator for frames + final output. Warn if estimated size is large (eg >500MB, if it would leave less than 50 GB of space remaining, or if the file will be >20% of current free space on output drive).
- Optional output video (MP4/H.264, WebM) in addition to GIF (advanced). Likely requires user-provided `ffmpeg` path; explore bundling alternatives if feasible.




