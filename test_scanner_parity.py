"""Parity checks for compact surface payloads and vectorized chunk scanning."""

from __future__ import annotations

import io
import time
import zipfile
from dataclasses import dataclass

import numpy as np
import pytest

import tm4mc
import tm4mc_cache
from tm4mc_scanner import scan_chunk_vectorized


@dataclass(frozen=True)
class Block:
    namespaced_name: str


class MockBlocks:
    def __init__(self, sections):
        self.sections = sections

    def get_sub_chunk(self, cy):
        return self.sections[cy]


class MockChunk:
    def __init__(self, sections, palette):
        self.blocks = MockBlocks(sections)
        self.block_palette = palette

    def get_block(self, lx, y, lz):
        cy, ly = divmod(int(y), 16)
        section = self.blocks.sections.get(cy)
        idx = 0 if section is None else int(section[lx, ly, lz])
        return self.block_palette[idx]


class AmuletStyleBlocks:
    def __init__(self, sub_chunks):
        self._data = sub_chunks

    @property
    def sub_chunks(self):
        return self._data.keys()

    def get_sub_chunk(self, cy):
        return self._data[cy]


class AmuletStyleChunk:
    def __init__(self, sub_chunks, palette):
        self.blocks = AmuletStyleBlocks(sub_chunks)
        self.block_palette = palette

    def get_block(self, lx, y, lz):
        cy, ly = divmod(int(y), 16)
        section = self.blocks._data.get(cy)
        idx = 0 if section is None else int(section[lx, ly, lz])
        return self.block_palette[idx]


def _scanner_args():
    return (
        tm4mc._raw_block_id,
        tm4mc.normalize_block_id,
        tm4mc.AIR_LIKE,
        tm4mc.TRANSPARENT_LIKE,
        tm4mc.WATER_LIKE,
    )


def _assert_scan_equal(expected, actual):
    assert expected is not None
    assert actual is not None
    assert expected.keys() == actual.keys()
    for key in expected:
        left, right = expected[key], actual[key]
        if isinstance(left, np.ndarray):
            np.testing.assert_array_equal(left, right, err_msg=key)
        else:
            assert left == right, key


def _synthetic_chunk():
    palette = [
        Block("minecraft:air"),
        Block("minecraft:stone"),
        Block("minecraft:water"),
        Block("minecraft:glass"),
        Block("minecraft:dirt"),
        Block("minecraft:oak_leaves"),
    ]
    sections = {cy: np.zeros((16, 16, 16), dtype=np.uint32) for cy in range(-4, 21)}

    # Seafloor with a water column above it, including a glass block in the way.
    sections[-1][2, 0, 3] = 4
    sections[0][2, 0, 3] = 2
    sections[0][2, 1, 3] = 3
    sections[0][2, 2, 3] = 2

    # Negative-Y surface, a tall overhang, and columns with opaque top/dry blocks.
    sections[-4][8, 0, 8] = 1
    sections[0][8, 15, 8] = 5
    sections[1][8, 0, 8] = 3
    sections[1][8, 1, 8] = 1
    sections[20][15, 0, 15] = 1
    sections[-2][0, 7, 0] = 2
    sections[-2][0, 6, 0] = 4
    return MockChunk(sections, palette)


def test_surface_payload_new_and_legacy_round_trip():
    rng = np.random.default_rng(42)
    arrays = {
        "top_id": rng.integers(0, 100000, (16, 16), dtype=np.uint32),
        "top_y": rng.integers(-64, 321, (16, 16), dtype=np.int16),
        "top_found": rng.integers(0, 2, (16, 16), dtype=np.uint8),
        "dry_id": rng.integers(0, 100000, (16, 16), dtype=np.uint32),
        "dry_y": rng.integers(-64, 321, (16, 16), dtype=np.int16),
        "dry_found": rng.integers(0, 2, (16, 16), dtype=np.uint8),
    }

    payload = tm4mc_cache.encode_surface_payload(
        arrays["top_id"], arrays["top_y"], arrays["top_found"],
        arrays["dry_id"], arrays["dry_y"], arrays["dry_found"],
    )
    assert payload[:4] == b"TMS1"
    assert len(payload) == 3588
    decoded = tm4mc_cache.decode_surface_payload(payload)
    for key, expected in arrays.items():
        np.testing.assert_array_equal(decoded[key], expected)
        assert decoded[key].dtype == expected.dtype

    legacy = io.BytesIO()
    np.savez_compressed(legacy, **arrays)
    legacy_decoded = tm4mc_cache.decode_surface_payload(legacy.getvalue())
    for key, expected in arrays.items():
        np.testing.assert_array_equal(legacy_decoded[key], expected)
        assert legacy_decoded[key].dtype == expected.dtype


