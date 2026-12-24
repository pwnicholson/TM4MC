import argparse
import json
import sys
from pathlib import Path


# Mojang MapColor base RGB values, IDs 0 through 61.
MAP_COLORS = {
    0: (0, 0, 0),             # NONE
    1: (127, 178, 56),        # GRASS
    2: (247, 233, 163),       # SAND
    3: (199, 199, 199),       # WOOL
    4: (255, 0, 0),           # FIRE
    5: (160, 160, 255),       # ICE
    6: (167, 167, 167),       # METAL
    7: (0, 124, 0),           # PLANT
    8: (255, 255, 255),       # SNOW
    9: (164, 168, 184),       # CLAY
    10: (151, 109, 77),       # DIRT
    11: (112, 112, 112),      # STONE
    12: (64, 64, 255),        # WATER
    13: (143, 119, 72),       # WOOD
    14: (255, 252, 245),      # QUARTZ
    15: (216, 127, 51),       # COLOR_ORANGE
    16: (178, 76, 216),       # COLOR_MAGENTA
    17: (102, 153, 216),      # COLOR_LIGHT_BLUE
    18: (229, 229, 51),       # COLOR_YELLOW
    19: (127, 204, 25),       # COLOR_LIGHT_GREEN
    20: (242, 127, 165),      # COLOR_PINK
    21: (76, 76, 76),         # COLOR_GRAY
    22: (153, 153, 153),      # COLOR_LIGHT_GRAY
    23: (76, 127, 153),       # COLOR_CYAN
    24: (127, 63, 178),       # COLOR_PURPLE
    25: (51, 76, 178),        # COLOR_BLUE
    26: (102, 76, 51),        # COLOR_BROWN
    27: (102, 127, 51),       # COLOR_GREEN
    28: (153, 51, 51),        # COLOR_RED
    29: (25, 25, 25),         # COLOR_BLACK
    30: (250, 238, 77),       # GOLD
    31: (92, 219, 213),       # DIAMOND
    32: (74, 128, 255),       # LAPIS
    33: (0, 217, 58),         # EMERALD
    34: (129, 86, 49),        # PODZOL
    35: (112, 2, 0),          # NETHER
    36: (209, 177, 161),      # TERRACOTTA_WHITE
    37: (159, 82, 36),        # TERRACOTTA_ORANGE
    38: (149, 87, 108),       # TERRACOTTA_MAGENTA
    39: (112, 108, 138),      # TERRACOTTA_LIGHT_BLUE
    40: (186, 133, 36),       # TERRACOTTA_YELLOW
    41: (103, 117, 53),       # TERRACOTTA_LIGHT_GREEN
    42: (160, 77, 78),        # TERRACOTTA_PINK
    43: (57, 41, 35),         # TERRACOTTA_GRAY
    44: (135, 107, 98),       # TERRACOTTA_LIGHT_GRAY
    45: (87, 92, 92),         # TERRACOTTA_CYAN
    46: (122, 73, 88),        # TERRACOTTA_PURPLE
    47: (76, 62, 92),         # TERRACOTTA_BLUE
    48: (76, 50, 35),         # TERRACOTTA_BROWN
    49: (76, 82, 42),         # TERRACOTTA_GREEN
    50: (142, 60, 46),        # TERRACOTTA_RED
    51: (37, 22, 16),         # TERRACOTTA_BLACK
    52: (189, 48, 49),        # CRIMSON_NYLIUM
    53: (148, 63, 97),        # CRIMSON_STEM
    54: (92, 25, 29),         # CRIMSON_HYPHAE
    55: (22, 126, 134),       # WARPED_NYLIUM
    56: (58, 142, 140),       # WARPED_STEM
    57: (86, 44, 62),         # WARPED_HYPHAE
    58: (20, 180, 133),       # WARPED_WART_BLOCK
    59: (100, 100, 100),      # DEEPSLATE
    60: (216, 175, 147),      # RAW_IRON
    61: (127, 167, 150),      # GLOW_LICHEN
}

COLOR_NAMES = {
    "white": 36, "orange": 37, "magenta": 38, "light_blue": 39,
    "yellow": 40, "lime": 41, "pink": 42, "gray": 43,
    "light_gray": 44, "cyan": 45, "purple": 46, "blue": 47,
    "brown": 48, "green": 49, "red": 50, "black": 51,
}

WOOF_COLORS = {
    "white": 8, "orange": 15, "magenta": 16, "light_blue": 17,
    "yellow": 18, "lime": 19, "pink": 20, "gray": 21,
    "light_gray": 22, "cyan": 23, "purple": 24, "blue": 25,
    "brown": 26, "green": 27, "red": 28, "black": 29,
}


