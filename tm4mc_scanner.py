"""Vectorized scanning helpers for Amulet chunks.

The module accepts block-ID callbacks from the application to remain independent
of TM4MC's palette and normalization implementation.
"""

from __future__ import annotations

import struct
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

import numpy as np


BlockIdFn = Callable[[Any], str]
NormalizeFn = Callable[[str], str]
_ORIENTATION_VERIFIED: Set[Tuple[type, type]] = set()
_LIGHT_KIND_CODES = {
    "generic": 0,
    "torch": 1,
    "soul_torch": 2,
    "lantern": 3,
    "soul_lantern": 4,
    "lava": 5,
    "glowstone": 6,
    "sea_lantern": 7,
    "shroomlight": 8,
    "froglight": 9,
    "campfire": 10,
    "soul_campfire": 11,
    "magma": 12,
    "candle": 13,
    "jack_o_lantern": 14,
    "copper_torch": 15,
}


def scan_column_surface_and_segments(
    get_block: Callable[[int, int, int], Any],
    lx: int,
    lz: int,
    y_min: int,
    y_max: int,
    include_segments: bool,
    raw_block_id: BlockIdFn,
    normalize_block_id: NormalizeFn,
    air_like: Set[str],
    transparent_like: Set[str],
    water_like: Set[str],
) -> Tuple[Tuple[bool, int, str], Tuple[bool, int, str], List[Tuple[int, int, str]]]:
    """Fallback column scanner; surface-only scans stop when both hits are found."""
    top_found = False
    top_y = y_min
    top_raw = "minecraft:air"
    dry_found = False
    dry_y = y_min
    dry_raw = "minecraft:air"
    segments: List[Tuple[int, int, str]] = []
    current_raw = None
    current_top = y_max
    current_bottom = y_max

    for y in range(y_max, y_min - 1, -1):
        try:
            block = get_block(lx, y, lz)
        except Exception as exc:
            message = str(exc).lower()
            if any(token in message for token in (
                "could not find actor", "cannot find actor", "compoundtag({})", "empty compound"
            )):
                block = None
            else:
                raise
        raw = raw_block_id(block)
        norm = normalize_block_id(raw)
        opaque = norm not in air_like and norm not in transparent_like
        if not top_found and opaque:
            top_found, top_y, top_raw = True, y, raw
        if not dry_found and opaque and norm not in water_like:
            dry_found, dry_y, dry_raw = True, y, raw

        if include_segments:
            if current_raw is None:
                current_raw = raw
                current_top = current_bottom = y
            elif raw == current_raw:
                current_bottom = y
            else:
                segments.append((current_top, current_bottom, current_raw))
                current_raw = raw
                current_top = current_bottom = y
        elif top_found and dry_found:
            break

    if include_segments and current_raw is not None:
        segments.append((current_top, current_bottom, current_raw))
    return (top_found, top_y, top_raw), (dry_found, dry_y, dry_raw), segments


def _get_palette(chunk: Any, raw_block_id: BlockIdFn, normalize_block_id: NormalizeFn,
                 air_like: Set[str], transparent_like: Set[str], water_like: Set[str]):
    palette = getattr(chunk, "block_palette", None)
    if palette is None:
        return None
    try:
        palette_items = [palette[i] for i in range(len(palette))]
    except Exception:
        try:
            palette_items = list(palette)
        except (TypeError, ValueError):
            return None
    if not palette_items:
        return None

    raw_values = [raw_block_id(item) for item in palette_items]
    normalized_values = [normalize_block_id(value) for value in raw_values]
    opaque_lut = np.asarray(
        [value not in air_like and value not in transparent_like for value in normalized_values],
        dtype=np.bool_,
    )
    dry_lut = opaque_lut & np.asarray([value not in water_like for value in normalized_values], dtype=np.bool_)
    return palette_items, raw_values, normalized_values, opaque_lut, dry_lut


def _get_section_keys(blocks: Any) -> Optional[List[int]]:
    if blocks is None:
        return None
    for attribute in ("sub_chunks", "sections", "_sections"):
        try:
            sections = getattr(blocks, attribute, None)
            if sections is None:
                continue
            keys = sections.keys() if attribute != "sub_chunks" else sections
            return sorted((int(cy) for cy in keys), reverse=True)
        except Exception:
            continue
    try:
        return sorted((int(cy) for cy in iter(blocks)), reverse=True)
    except Exception:
        return None


