"""
Unit tests for ObjectForge AI configuration models.
"""
from pathlib import Path
import pytest
from engines.base import (
    ReconstructionConfig,
    ReconstructionMetrics,
    ReconstructionResult,
    InferenceProfile,
    ComputeDevice,
    AppearanceType,
    OutputFormat,
)


def test_default_config():
    config = ReconstructionConfig()
    assert config.profile == InferenceProfile.FAST_LOW_VRAM
    assert config.device == ComputeDevice.AUTO
    assert config.chunk_size == 8192
    assert config.mc_resolution == 256
    assert config.remove_background is True
    assert config.foreground_ratio == 0.85
    assert OutputFormat.GLB in config.output_formats
    assert OutputFormat.OBJ in config.output_formats


def test_profile_resolution():
    fast_cfg = ReconstructionConfig(
        profile=InferenceProfile.FAST_LOW_VRAM,
        chunk_size=4096,
        mc_resolution=128
    )
    assert fast_cfg.profile == InferenceProfile.FAST_LOW_VRAM
    assert fast_cfg.chunk_size == 4096
    assert fast_cfg.mc_resolution == 128

    cpu_cfg = ReconstructionConfig(
        profile=InferenceProfile.CPU_FALLBACK,
        device=ComputeDevice.CPU
    )
    assert cpu_cfg.profile == InferenceProfile.CPU_FALLBACK
    assert cpu_cfg.device == ComputeDevice.CPU


def test_reconstruction_metrics():
    metrics = ReconstructionMetrics(
        model_load_time_s=5.0,
        preprocess_time_s=0.1,
        inference_time_s=10.0,
        mesh_extract_time_s=3.0,
        export_time_s=0.5,
        total_time_s=18.6,
        peak_gpu_memory_mb=0.0,
        peak_ram_mb=2048.0,
        vertex_count=100,
        face_count=200,
        file_size_bytes=3748
    )
    assert metrics.total_time_s == 18.6
    assert metrics.peak_ram_mb == 2048.0
    assert metrics.vertex_count == 100
    assert metrics.face_count == 200


def test_reconstruction_result():
    res = ReconstructionResult(
        success=True,
        output_dir=Path("artifacts/test"),
        primary_mesh_path=Path("artifacts/test/model.glb"),
        secondary_mesh_path=Path("artifacts/test/model.obj"),
        appearance_type=AppearanceType.VERTEX_COLOR
    )
    assert res.success is True
    assert res.primary_mesh_path.name == "model.glb"
    assert res.secondary_mesh_path.name == "model.obj"
    assert res.appearance_type == AppearanceType.VERTEX_COLOR