def normalize(block_id):
    block_id = str(block_id).strip()
    if block_id.startswith("universal_minecraft:"):
        block_id = "minecraft:" + block_id.split(":", 1)[1]
    if block_id.startswith("minecraft_minecraft:"):
        block_id = "minecraft:" + block_id.split(":", 1)[1]
    if ":" not in block_id:
        block_id = "minecraft:" + block_id
    if block_id.startswith("minecraft:"):
        block_id = block_id.split("[", 1)[0]
    return block_id


def latest_translation_block_ids(manager, platform):
    version_numbers = manager.version_numbers(platform)
    if not version_numbers:
        raise RuntimeError(f"PyMCTranslate has no {platform} versions")

    version_number = max(tuple(version) for version in version_numbers)
    version = manager.get_version(platform, version_number)
    block_translator = getattr(version, "block", None)
    if block_translator is None:
        raise RuntimeError(f"PyMCTranslate {platform} version has no block translator")

    namespaces = getattr(block_translator, "namespaces", None)
    base_names = getattr(block_translator, "base_names", None)
    if not callable(namespaces) or not callable(base_names):
        raise RuntimeError(
            f"PyMCTranslate {platform} block translator does not expose "
            "namespaces() and base_names(namespace)"
        )

    block_ids = {
        normalize(f"{namespace}:{base_name}")
        for namespace in namespaces()
        for base_name in base_names(namespace)
    }
    print(f"{platform} {version_number} catalog: {len(block_ids)} IDs")
    return block_ids


def translation_manager():
    try:
        import PyMCTranslate
    except Exception as exc:
        raise RuntimeError("PyMCTranslate is not installed") from exc

    factory = getattr(PyMCTranslate, "new_translation_manager", None)
    if not callable(factory):
        raise RuntimeError("PyMCTranslate does not expose new_translation_manager()")
    try:
        return factory()
    except Exception as exc:
        raise RuntimeError(f"PyMCTranslate could not create a translation manager: {exc}") from exc