def _empty_scan_result(y_min: int, y_max: int, include_segments: bool) -> Dict[str, Any]:
    offsets = np.zeros(257, dtype=np.uint32)
    seg_top: List[int] = []
    seg_bottom: List[int] = []
    seg_raw: List[str] = []
    if include_segments and y_max >= y_min:
        offsets = np.arange(257, dtype=np.uint32)
        seg_top = [int(y_max)] * 256
        seg_bottom = [int(y_min)] * 256
        seg_raw = ["minecraft:air"] * 256
    return {
        "top_found": np.zeros((16, 16), dtype=np.uint8),
        "top_y": np.full((16, 16), int(y_min), dtype=np.int16),
        "top_raw": ["minecraft:air"] * 256,
        "dry_found": np.zeros((16, 16), dtype=np.uint8),
        "dry_y": np.full((16, 16), int(y_min), dtype=np.int16),
        "dry_raw": ["minecraft:air"] * 256,
        "offsets": offsets,
        "seg_top": seg_top,
        "seg_bottom": seg_bottom,
        "seg_raw": seg_raw,
    }


def _read_subchunk(chunk: Any, cy: int) -> Optional[np.ndarray]:
    blocks = getattr(chunk, "blocks", None)
    getter = getattr(blocks, "get_sub_chunk", None)
    if not callable(getter):
        return None
    try:
        section = np.asarray(getter(cy))
    except Exception:
        return None
    if section.shape != (16, 16, 16) or not np.issubdtype(section.dtype, np.integer):
        return None
    return section


def _verify_orientation(chunk: Any, cy: int, section: np.ndarray, palette_items: List[Any],
                        raw_block_id: BlockIdFn, normalize_block_id: NormalizeFn,
                        y_min: int, y_max: int) -> bool:
    get_block = getattr(chunk, "get_block", None)
    if not callable(get_block):
        return False
    base_y = cy * 16
    local_lo = max(0, int(y_min) - base_y)
    local_hi = min(15, int(y_max) - base_y)
    if local_lo > local_hi:
        return False
    local_mid = (local_lo + local_hi) // 2
    samples = ((0, local_lo, 0), (7, local_mid, 7), (15, local_hi, 15))
    checked = 0
    try:
        for lx, ly, lz in samples:
            world_y = base_y + ly
            palette_index = int(section[lx, ly, lz])
            if palette_index < 0 or palette_index >= len(palette_items):
                return False
            expected = normalize_block_id(raw_block_id(palette_items[palette_index]))
            actual = normalize_block_id(raw_block_id(get_block(lx, world_y, lz)))
            if expected != actual:
                return False
            checked += 1
    except Exception:
        return False
    return checked > 0


