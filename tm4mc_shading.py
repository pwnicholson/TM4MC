import numpy as np


# Per-biome multipliers in grass, foliage, water order.
BIOME_TINTS = {
    "plains": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "sunflower_plains": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "forest": ((218, 255, 212), (198, 250, 196), (255, 255, 255)),
    "flower_forest": ((218, 255, 212), (198, 250, 196), (255, 255, 255)),
    "birch_forest": ((255, 242, 210), (230, 255, 192), (255, 255, 255)),
    "old_growth_birch_forest": ((255, 242, 210), (230, 255, 192), (255, 255, 255)),
    "dark_forest": ((190, 230, 170), (168, 220, 158), (235, 245, 255)),
    "taiga": ((180, 220, 230), (172, 210, 220), (205, 235, 255)),
    "old_growth_pine_taiga": ((180, 220, 230), (172, 210, 220), (205, 235, 255)),
    "old_growth_spruce_taiga": ((180, 220, 230), (172, 210, 220), (205, 235, 255)),
    "snowy_taiga": ((205, 230, 245), (195, 220, 235), (195, 230, 255)),
    "jungle": ((185, 248, 158), (172, 242, 140), (210, 255, 235)),
    "sparse_jungle": ((185, 248, 158), (172, 242, 140), (210, 255, 235)),
    "bamboo_jungle": ((185, 248, 158), (172, 242, 140), (210, 255, 235)),
    "savanna": ((255, 224, 158), (255, 216, 142), (255, 245, 220)),
    "savanna_plateau": ((255, 224, 158), (255, 216, 142), (255, 245, 220)),
    "windswept_savanna": ((255, 224, 158), (255, 216, 142), (255, 245, 220)),
    "desert": ((255, 236, 180), (255, 232, 172), (255, 244, 220)),
    "badlands": ((255, 204, 132), (248, 210, 145), (255, 228, 194)),
    "eroded_badlands": ((255, 204, 132), (248, 210, 145), (255, 228, 194)),
    "wooded_badlands": ((255, 204, 132), (248, 210, 145), (255, 228, 194)),
    "swamp": ((170, 212, 125), (150, 195, 110), (140, 180, 190)),
    "mangrove_swamp": ((172, 225, 172), (145, 215, 155), (155, 205, 200)),
    "cherry_grove": ((255, 205, 220), (255, 180, 205), (225, 240, 255)),
    "pale_garden": ((205, 215, 205), (195, 205, 200), (230, 235, 245)),
    "meadow": ((225, 239, 198), (230, 239, 212), (235, 248, 255)),
    "snowy_plains": ((205, 230, 255), (205, 225, 240), (185, 225, 255)),
    "ice_spikes": ((220, 235, 214), (224, 238, 224), (210, 238, 255)),
    "grove": ((220, 235, 214), (224, 238, 224), (220, 244, 255)),
    "snowy_slopes": ((220, 235, 214), (224, 238, 224), (220, 244, 255)),
    "jagged_peaks": ((220, 235, 214), (224, 238, 224), (220, 244, 255)),
    "frozen_peaks": ((220, 235, 214), (224, 238, 224), (210, 238, 255)),
    "stony_peaks": ((238, 240, 218), (238, 240, 222), (240, 248, 255)),
    "ocean": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "deep_ocean": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "warm_ocean": ((255, 245, 220), (255, 245, 220), (255, 220, 170)),
    "lukewarm_ocean": ((255, 255, 255), (255, 255, 255), (242, 249, 255)),
    "deep_lukewarm_ocean": ((255, 255, 255), (255, 255, 255), (242, 249, 255)),
    "cold_ocean": ((220, 240, 255), (220, 240, 255), (175, 220, 255)),
    "deep_cold_ocean": ((220, 240, 255), (220, 240, 255), (175, 220, 255)),
    "frozen_ocean": ((210, 235, 255), (210, 235, 255), (205, 240, 255)),
    "deep_frozen_ocean": ((210, 235, 255), (210, 235, 255), (205, 240, 255)),
    "river": ((255, 255, 255), (255, 255, 255), (235, 248, 255)),
    "frozen_river": ((255, 255, 255), (255, 255, 255), (210, 238, 255)),
}


NON_SHADOW_BLOCK_SUBSTRINGS = (
    "torch",
    "lantern",
    "candle",
    "lever",
    "button",
    "pressure_plate",
    "tripwire",
    "rail",
    "sign",
    "flower_pot",
    "banner",
    "string",
    "carpet",
    "sapling",
    "seagrass",
    "kelp",
    "short_grass",
    "tall_grass",
    "fern",
    "dead_bush",
    "vine",
    "lichen",
    "amethyst_bud",
    "amethyst_cluster",
    "end_rod",
    "chain",
)