def mapcolor_for_block(block_id):
    name = normalize(block_id).split(":", 1)[1]
    if name.lower() in {
        "version", "properties", "format_version", "data", "blocks",
        "minecraft", "universal_minecraft",
    }:
        return None

    if name in {"air", "void_air", "cave_air", "structure_void", "barrier", "light"}:
        return 0
    if name in {"grass_block", "grass_block_top", "grass_block_side", "grass_block_snow"}:
        return 1
    if name == "pink_petals":
        return 20
    if name == "water" or name.endswith("_water") or name in {"seagrass", "kelp", "bubble_column"}:
        return 12
    if name == "lava" or name.endswith("_lava") or name in {"tnt", "fire", "soul_fire", "redstone_block"}:
        return 4
    if "dead_" in name and "_coral" in name:
        return 21
    for coral, color_id in (
        ("brain_coral", 20),
        ("bubble_coral", 16),
        ("fire_coral", 28),
        ("horn_coral", 18),
        ("tube_coral", 25),
    ):
        if coral in name:
            return color_id
    if "ice" in name or "snow" in name or "powder_snow" in name:
        return 8 if "snow" in name else 5

    for color, cid in WOOF_COLORS.items():
        if name.startswith(color + "_") and any(
            suffix in name for suffix in ("wool", "concrete", "concrete_powder", "glazed_terracotta", "candle", "carpet")
        ):
            return cid
    for color, tid in COLOR_NAMES.items():
        if name.startswith(color + "_terracotta"):
            return tid
        if name.startswith(color + "_glazed_terracotta"):
            return tid

    for color, cid in WOOF_COLORS.items():
        if name.startswith(color + "_") and name[len(color) + 1:] in {
            "shulker_box", "bed", "banner",
        }:
            return cid

    if "stained_glass" in name:
        for color, cid in WOOF_COLORS.items():
            if name.startswith(color + "_"):
                return cid
        return 3
    if name in {"glass", "tinted_glass"}:
        return 0 if name == "glass" else 21

    if "cherry" in name and ("leaves" in name or "sapling" in name):
        return 20
    if "pale_oak_leaves" in name:
        return 6
    if "pale_moss" in name:
        return 22
    if any(
        leaf in name
        for leaf in (
            "spruce_leaves", "azalea_leaves", "oak_leaves", "birch_leaves",
            "jungle_leaves", "acacia_leaves", "dark_oak_leaves",
            "mangrove_leaves",
        )
    ):
        return 7

    if name in {"poppy", "rose", "rose_bush"}:
        return 28
    if name in {"dandelion", "sunflower", "golden_dandelion"}:
        return 18
    if name in {"cornflower", "blue_orchid"}:
        return 25
    if name == "allium":
        return 16
    if name in {"oxeye_daisy", "lily_of_the_valley", "azure_bluet", "white_tulip"}:
        return 8
    if name == "orange_tulip":
        return 15
    if name == "pink_tulip":
        return 20
    if name == "red_tulip":
        return 28
    if name == "wither_rose":
        return 29

    if "granite" in name:
        return 10
    if any(token in name for token in ("diorite", "calcite", "quartz")):
        return 14
    if any(token in name for token in ("red_nether_brick", "nether_brick", "netherrack", "magma", "nether_wart")):
        return 35
    if "prismarine" in name:
        return 31 if "dark_prismarine" in name else 23
    if "red_sandstone" in name or "resin_brick" in name:
        return 15
    if any(token in name for token in ("sandstone", "end_stone", "glowstone", "bone_block")):
        return 2
    if "tuff" in name:
        return 43
    if "brick" in name and not any(
        excluded in name
        for excluded in (
            "stone", "mud", "deepslate", "tuff", "nether",
            "prismarine", "resin", "end_stone",
        )
    ):
        return 28

    if "deepslate" in name:
        if "_ore" in name:
            if "gold" in name:
                return 30
            if "iron" in name:
                return 60
            if "diamond" in name:
                return 31
            if "lapis" in name:
                return 32
            if "emerald" in name:
                return 33
            if "redstone" in name:
                return 28
            if "copper" in name:
                return 15
            if "coal" in name:
                return 11
        return 59
    if any(token in name for token in ("stone", "andesite", "basalt", "blackstone", "bedrock", "gravel", "cobblestone", "ore")):
        if "gold_ore" in name or "raw_gold" in name:
            return 30
        if "iron_ore" in name or "raw_iron" in name:
            return 60
        if "diamond_ore" in name:
            return 31
        if "emerald_ore" in name:
            return 33
        if "lapis_ore" in name:
            return 32
        if "copper_ore" in name or "raw_copper" in name:
            return 15
        if "redstone_ore" in name:
            return 28
        return 11

    if "oxidized_copper" in name:
        return 55
    if "weathered_copper" in name:
        return 56
    if "exposed_copper" in name:
        return 44
    if "copper" in name or "raw_copper" in name:
        return 15

    if "crimson" in name:
        if "nylium" in name:
            return 52
        if "hyphae" in name:
            return 54
        return 53
    if "warped" in name:
        if "wart" in name:
            return 58
        if "nylium" in name:
            return 55
        if "hyphae" in name:
            return 57
        return 56

    if "soul_sand" in name or "soul_soil" in name:
        return 35 if "soul" not in name else 26
    if "end_" in name or name.startswith("end_stone") or "purpur" in name:
        return 16 if "purpur" in name else 2

    if any(
        token in name
        for token in (
            "leaves", "sapling", "vine", "moss", "azalea", "fern", "grass",
            "dripleaf", "cactus", "sugar_cane", "bamboo_sapling",
            "sweet_berry_bush", "wildflowers", "lily_pad", "spore_blossom",
            "hanging_roots", "leaf_litter", "kelp", "seagrass", "plant",
            "flower", "bush",
        )
    ):
        return 7

    if "cherry" in name:
        if "planks" in name or "log" in name or "wood" in name:
            return 36 if "log" not in name else 42
        return 42
    if "pale_oak" in name:
        return 22
    if "birch" in name:
        return 14
    if "spruce" in name:
        return 34
    if "dark_oak" in name:
        return 26
    if "acacia" in name:
        return 15
    if "jungle" in name:
        return 10
    if "mangrove" in name:
        return 28
    if "bamboo" in name:
        return 18
    if "oak" in name:
        if "log" in name:
            return 34
        return 13

    if any(
        token in name
        for token in (
            "rail", "anvil", "hopper", "cauldron", "iron_bars", "iron_chain",
            "iron_door", "iron_trapdoor", "lantern", "grindstone", "bell",
            "heavy_core", "blast_furnace", "smoker", "furnace",
        )
    ):
        return 6
    if any(
        token in name
        for token in (
            "chest", "barrel", "crafting_table", "lectern", "composter",
            "bookshelf", "loom", "jukebox", "note_block", "fletching_table",
            "cartography_table", "beehive", "bee_nest", "ladder",
            "scaffolding", "torch", "fence", "sign", "trapdoor", "door",
        )
    ):
        return 13

    if "sand" in name or "red_sandstone" in name:
        return 15 if "red_" in name or "red_sand" in name else 2
    if "terracotta" in name:
        return 50
    if "clay" in name:
        return 9
    if "mud" in name or "packed_mud" in name:
        return 45 if "mud" in name and "mud_brick" not in name else 44
    if "dirt" in name or "podzol" in name or "coarse_dirt" in name or "farmland" in name or "dirt_path" in name or "rooted" in name:
        return 34 if "podzol" in name else 10

    if "emerald_block" in name:
        return 33
    if "lapis_block" in name:
        return 32
    if "diamond_block" in name:
        return 31
    if "gold_block" in name or "raw_gold" in name:
        return 30
    if "raw_iron" in name:
        return 60
    if "iron_block" in name:
        return 6
    if "coal_block" in name or "obsidian" in name or "blackstone" in name:
        return 29
    if "redstone" in name:
        return 28

    if "poplar" in name:
        return 22
    if "mycelium" in name:
        return 24
    if "sculk" in name:
        return 29

    if "wool" in name or name in {"bed", "cobweb", "mushroom_stem"}:
        return 3
    if "wood" in name or "planks" in name or "log" in name or "stem" in name or "hyphae" in name:
        return 13
    return None


