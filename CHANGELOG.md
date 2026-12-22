# CHANGELOG

## [1.8.0] - 2026-12-22

### Added
- **Vectorized Chunk Scanner (`tm4mc_scanner.py`):** Scans Amulet `sub_chunks` directly with NumPy palette-index masks, early surface-scan exit, automatic fallback for unsupported chunk layouts, and empty-section fast-skipping.
- **Compact Binary `TMS1` Cache Format:** Replaces per-chunk `np.savez_compressed` payloads with a flat 3,588-byte binary buffer inside `.wmtt4mc` caches, while remaining backwards-compatible with legacy cache files.
- **Pipelined Cache-to-Render Scheduling:** Renders completed snapshots to PNG frames immediately (with priority) while remaining backups continue building caches on a shared persistent `ProcessPoolExecutor`.
- **Intra-World Multi-Core Sharding:** Splits large single-world or small-batch jobs across multiple CPU cores using region-disjoint hardlinked shards for Java (`.mca`) and hardlink-probed (or disk-checked copy) shards for Bedrock (`db/`).
- **RAM-Aware Frame Gating & Retry Queue:** Limits concurrent frame renders based on live available RAM to prevent `MemoryError` on large unscaled canvases, and retries any memory-constrained frames serially after the main pool finishes.
- **Selective Archive Extraction:** Skips unneeded archive directories (`entities`, `poi`, `playerdata`, `stats`, `advancements`) and unused Java dimensions while keeping `level.dat`, `levelname.txt`, `datapacks`, and Bedrock `db/` intact.

### Changed
- **Hardware-Sized Worker Pool:** Replaces reactive CPU-polling auto-tuning and the hardcoded 8-worker cap with a steady persistent process pool targeting ~85% CPU, paired with a 4-slot archive extraction limiter and dead-PID stale lock recovery.
- **Edition-Aware Chunk Ordering:** Reads Bedrock worlds in LevelDB little-endian `(cx, cz)` key order and Java worlds in Anvil region locality order, calling `world0.unload()` every 1,024 chunks to keep memory flat.
- **Vectorized Cache Rendering:** Pre-classifies each cache's block lookup table once per frame and renders pixel/heightmap slices via NumPy indexing.
- **Progress, ETA & Logging:** Uses a 30-second rolling weighted global throughput window for ETA, displays both completed frames and ready caches, averages active progress across workers, and logs cache scan progress every 2,000 chunks with live `chunks/s` rate and elapsed time.
- **Cache Mode Safety:** Preserves the rule that persistent sidecar `.wmtt4mc` caches are only created for `Original (no scaling)` runs with manual crop disabled; scaled or cropped runs use temporary auto-deleted caches.
- **Repository Hygiene:** Untracked `Output/tm4mc-setup.exe` and old build/counter artifacts, added `.copilotignore` and workspace search exclusions, and updated `export_ai_context.py --diff`.

### Fixed
- **High-Resolution Frame Labels:** Disabled Pillow's decompression-bomb limit in `_overlay_frame_label` so large aligned canvases (e.g., >179 MP) receive labels instead of failing silently, and stripped cache suffixes (`_overworld_surface`, etc.) for clean cache-only filenames.
- **`Keep frame PNGs` Wiring:** Properly connected the UI checkbox to `opt.keep_frames` so both `frames/` and `frames/aligned/` are preserved when enabled and deleted together when disabled.
- **Cached Render Variable Shadowing:** Fixed a variable name collision in `render_cached_world_map` where pixel index arrays overwrote the output resolution target.
- **Stop Behavior:** Clicking **Stop → Partial GIF** during cache prep now finishes rendering any already-completed caches into a partial GIF instead of aborting before frame output; **Stop → Immediate** terminates active worker pools cleanly.
- **Single-Run `in_progress` Counts:** Queue entries are no longer counted as actively running until workers begin processing them.



## [1.7.1] - 2026-05-07

### Added
- **Auto-crop mode**: New `Auto crop to 90% rendered areas` option that samples frames, finds rendered chunk coverage, and applies an automatic crop.
- **Auto-crop result summary in UI**: Crop section now shows the final computed bounds after sampling.

### Fixed
- **Frozen Windows build worker relaunch issue**: Added `multiprocessing.freeze_support()` at app startup to prevent extra GUI relaunches in packaged builds.
- **Hill shading consistency**: Replaced per-frame percentile normalization with fixed absolute scaling so shading/tint remains stable across frames and runs.
- **Cache + crop fallback behavior**: When a cache-backed frame has no chunks inside the selected crop, rendering now outputs an empty cropped frame instead of falling back to raw scan/render.
- **Auto-crop connectivity and contraction logic**: Auto-crop now uses cardinal connectivity and contracts the emptiest edge iteratively until the target fill threshold is reached.

### Changed
- Timelapse Dimension dropdown now shows friendly labels (`Overworld`, `The Nether`, `The End`) while preserving canonical internal dimension IDs.
- Output cache dimension label updated from `Nether` to `The Nether`.

## [1.7.0] - 2026-05-05

### Added
- **Cache build progress & ETA**: Now shows real-time chunk count and estimated time remaining during cache pre-build phase, separate from rendering progress.
- **Improved stop/close reliability**: Fixed critical deadlock that prevented stopping or closing the app during cache building; workers now respond immediately to stop requests.
- **UI refinements**:
  - Cache mode help text moved to clickable `?` button with bulleted list format (cleaner UI).
  - Combobox styling made explicit: timelapse dropdowns (Dimension, Video resolution, Hill shading) now white when active; cache mode dropdown white when editable, grey when disabled.
  - Cache mode auto-disabled for non-Original video resolutions (cache building only enabled at Original scale).

### Fixed
- **Stop/Close deadlock during cache build**: Workers were suspended by psutil but never resumed before `cancel_event` was set, causing `pool.terminate()` to fail silently. Fixed by resuming workers before signaling cancellation.
- **Worker thread hang on cache build failure**: `pool.join()` in exception handlers had no timeout, allowing hung worker threads to block graceful shutdown forever. Now joins with 5-second timeout in daemon thread.
- **Cache build progress invisible**: Prebuild loop never passed `progress_cb` to `build_snapshot_cache()`. Now shows per-chunk progress, total chunks to scan, and real-time ETA.

### Changed
- Cache building now occurs in separate "Cache Creation Progress" phase with its own ETA, resetting progress bar when rendering begins.
- UI labels and status messages clarified to distinguish cache prep from rendering.

## [1.6.0] - 2026-05-04

### Added
- Pre-render cache building: When output cache mode is enabled, snapshots are cached before rendering instead of after.
- ETA enhancements for long raw renders: Live raw chunk-scan progress parsing with dynamic ETA updates.
- Bedrock world quick-scan estimator for more accurate early ETA.
- Stop/Close hard-termination infrastructure with 3-way stop prompt (partial GIF / immediate / cancel).
- Pause/resume child processes during stop/close confirmation dialogs.

### Fixed
- `RuntimeError` crash on Windows when passing sync primitives to ProcessPoolExecutor tasks.
- ETA severe underestimation early in long raw renders.
- Orphan Python worker processes after stop/close.

## [1.5.0] and earlier

See GitHub Releases page for historical versions.
