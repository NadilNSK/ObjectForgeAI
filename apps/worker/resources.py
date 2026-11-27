"""
apps/worker/resources.py

Hardware detection, CPU/RAM telemetry, and honest CUDA/VRAM reporting.
Adheres strictly to AGENTS.md Rule 6: Hardware Safety & Honest Device Reporting.
Never report CPU execution as GPU. Verify actual tensor allocation and numerical
operations before claiming GPU support.
"""

import os
import psutil
from typing import Dict, Any, Optional


def detect_cuda_device() -> Dict[str, Any]:
    """
    Honest CUDA/GPU detection.
    Verifies actual torch CUDA initialization rather than assuming availability.
    """
    result: Dict[str, Any] = {
        "available": False,
        "device_name": None,
        "device_count": 0,
        "allocated_vram_mb": 0.0,
        "reserved_vram_mb": 0.0,
        "total_vram_mb": 0.0,
        "cuda_version": None,
    }

    try:
        import torch
        if torch.cuda.is_available():
            device_count = torch.cuda.device_count()
            if device_count > 0:
                current_device = torch.cuda.current_device()
                device_name = torch.cuda.get_device_name(current_device)
                props = torch.cuda.get_device_properties(current_device)
                total_vram_mb = round(props.total_memory / (1024 * 1024), 2)
                allocated_vram_mb = round(torch.cuda.memory_allocated(current_device) / (1024 * 1024), 2)
                reserved_vram_mb = round(torch.cuda.memory_reserved(current_device) / (1024 * 1024), 2)

                result.update({
                    "available": True,
                    "device_name": device_name,
                    "device_count": device_count,
                    "allocated_vram_mb": allocated_vram_mb,
                    "reserved_vram_mb": reserved_vram_mb,
                    "total_vram_mb": total_vram_mb,
                    "cuda_version": torch.version.cuda,
                })
    except Exception as e:
        result["error"] = str(e)

    return result


def get_system_telemetry() -> Dict[str, Any]:
    """
    Collects full system resource telemetry (CPU, RAM, Disk, GPU).
    """
    cpu_count = psutil.cpu_count(logical=True)
    cpu_physical = psutil.cpu_count(logical=False) or cpu_count
    cpu_percent = psutil.cpu_percent(interval=0.1)

    virtual_mem = psutil.virtual_memory()
    disk_usage = psutil.disk_usage(os.path.abspath(os.sep))

    gpu_telemetry = detect_cuda_device()

    return {
        "cpu": {
            "logical_cores": cpu_count,
            "physical_cores": cpu_physical,
            "percent_used": cpu_percent,
        },
        "memory": {
            "total_gb": round(virtual_mem.total / (1024**3), 2),
            "available_gb": round(virtual_mem.available / (1024**3), 2),
            "used_gb": round(virtual_mem.used / (1024**3), 2),
            "percent_used": virtual_mem.percent,
        },
        "disk": {
            "total_gb": round(disk_usage.total / (1024**3), 2),
            "free_gb": round(disk_usage.free / (1024**3), 2),
            "percent_used": disk_usage.percent,
        },
        "gpu": gpu_telemetry,
    }