def apply_biome_tint(rgb, biome_ids, biome_lookup, tint_mask, strip_rows=1024):
    """Apply biome multipliers to grass, foliage, and water categories in-place."""
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError("rgb must be a uint8 array with shape (height, width, 3)")
    if biome_ids.shape != rgb.shape[:2] or tint_mask.shape != rgb.shape[:2]:
        raise ValueError("biome_ids and tint_mask must match the rgb height and width")

    biome_multipliers = {}
    for biome_id, raw_name in biome_lookup.items():
        name = str(raw_name).strip().lower().split(":")[-1]
        multiplier = BIOME_TINTS.get(name)
        if multiplier is not None:
            biome_multipliers[int(biome_id)] = multiplier

    strip_rows = max(1, int(strip_rows))
    for start in range(0, rgb.shape[0], strip_rows):
        end = min(rgb.shape[0], start + strip_rows)
        ids = biome_ids[start:end]
        kinds = tint_mask[start:end]
        pixels = rgb[start:end]
        for biome_id in np.unique(ids):
            multipliers = biome_multipliers.get(int(biome_id))
            if multipliers is None:
                continue
            biome_mask = ids == biome_id
            for tint_kind, multiplier in enumerate(multipliers, start=1):
                selected = biome_mask & (kinds == tint_kind)
                if np.any(selected):
                    pixels[selected] = (
                        pixels[selected].astype(np.uint16)
                        * np.asarray(multiplier, dtype=np.uint16)
                        // 255
                    ).astype(np.uint8)
    return rgb