def scan_chunk_vectorized(
    chunk: Any,
    y_min: int,
    y_max: int,
    include_segments: bool,
    raw_block_id: BlockIdFn,
    normalize_block_id: NormalizeFn,
    air_like: Set[str],
    transparent_like: Set[str],
    water_like: Set[str],
    scan_stats: Optional[Dict[str, int]] = None,
) -> Optional[Dict[str, Any]]:
    """Scan surface or all-block chunk data using palette-index NumPy masks.

    Unsupported Amulet chunk layouts fall back to the early-exit column scanner.
    """
    if scan_stats is not None:
        scan_stats.setdefault("vectorized", 0)
        scan_stats.setdefault("empty_fast", 0)
        scan_stats.setdefault("fallback", 0)
    get_block = getattr(chunk, "get_block", None)
    if not callable(get_block):
        return None

    blocks = getattr(chunk, "blocks", None)
    section_keys = _get_section_keys(blocks)
    if section_keys == []:
        if scan_stats is not None:
            scan_stats["empty_fast"] = scan_stats.get("empty_fast", 0) + 1
        return _empty_scan_result(y_min, y_max, include_segments)

    def fallback() -> Optional[Dict[str, Any]]:
        if scan_stats is not None:
            scan_stats["fallback"] = scan_stats.get("fallback", 0) + 1
        return _scan_chunk_fallback(
            chunk, y_min, y_max, include_segments, raw_block_id, normalize_block_id,
            air_like, transparent_like, water_like,
        )

    palette_data = _get_palette(
        chunk, raw_block_id, normalize_block_id, air_like, transparent_like, water_like
    )
    if palette_data is None or section_keys is None:
        return fallback()

    palette_items, raw_values, _normalized_values, opaque_lut, dry_lut = palette_data
    # Verify indexing against Amulet's public block lookup before trusting array axes.
    first_section = None
    first_cy = None
    for cy in section_keys:
        if cy * 16 > y_max or cy * 16 + 15 < y_min:
            continue
        candidate = _read_subchunk(chunk, cy)
        if candidate is not None:
            first_section, first_cy = candidate, cy
            break
    orientation_key = (type(chunk), type(blocks))
    if first_section is None:
        return fallback()
    if orientation_key not in _ORIENTATION_VERIFIED:
        if not _verify_orientation(
            chunk, first_cy, first_section, palette_items, raw_block_id,
            normalize_block_id, y_min, y_max
        ):
            return fallback()
        _ORIENTATION_VERIFIED.add(orientation_key)

    top_found = np.zeros((16, 16), dtype=np.uint8)
    dry_found = np.zeros((16, 16), dtype=np.uint8)
    top_y = np.full((16, 16), int(y_min), dtype=np.int16)
    dry_y = np.full((16, 16), int(y_min), dtype=np.int16)
    top_raw = ["minecraft:air"] * 256
    dry_raw = ["minecraft:air"] * 256
    offsets = np.zeros(257, dtype=np.uint32)
    seg_top: List[int] = []
    seg_bottom: List[int] = []
    seg_raw: List[str] = []

    if not include_segments:
        for cy in section_keys:
            section_base = cy * 16
            if section_base > y_max or section_base + 15 < y_min:
                continue
            section = first_section if cy == first_cy else _read_subchunk(chunk, cy)
            if section is None:
                return fallback()
            lo = max(0, int(y_min) - section_base)
            hi = min(15, int(y_max) - section_base)
            slab = section[:, lo:hi + 1, :][:, ::-1, :]
            indices = slab.astype(np.int64, copy=False)
            valid = (indices >= 0) & (indices < len(raw_values))
            opaque = np.zeros(indices.shape, dtype=np.bool_)
            dry = np.zeros(indices.shape, dtype=np.bool_)
            opaque[valid] = opaque_lut[indices[valid]]
            dry[valid] = dry_lut[indices[valid]]
            y_values = section_base + np.arange(hi, lo - 1, -1, dtype=np.int32)

            for found_array, y_array, raw_array, mask in (
                (top_found, top_y, top_raw, opaque),
                (dry_found, dry_y, dry_raw, dry),
            ):
                hits = mask.any(axis=1).T
                pending = (found_array == 0) & hits
                if not pending.any():
                    continue
                first = mask.argmax(axis=1).T
                rows, cols = np.nonzero(pending)
                depth = first[rows, cols]
                found_array[rows, cols] = 1
                y_array[rows, cols] = y_values[depth].astype(np.int16)
                flat = rows * 16 + cols
                selected_indices = indices[cols, depth, rows]
                for flat_idx, palette_index in zip(flat, selected_indices):
                    if 0 <= int(palette_index) < len(raw_values):
                        raw_array[int(flat_idx)] = raw_values[int(palette_index)]
            if top_found.all() and dry_found.all():
                break
    else:
        height = int(y_max) - int(y_min) + 1
        if height <= 0:
            raise ValueError(f"Invalid Y range [{y_min}, {y_max}]")
        volume = np.zeros((16, height, 16), dtype=np.uint32)
        for cy in section_keys:
            section_base = cy * 16
            lo_world = max(int(y_min), section_base)
            hi_world = min(int(y_max), section_base + 15)
            if lo_world > hi_world:
                continue
            section = first_section if cy == first_cy else _read_subchunk(chunk, cy)
            if section is None:
                return fallback()
            lo_local, hi_local = lo_world - section_base, hi_world - section_base
            volume[:, lo_world - int(y_min):hi_world - int(y_min) + 1, :] = section[:, lo_local:hi_local + 1, :]

        indices = volume[:, ::-1, :].astype(np.int64, copy=False)
        valid = (indices >= 0) & (indices < len(raw_values))
        opaque = np.zeros(indices.shape, dtype=np.bool_)
        dry_mask = np.zeros(indices.shape, dtype=np.bool_)
        opaque[valid] = opaque_lut[indices[valid]]
        dry_mask[valid] = dry_lut[indices[valid]]
        y_values = np.arange(int(y_max), int(y_min) - 1, -1, dtype=np.int32)
        for found_array, y_array, raw_array, mask in (
            (top_found, top_y, top_raw, opaque),
            (dry_found, dry_y, dry_raw, dry_mask),
        ):
            hits = mask.any(axis=1).T
            first = mask.argmax(axis=1).T
            rows, cols = np.nonzero(hits)
            depth = first[rows, cols]
            found_array[rows, cols] = 1
            y_array[rows, cols] = y_values[depth].astype(np.int16)
            selected_indices = indices[cols, depth, rows]
            for row, col, palette_index in zip(rows, cols, selected_indices):
                if 0 <= int(palette_index) < len(raw_values):
                    raw_array[int(row) * 16 + int(col)] = raw_values[int(palette_index)]

        for column in range(256):
            lx, lz = column % 16, column // 16
            values = indices[lx, :, lz]
            transitions = np.flatnonzero(values[1:] != values[:-1]) + 1
            bounds = np.concatenate(([0], transitions, [height]))
            offsets[column] = len(seg_top)
            for start, stop in zip(bounds[:-1], bounds[1:]):
                palette_index = int(values[start])
                raw = raw_values[palette_index] if 0 <= palette_index < len(raw_values) else "minecraft:air"
                seg_top.append(int(y_values[start]))
                seg_bottom.append(int(y_values[stop - 1]))
                seg_raw.append(raw)
        offsets[256] = len(seg_top)

    if scan_stats is not None:
        scan_stats["vectorized"] = scan_stats.get("vectorized", 0) + 1
    return {
        "top_found": top_found,
        "top_y": top_y,
        "top_raw": top_raw,
        "dry_found": dry_found,
        "dry_y": dry_y,
        "dry_raw": dry_raw,
        "offsets": offsets,
        "seg_top": seg_top,
        "seg_bottom": seg_bottom,
        "seg_raw": seg_raw,
    }