def palette_mapping(existing):
    if not isinstance(existing, dict):
        return {}
    for key in ("rgb_overrides", "palette", "blocks"):
        value = existing.get(key)
        if isinstance(value, dict):
            return value
    return {
        key: value for key, value in existing.items()
        if isinstance(key, str) and rgb_entry(value) is not None
    }


def rgb_entry(value):
    if isinstance(value, dict) and "rgb" in value:
        value = value["rgb"]
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return [int(value[0]), int(value[1]), int(value[2])]
    return None


def merge_unknown_entries(existing, merge_existing):
    if not merge_existing:
        return {}
    found = {}
    sources = [existing]
    for candidate in (
        Path(__file__).resolve().with_name("unknown_blocks.json"),
        Path.cwd() / "unknown_blocks.json",
    ):
        if candidate.exists():
            try:
                sources.append(json.loads(candidate.read_text(encoding="utf-8")))
            except Exception as exc:
                print(f"Warning: could not read {candidate}: {exc}", file=sys.stderr)
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in ("unknown_blocks", "_unknown_blocks"):
            value = source.get(key)
            if isinstance(value, dict):
                found.update(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        found[item] = [180, 180, 180]
        if "unknown_blocks" not in source and "_unknown_blocks" not in source:
            for block_id, value in source.items():
                if isinstance(block_id, str) and (
                    block_id.startswith("minecraft:")
                    or block_id.startswith("universal_minecraft:")
                ):
                    found[block_id] = value
    return found


def main():
    parser = argparse.ArgumentParser(description="Build TM4MC's official 62-color Minecraft block palette")
    parser.add_argument("--write", action="store_true", help="Write additions to the output palette")
    parser.add_argument("--output", default="palette_map.json", help="Output filename (default: palette_map.json)")
    parser.add_argument("--merge-existing", action="store_true", help="Also merge unknown_blocks.json entries from the existing palette")
    args = parser.parse_args()

    palette_path = Path(args.output)
    if not palette_path.is_absolute():
        palette_path = Path(__file__).resolve().parent / palette_path
    existing = {}
    if palette_path.exists():
        try:
            existing = json.loads(palette_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"Warning: could not read existing palette file: {exc}", file=sys.stderr)

    custom_map = palette_mapping(existing)
    manager = translation_manager()
    java_ids = latest_translation_block_ids(manager, "java")
    bedrock_ids = latest_translation_block_ids(manager, "bedrock")
    all_ids = java_ids | bedrock_ids

    additions = {}
    fallback_count = 0
    for block_id in sorted(all_ids):
        cid = mapcolor_for_block(block_id)
        if cid is None:
            cid = 11
            fallback_count += 1
        if block_id not in custom_map:
            additions[block_id] = list(MAP_COLORS[cid])

    for block_id in (
        "minecraft:grass_block",
        "minecraft:grass_block_top",
        "minecraft:grass_block_side",
        "minecraft:grass_block_snow",
        "minecraft:pink_petals",
    ):
        color_id = 20 if block_id == "minecraft:pink_petals" else 1
        additions[block_id] = list(MAP_COLORS[color_id])

    unknown_entries = merge_unknown_entries(existing, args.merge_existing)
    unknown_added = 0
    if args.merge_existing:
        for block_id, value in unknown_entries.items():
            normalized = normalize(block_id)
            if normalized not in custom_map and normalized not in additions:
                rgb = rgb_entry(value)
                if rgb is not None:
                    additions[normalized] = rgb
                    unknown_added += 1

    if args.write:
        overrides = dict(custom_map)
        overrides.update(additions)
        bundle = {
            "schema_version": int(existing.get("schema_version", 1))
            if isinstance(existing, dict) else 1,
            "rgb_overrides": overrides,
        }
        palette_path.parent.mkdir(parents=True, exist_ok=True)
        palette_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"Cataloged {len(all_ids)} blocks; "
        f"{len(additions)} newly added; "
        f"{fallback_count} assigned the neutral stone fallback."
    )
    if args.merge_existing:
        print(f"Unknown override entries: {len(unknown_entries)} ({unknown_added} newly merged)")


if __name__ == "__main__":
    main()