def apply_hillshade_stripped(
    rgb,
    hmap,
    mode,
    dry_y=None,
    water_mask=None,
    strip_rows=1024,
    cast_shadow_mask=None,
    row_offset=0,
):
    """Apply Minecraft hill shading to rgb in-place using overlapping row strips."""
    mode = str(mode or "none").strip().lower()
    if mode == "none":
        return rgb

    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("rgb must have shape (height, width, 3)")
    if hmap.shape != rgb.shape[:2]:
        raise ValueError("hmap must have the same height and width as rgb")
    if rgb.dtype != np.uint8:
        raise TypeError("rgb must be a uint8 array")

    height, width = hmap.shape
    strip_rows = max(1, int(strip_rows))
    dry = np.asarray(dry_y) if dry_y is not None else None
    water = np.asarray(water_mask, dtype=bool) if water_mask is not None else None
    casts_shadow = (
        np.asarray(cast_shadow_mask, dtype=bool)
        if cast_shadow_mask is not None
        else None
    )
    if dry is not None and dry.shape != hmap.shape:
        raise ValueError("dry_y must have the same height and width as hmap")
    if water is not None and water.shape != hmap.shape:
        raise ValueError("water_mask must have the same height and width as hmap")
    if casts_shadow is not None and casts_shadow.shape != hmap.shape:
        raise ValueError("cast_shadow_mask must have the same height and width as hmap")

    gradient_hmap = hmap
    if casts_shadow is not None:
        gradient_hmap = hmap.copy()
        height_values = hmap.astype(np.int32)
        neighbor_sum = np.zeros(hmap.shape, dtype=np.int32)
        neighbor_count = np.zeros(hmap.shape, dtype=np.uint8)
        for row_offset, col_offset in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            target_rows = slice(max(0, row_offset), height + min(0, row_offset))
            target_cols = slice(max(0, col_offset), width + min(0, col_offset))
            source_rows = slice(max(0, -row_offset), height - max(0, row_offset))
            source_cols = slice(max(0, -col_offset), width - max(0, col_offset))
            neighbor_valid = casts_shadow[source_rows, source_cols]
            use_neighbor = (~casts_shadow[target_rows, target_cols]) & neighbor_valid
            neighbor_sum[target_rows, target_cols] += (
                height_values[source_rows, source_cols] * use_neighbor
            )
            neighbor_count[target_rows, target_cols] += use_neighbor

        non_casting = ~casts_shadow
        fallback = np.maximum(
            height_values - 1,
            np.iinfo(hmap.dtype).min,
        )
        replacement = fallback
        has_neighbor = non_casting & (neighbor_count > 0)
        replacement = np.where(
            has_neighbor,
            neighbor_sum // np.maximum(neighbor_count, 1),
            replacement,
        )
        gradient_hmap[non_casting] = replacement[non_casting].astype(hmap.dtype)

    for core_start in range(0, height, strip_rows):
        core_end = min(height, core_start + strip_rows)
        strip_start = max(0, core_start - 1)
        strip_end = min(height, core_end + 1)

        hs = gradient_hmap[strip_start:strip_end]
        strips = slice(strip_start, strip_end)
        rgb_strip = rgb[strips]

        if mode == "normal":
            north = np.empty_like(hs)
            north[0] = hs[0]
            north[1:] = hs[:-1]
            diff_n = hs.astype(np.int16) - north.astype(np.int16)

            multiplier = np.full(hs.shape, 232, dtype=np.uint16)
            multiplier[diff_n < 0] = 200
            multiplier[diff_n > 0] = 255

            if dry is not None and water is not None:
                ds = dry[strips]
                ws = water[strips]
                depth = hmap[strips].astype(np.int32) - ds.astype(np.int32)
                z = np.arange(
                    strip_start + int(row_offset),
                    strip_end + int(row_offset),
                    dtype=np.int32,
                )[:, None]
                x = np.arange(width, dtype=np.int32)[None, :]
                parity = (x + z) & 1

                water_multiplier = np.full(hs.shape, 135, dtype=np.uint16)
                water_multiplier[depth <= 8] = 180
                water_multiplier[depth <= 3] = 220
                water_multiplier[depth <= 1] = 255
                water_multiplier[(depth <= 3) & (depth > 1) & (parity == 1)] = 255
                water_multiplier[(depth <= 8) & (depth > 3) & (parity == 1)] = 220
                water_multiplier[(depth > 8) & (parity == 1)] = 180
                multiplier[ws] = water_multiplier[ws]

            shaded = (
                rgb_strip.astype(np.uint16) * multiplier[..., None] // 255
            ).astype(np.uint8)
            local_start = core_start - strip_start
            local_end = local_start + (core_end - core_start)
            rgb[core_start:core_end] = shaded[local_start:local_end]
            continue

        if mode == "strong":
            north = np.empty_like(hs)
            north[0] = hs[0]
            north[1:] = hs[:-1]
            west = np.empty_like(hs)
            west[:, 0] = hs[:, 0]
            west[:, 1:] = hs[:, :-1]
            diff_n = hs.astype(np.int16) - north.astype(np.int16)
            diff_w = hs.astype(np.int16) - west.astype(np.int16)
            slope = (
                diff_n.astype(np.float32) * 0.75
                + diff_w.astype(np.float32) * 0.25
            )
            multiplier = np.full(hs.shape, 232, dtype=np.float32)
            multiplier[slope > 0] = np.clip(
                246 + slope[slope > 0] * 2.5,
                246,
                255,
            )
            multiplier[slope < 0] = np.clip(
                192 + slope[slope < 0] * 5.0,
                145,
                192,
            )

            if dry is not None and water is not None:
                ds = dry[strips]
                ws = water[strips]
                depth = hmap[strips].astype(np.int32) - ds.astype(np.int32)
                z = np.arange(
                    strip_start + int(row_offset),
                    strip_end + int(row_offset),
                    dtype=np.int32,
                )[:, None]
                x = np.arange(width, dtype=np.int32)[None, :]
                parity = (x + z) & 1

                water_multiplier = np.full(hs.shape, 135, dtype=np.uint16)
                water_multiplier[depth <= 8] = 180
                water_multiplier[depth <= 3] = 220
                water_multiplier[depth <= 1] = 255
                water_multiplier[(depth <= 3) & (depth > 1) & (parity == 1)] = 255
                water_multiplier[(depth <= 8) & (depth > 3) & (parity == 1)] = 220
                water_multiplier[(depth > 8) & (parity == 1)] = 180
                multiplier[ws] = water_multiplier[ws]

            shaded = (
                rgb_strip.astype(np.uint16) * multiplier[..., None] // 255
            ).astype(np.uint8)
            local_start = core_start - strip_start
            local_end = local_start + (core_end - core_start)
            rgb[core_start:core_end] = shaded[local_start:local_end]
            continue

        raise ValueError("mode must be 'none', 'normal', or 'strong'")

    return rgb


def apply_altitude_tint_stripped(rgb, hmap, dimension, strip_rows=1024):
    """Apply the existing strong-mode altitude tint directly to rgb."""
    if str(dimension or "").strip().lower() == "minecraft:the_nether":
        h_min, h_max = 0, 128
    elif str(dimension or "").strip().lower() == "minecraft:the_end":
        h_min, h_max = -64, 320
    else:
        h_min, h_max = -64, 320

    height = rgb.shape[0]
    strip_rows = max(1, int(strip_rows))
    for start in range(0, height, strip_rows):
        end = min(height, start + strip_rows)
        hs = hmap[start:end].astype(np.float32)
        norm = np.clip((hs - float(h_min)) / float(h_max - h_min), 0.0, 1.0)
        strength = 0.06
        red = np.clip(np.rint((1.0 - strength * (2.0 * norm - 1.0)) * 255.0), 0, 255).astype(np.uint16)
        blue = np.clip(np.rint((1.0 + strength * (2.0 * norm - 1.0)) * 255.0), 0, 255).astype(np.uint16)
        strip = rgb[start:end].astype(np.uint16)
        strip[..., 0] = strip[..., 0] * red // 255
        strip[..., 1] = strip[..., 1]
        strip[..., 2] = strip[..., 2] * blue // 255
        rgb[start:end] = strip.astype(np.uint8)
    return rgb
