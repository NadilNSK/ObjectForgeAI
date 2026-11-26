"""
Unit tests for chunk size invariance and explicit engine capability reporting.
"""
from pathlib import Path
import pytest
from engines.base import EngineCapabilities, InputModality, OutputFormat, AppearanceType
from engines.factory import EngineRegistry
from engines.triposr_adapter import TripoSREngineAdapter


def test_engine_capabilities_explicit_reporting():
    engine = EngineRegistry.get_engine("triposr_v1")
    caps = engine.capabilities

    assert InputModality.SINGLE_IMAGE in caps.supported_inputs
    assert caps.supports_multi_view is False
    assert caps.supports_video is False
    assert caps.supports_uv_textures is False
    assert caps.supports_pbr_materials is False
    assert AppearanceType.VERTEX_COLOR in caps.appearance_types
    assert AppearanceType.TEXTURE_MAP_RGB not in caps.appearance_types
    assert AppearanceType.PBR_MATERIAL not in caps.appearance_types


def test_controlled_experiments_file_integrity():
    exp_json = Path("artifacts/phase01b/controlled_experiments/controlled_experiments.json")
    if not exp_json.exists():
        pytest.skip("Controlled experiments not yet executed")

    import json
    with open(exp_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Verify chunk size invariance results
    chunk_runs = [r for r in data if r["experiment"] == "chunk_size_invariance"]
    assert len(chunk_runs) >= 3
    baseline_verts = chunk_runs[0]["vertex_count"]
    for r in chunk_runs:
        assert r["vertex_count"] == baseline_verts, f"Chunk size changed geometry! {r}"