@pytest.mark.parametrize(
    "include_segments,y_min,y_max",
    [(False, -64, 320), (False, -17, 47), (True, -64, 320), (True, -17, 47)],
)
def test_vectorized_scanner_exactly_matches_column_scanner(include_segments, y_min, y_max):
    chunk = _synthetic_chunk()
    started = time.perf_counter()
    expected = tm4mc._scan_chunk_cache_arrays(chunk, y_min, y_max, include_segments)
    legacy_seconds = time.perf_counter() - started

    started = time.perf_counter()
    actual = scan_chunk_vectorized(
        chunk, y_min, y_max, include_segments, *_scanner_args()
    )
    vector_seconds = time.perf_counter() - started
    _assert_scan_equal(expected, actual)
    print(
        f"mode={'all_blocks' if include_segments else 'surface'} "
        f"Y=[{y_min},{y_max}] legacy={legacy_seconds:.4f}s vectorized={vector_seconds:.4f}s"
    )


@pytest.mark.parametrize("include_segments", [False, True])
def test_amulet_sub_chunks_scanning_matches_column_scanner(include_segments):
    source = _synthetic_chunk()
    chunk = AmuletStyleChunk(source.blocks.sections, source.block_palette)
    assert not hasattr(chunk.blocks, "sections")
    expected = tm4mc._scan_chunk_cache_arrays(chunk, -64, 320, include_segments)
    scan_stats = {}

    actual = scan_chunk_vectorized(
        chunk, -64, 320, include_segments, *_scanner_args(), scan_stats=scan_stats
    )

    _assert_scan_equal(expected, actual)
    assert scan_stats["fallback"] == 0
    assert scan_stats["vectorized"] == 1


@pytest.mark.parametrize("include_segments", [False, True])
def test_empty_sub_chunks_scan_matches_column_scanner(include_segments):
    palette = [Block("minecraft:air")]
    chunk = AmuletStyleChunk({}, palette)
    expected = tm4mc._scan_chunk_cache_arrays(chunk, -64, 320, include_segments)
    scan_stats = {}

    actual = scan_chunk_vectorized(
        chunk, -64, 320, include_segments, *_scanner_args(), scan_stats=scan_stats
    )

    _assert_scan_equal(expected, actual)
    assert scan_stats["fallback"] == 0
    assert scan_stats["empty_fast"] == 1


@pytest.mark.parametrize(
    "dimension,expected_paths,excluded_paths",
    [
        ("minecraft:overworld", ("World/region/r.0.0.mca",), ("World/DIM-1/region/r.0.0.mca", "World/DIM1/region/r.0.0.mca")),
        ("minecraft:the_nether", ("World/DIM-1/region/r.0.0.mca",), ("World/region/r.0.0.mca", "World/DIM1/region/r.0.0.mca")),
        ("minecraft:the_end", ("World/DIM1/region/r.0.0.mca",), ("World/region/r.0.0.mca", "World/DIM-1/region/r.0.0.mca")),
    ],
)
def test_java_archive_dimension_selective_extraction(tmp_path, dimension, expected_paths, excluded_paths):
    archive_path = tmp_path / "world.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for member in (
            "World/level.dat",
            "World/levelname.txt",
            "World/region/r.0.0.mca",
            "World/DIM-1/region/r.0.0.mca",
            "World/DIM1/region/r.0.0.mca",
            "World/entities/r.0.0.mca",
            "World/poi/r.0.0.mca",
            "World/playerdata/player.dat",
            "World/stats/player.json",
            "World/advancements/player.json",
            "World/datapacks/example/pack.mcmeta",
        ):
            archive.writestr(member, b"test")

    extract_root, roots = tm4mc.unzip_world_find_roots(str(archive_path), str(tmp_path / "extract"), dimension)
    assert roots
    extracted = {str(path.relative_to(extract_root)).replace("\\", "/") for path in (tmp_path / "extract").rglob("*") if path.is_file()}
    for member in ("World/level.dat", "World/levelname.txt", "World/datapacks/example/pack.mcmeta", *expected_paths):
        assert member in extracted
    for member in (*excluded_paths, "World/entities/r.0.0.mca", "World/poi/r.0.0.mca", "World/playerdata/player.dat", "World/stats/player.json", "World/advancements/player.json"):
        assert member not in extracted


def test_bedrock_db_is_never_pruned_for_dimension_specific_extraction(tmp_path):
    archive_path = tmp_path / "bedrock.mcworld"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("level.dat", b"metadata")
        archive.writestr("levelname.txt", b"Test world")
        archive.writestr("db/000001.ldb", b"db")
        archive.writestr("db/entities/actors.ldb", b"actors")

    extract_root, roots = tm4mc.unzip_world_find_roots(
        str(archive_path), str(tmp_path / "bedrock_extract"), "minecraft:the_nether"
    )
    assert roots
    assert (tmp_path / "bedrock_extract" / "extracted" / "db" / "000001.ldb").is_file()
    assert (tmp_path / "bedrock_extract" / "extracted" / "db" / "entities" / "actors.ldb").is_file()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v", "-s"]))