def extract_cache_v2_layers(
    chunk: Any,
    scanned: Dict[str, Any],
    y_min: int,
    y_max: int,
    raw_block_id: BlockIdFn,
    normalize_block_id: NormalizeFn,
    air_like: Set[str],
    transparent_like: Set[str],
    water_like: Set[str],
) -> Dict[str, Any]:
    """Extract sparse surface under-layers, connectors, and emitters for one chunk."""
    under_raw: List[Optional[str]] = [None] * 256
    under_y = np.asarray(scanned["top_y"], dtype=np.int16).copy()
    result: Dict[str, Any] = {
        "under_raw": under_raw,
        "under_y": under_y,
        "connector_payload": b"",
        "light_payload": b"",
    }

    palette_data = _get_palette(
        chunk, raw_block_id, normalize_block_id, air_like, transparent_like, water_like
    )
    section_keys = _get_section_keys(getattr(chunk, "blocks", None))
    if palette_data is None or section_keys is None:
        return result
    _, raw_values, normalized_values, _, _ = palette_data
    normalized_by_raw = dict(zip(raw_values, normalized_values))
    sections: Dict[int, np.ndarray] = {}
    for cy in section_keys:
        section_base = cy * 16
        if section_base > y_max or section_base + 15 < y_min:
            continue
        section = _read_subchunk(chunk, cy)
        if section is None:
            return result
        sections[cy] = section

    def block_index(lx: int, y: int, lz: int) -> Optional[int]:
        section = sections.get(y // 16)
        if section is None:
            return None
        index = int(section[lx, y % 16, lz])
        return index if 0 <= index < len(raw_values) else None

    def block_name(lx: int, y: int, lz: int) -> Optional[str]:
        index = block_index(lx, y, lz)
        return raw_values[index] if index is not None else None

    def normalized_name(lx: int, y: int, lz: int) -> Optional[str]:
        index = block_index(lx, y, lz)
        return normalized_values[index] if index is not None else None

    def looks_non_full(name: str) -> bool:
        return any(token in name for token in (
            "slab", "stairs", "fence", "wall", "pane", "iron_bars",
            "door", "trapdoor", "torch", "button", "pressure_plate",
            "carpet", "rail", "sign", "ladder", "candle", "campfire",
            "chain", "rod", "flower", "sapling", "mushroom", "snow_layer",
        ))

    top_y = np.asarray(scanned["top_y"])
    top_found = np.asarray(scanned["top_found"])
    top_raw = scanned["top_raw"]
    dry_found = np.asarray(scanned["dry_found"])
    found_surface_ys = top_y[top_found.astype(bool)]
    if not found_surface_ys.size:
        return result
    surface_min_y = int(found_surface_ys.min()) - 15
    surface_max_y = int(found_surface_ys.max()) + 15
    for lz in range(16):
        for lx in range(16):
            if not top_found[lz, lx]:
                continue
            cell = lz * 16 + lx
            surface_y = int(top_y[lz, lx])
            surface_name = normalized_by_raw.get(str(top_raw[cell]), "")
            above = normalized_name(lx, surface_y + 1, lz)
            if above is not None and above not in air_like:
                surface_y += 1
                surface_name = above
            if not (
                surface_name in water_like
                or surface_name in transparent_like
                or looks_non_full(surface_name)
            ):
                continue
            if not dry_found[lz, lx]:
                continue
            for y in range(surface_y - 1, int(y_min) - 1, -1):
                candidate = normalized_name(lx, y, lz)
                if candidate is None:
                    continue
                if (
                    candidate not in air_like
                    and candidate not in transparent_like
                    and candidate not in water_like
                    and not looks_non_full(candidate)
                ):
                    raw = block_name(lx, y, lz)
                    if raw is not None:
                        under_raw[cell] = raw
                        under_y[lz, lx] = y
                    break

    connector_masks: Dict[int, int] = {}
    light_records: List[Tuple[int, int, int, int, int]] = []

    def connector_type(name: str) -> Optional[str]:
        if "fence" in name and "gate" not in name:
            return "fence"
        if "wall" in name:
            return "wall"
        if "glass_pane" in name or "pane" in name or "iron_bars" in name:
            return "pane"
        return None

    def emitted_level(name: str) -> int:
        if "magma" in name:
            return 3
        if "torch" in name:
            return 14
        if "candle" in name:
            return 3
        return 15

    def light_kind(name: str) -> int:
        for token in (
            "soul_torch", "copper_torch", "torch", "soul_lantern",
            "sea_lantern", "jack_o_lantern", "lantern", "lava", "glowstone",
            "shroomlight", "froglight", "soul_campfire", "campfire", "magma",
            "candle",
        ):
            if token in name:
                return _LIGHT_KIND_CODES[token]
        return _LIGHT_KIND_CODES["generic"]

    def is_light_emitter(name: str) -> bool:
        return any(token in name for token in (
            "torch", "lantern", "glowstone", "lava", "sea_lantern",
            "shroomlight", "froglight", "campfire", "magma", "candle",
            "jack_o_lantern",
        ))

    palette_candidates = []
    for palette_index, normalized in enumerate(normalized_values):
        kind = connector_type(normalized)
        emitter = is_light_emitter(normalized)
        if kind is not None or emitter:
            palette_candidates.append(
                (palette_index, normalized, kind, emitter)
            )

    for cy, section in sections.items():
        section_base = cy * 16
        if section_base > surface_max_y or section_base + 15 < surface_min_y:
            continue
        lo = max(0, int(y_min) - section_base, surface_min_y - section_base)
        hi = min(15, int(y_max) - section_base, surface_max_y - section_base)
        if lo > hi:
            continue
        section_ids = section[:, lo:hi + 1, :]
        for palette_index, normalized, kind, emitter in palette_candidates:
            positions = np.argwhere(section_ids == palette_index)
            if positions.size == 0:
                continue
            if kind is not None:
                for lx, local_y, lz in positions:
                    y = section_base + lo + int(local_y)
                    masks = 0
                    for bit, dx, dz in ((0, 0, -1), (1, 1, 0), (2, 0, 1), (3, -1, 0)):
                        nx, nz = int(lx) + dx, int(lz) + dz
                        if not (0 <= nx < 16 and 0 <= nz < 16):
                            continue
                        neighbor_index = block_index(nx, y, nz)
                        if neighbor_index is None:
                            continue
                        neighbor_name = normalized_values[neighbor_index]
                        neighbor_kind = connector_type(neighbor_name)
                        if neighbor_kind is not None or (
                            kind == "pane" and "glass" in neighbor_name
                        ) or (
                            neighbor_name not in air_like
                            and neighbor_name not in transparent_like
                            and neighbor_name not in water_like
                        ):
                            masks |= 1 << bit
                    cell = int(lz) * 16 + int(lx)
                    connector_masks[cell] = connector_masks.get(cell, 0) | masks

            if not emitter:
                continue
            for lx, local_y, lz in positions:
                cell_x, cell_z = int(lx), int(lz)
                surface = int(top_y[cell_z, cell_x])
                y = section_base + lo + int(local_y)
                if top_found[cell_z, cell_x] and surface - 15 <= y <= surface + 15:
                    light_records.append((
                        cell_x, cell_z, y - surface, emitted_level(normalized),
                        light_kind(normalized),
                    ))

    connector_records = [
        value
        for cell, mask in sorted(connector_masks.items())
        for value in (cell, mask)
    ]
    result["connector_payload"] = bytes(connector_records)
    result["light_payload"] = b"".join(
        struct.pack("<BBbBB", cell_x, cell_z, dy, level, kind)
        for cell_x, cell_z, dy, level, kind in sorted(light_records)
    )
    return result


def _scan_chunk_fallback(chunk: Any, y_min: int, y_max: int, include_segments: bool,
                         raw_block_id: BlockIdFn, normalize_block_id: NormalizeFn,
                         air_like: Set[str], transparent_like: Set[str],
                         water_like: Set[str]) -> Optional[Dict[str, Any]]:
    get_block = getattr(chunk, "get_block", None)
    if not callable(get_block):
        return None
    top_found = np.zeros((16, 16), dtype=np.uint8)
    top_y = np.full((16, 16), int(y_min), dtype=np.int16)
    dry_found = np.zeros((16, 16), dtype=np.uint8)
    dry_y = np.full((16, 16), int(y_min), dtype=np.int16)
    top_raw = ["minecraft:air"] * 256
    dry_raw = ["minecraft:air"] * 256
    offsets = np.zeros(257, dtype=np.uint32)
    seg_top: List[int] = []
    seg_bottom: List[int] = []
    seg_raw: List[str] = []
    col = 0
    for lz in range(16):
        for lx in range(16):
            top, dry, segments = scan_column_surface_and_segments(
                get_block, lx, lz, y_min, y_max, include_segments,
                raw_block_id, normalize_block_id, air_like, transparent_like, water_like,
            )
            flat = lz * 16 + lx
            if top[0]:
                top_found[lz, lx], top_y[lz, lx], top_raw[flat] = 1, top[1], top[2]
            if dry[0]:
                dry_found[lz, lx], dry_y[lz, lx], dry_raw[flat] = 1, dry[1], dry[2]
            if include_segments:
                offsets[col] = len(seg_top)
                for top_y_seg, bottom_y_seg, raw in segments:
                    seg_top.append(top_y_seg)
                    seg_bottom.append(bottom_y_seg)
                    seg_raw.append(raw)
                col += 1
    if include_segments:
        offsets[256] = len(seg_top)
    return {
        "top_found": top_found, "top_y": top_y, "top_raw": top_raw,
        "dry_found": dry_found, "dry_y": dry_y, "dry_raw": dry_raw,
        "offsets": offsets, "seg_top": seg_top, "seg_bottom": seg_bottom,
        "seg_raw": seg_raw,
    }


def _biome_name(value: Any) -> Optional[str]:
    if isinstance(value, str):
        name = value.strip().lower()
        if ":" in name:
            namespace, path = name.split(":", 1)
            return f"{namespace}:{path}" if namespace and path else None
        return f"minecraft:{name}" if name else None

    namespace = getattr(value, "namespace", None)
    base_name = getattr(value, "base_name", None)
    if namespace and base_name:
        return f"{str(namespace).lower()}:{str(base_name).lower()}"
    for attribute in ("identifier", "name"):
        candidate = getattr(value, attribute, None)
        if isinstance(candidate, str):
            name = _biome_name(candidate)
            if name:
                return name
    text = str(value).strip().lower()
    for token in text.replace("<", " ").replace(">", " ").split():
        if ":" in token:
            name = _biome_name(token.strip(",;()"))
            if name:
                return name
    return None


def extract_surface_biomes(chunk: Any, surface_y: np.ndarray) -> Optional[np.ndarray]:
    """Return a 16x16 [z, x] array of biome names for a chunk, if supported."""
    try:
        raw_biomes = getattr(chunk, "biomes", None)
        if raw_biomes is None:
            return None
        surface = np.asarray(surface_y)
        if surface.shape != (16, 16):
            return None

        dimension = getattr(raw_biomes, "dimension", None)
        if getattr(dimension, "name", None) == "ShapeNull":
            return None
        try:
            biome_shape = tuple(raw_biomes.shape)
            biomes = raw_biomes
        except Exception:
            biomes = np.asarray(raw_biomes)
            if biomes.ndim == 0:
                return None
            biome_shape = biomes.shape

        palette = getattr(chunk, "biome_palette", None)
        if palette is None:
            palette = getattr(raw_biomes, "palette", None)
        palette_names = None
        if palette is not None:
            try:
                palette_values = [palette[index] for index in range(len(palette))]
            except Exception:
                palette_values = list(palette)
            palette_names = [_biome_name(value) for value in palette_values]

        def name_at(value: Any) -> Optional[str]:
            if isinstance(value, (str, np.str_)):
                return _biome_name(str(value))
            if not np.issubdtype(np.asarray(value).dtype, np.integer):
                return None
            index = int(value)
            if palette_names is None or index < 0 or index >= len(palette_names):
                return None
            return palette_names[index]

        if len(biome_shape) == 2 and biome_shape == (16, 16):
            names = np.empty((16, 16), dtype=object)
            for x in range(16):
                for z in range(16):
                    names[z, x] = name_at(biomes[x, z])
            return names if any(value is not None for value in names.flat) else None

        if len(biome_shape) == 2 and biome_shape == (4, 4):
            quart_names = np.empty((4, 4), dtype=object)
            for x in range(4):
                for z in range(4):
                    quart_names[z, x] = name_at(biomes[x, z])
            if not any(value is not None for value in quart_names.flat):
                return None
            return np.repeat(np.repeat(quart_names, 4, axis=0), 4, axis=1)

        if (
            len(biome_shape) != 3
            or biome_shape[0] != biome_shape[2]
            or biome_shape[0] not in (4, 16)
        ):
            return None
        xz_size, vertical_size, _ = biome_shape
        quart_size = 4 if xz_size == 4 else 1
        blocks = getattr(chunk, "blocks", None)
        min_y = int(
            getattr(chunk, "min_y", getattr(blocks, "min_y", 0))
        )
        sampled = np.empty((xz_size, xz_size), dtype=object)
        for x in range(xz_size):
            for z in range(xz_size):
                lx = min(15, x * quart_size + (quart_size - 1) // 2)
                lz = min(15, z * quart_size + (quart_size - 1) // 2)
                world_y = int(surface[lz, lx])
                if quart_size == 4:
                    vertical_index = (
                        world_y // 4
                        if dimension is not None
                        else (world_y - min_y) // 4
                    )
                else:
                    vertical_index = world_y - min_y
                if dimension is not None and quart_size == 4:
                    start_y = getattr(raw_biomes, "start_y", None)
                    stop_y = getattr(raw_biomes, "stop_y", None)
                    if isinstance(start_y, (int, np.integer)):
                        vertical_index = max(int(start_y), vertical_index)
                    if isinstance(stop_y, (int, np.integer)):
                        vertical_index = min(int(stop_y) - 1, vertical_index)
                elif isinstance(vertical_size, (int, np.integer)):
                    vertical_index = max(0, min(int(vertical_size) - 1, vertical_index))
                sampled[z, x] = name_at(biomes[x, vertical_index, z])
        if not any(value is not None for value in sampled.flat):
            return None
        if quart_size == 4:
            sampled = np.repeat(np.repeat(sampled, 4, axis=0), 4, axis=1)
        return sampled
    except Exception:
        return None
