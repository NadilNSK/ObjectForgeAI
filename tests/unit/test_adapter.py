"""
Unit tests for reconstruction engine registry and adapter interfaces.
"""
import pytest
from engines.factory import EngineRegistry
from engines.base import (
    BaseReconstructionEngine,
    EngineCapabilities,
    ReconstructionConfig,
    InferenceProfile,
    ComputeDevice,
    InputModality,
    OutputFormat,
)
from engines.triposr_adapter import TripoSREngineAdapter


def test_engine_registry_contains_triposr():
    available = EngineRegistry.list_engines()
    assert "triposr" in available or "triposr_v1" in available


def test_get_triposr_engine():
    engine = EngineRegistry.get_engine("triposr_v1")
    if engine is None:
        engine = EngineRegistry.get_engine("triposr")
    assert isinstance(engine, BaseReconstructionEngine)
    assert engine.engine_id == "triposr_v1"


def test_engine_capabilities():
    engine = EngineRegistry.get_engine("triposr_v1") or EngineRegistry.get_engine("triposr")
    caps = engine.capabilities
    assert isinstance(caps, EngineCapabilities)
    assert InputModality.SINGLE_IMAGE in caps.supported_inputs
    assert InputModality.MULTI_VIEW not in caps.supported_inputs
    assert OutputFormat.GLB in caps.supported_outputs
    assert OutputFormat.OBJ in caps.supported_outputs
    assert caps.supports_cpu_fallback is True
    assert caps.min_vram_mb <= 4096


def test_triposr_profile_resolution():
    engine = TripoSREngineAdapter()
    fast_cfg = ReconstructionConfig(profile=InferenceProfile.FAST_LOW_VRAM)
    chunk, res, device = engine._resolve_profile(fast_cfg)
    assert chunk == 4096
    assert res == 128

    cpu_cfg = ReconstructionConfig(profile=InferenceProfile.CPU_FALLBACK)
    chunk_cpu, res_cpu, device_cpu = engine._resolve_profile(cpu_cfg)
    assert device_cpu == "cpu"
    assert chunk_cpu == 8192
    assert res_cpu == 128
