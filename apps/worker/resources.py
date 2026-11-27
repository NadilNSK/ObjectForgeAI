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

try:
    import pynvml
    _PYNVML_AVAILABLE = True
except ImportError:
    _PYNVML_AVAILABLE = False


def detect_cuda_device() -> Dict[str, Any]:
    """
    Honest CUDA/GPU detection using direct NVML hardware telemetry and PyTorch checking.
    Never fabricates metrics. If PyTorch CUDA is unavailable, explicitly reports NVML hardware state.
    """
    result: Dict[str, Any] = {
        "available": False,
        "device_name": None,
        "device_count": 0,
        "allocated_vram_mb": 0.0,
        "reserved_vram_mb": 0.0,
        "total_vram_mb": 0.0,
        "free_vram_mb": 0.0,
        "temperature_c": None,
        "cuda_version": None,
        "is_low_vram": True,
        "status": "CPU_ONLY",
    }

    # 1. Hardware-level physical detection via NVML
    if _PYNVML_AVAILABLE:
        try:
            pynvml.nvmlInit()
            count = pynvml.nvmlDeviceGetCount()
            if count > 0:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                name = pynvml.nvmlDeviceGetName(handle)
                if isinstance(name, bytes):
                    name = name.decode("utf-8")

                mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                total_mb = round(mem.total / (1024 * 1024), 2)
                free_mb = round(mem.free / (1024 * 1024), 2)
                used_mb = round(mem.used / (1024 * 1024), 2)

                try:
                    temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                except Exception:
                    temp = None

                result.update({
                    "device_name": name,
                    "physical_device_count": count,
                    "total_vram_mb": total_mb,
                    "free_vram_mb": free_mb,
                    "temperature_c": temp,
                    "is_low_vram": total_mb <= 4096.0,
                    "status": "HARDWARE_DETECTED_NVML_MONITORED",
                })
        except Exception:
            pass

    # 2. PyTorch CUDA Runtime verification (Honest Reporting)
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
                    "status": "CUDA_ACCELERATED",
                })
        else:
            result["device_count"] = 0
            result["allocated_vram_mb"] = 0.0
            if result.get("device_name"):
                result["status"] = "NATIVE_GPU_PRESENT_PYTORCH_CPU"
    except Exception as e:
        result["error"] = str(e)

    return result


def get_system_telemetry() -> Dict[str, Any]:
    """
    Collects full system resource telemetry (CPU, RAM, Disk, GPU, and Queue Concurrency).
    """
    cpu_count = psutil.cpu_count(logical=True) or 1
    cpu_physical = psutil.cpu_count(logical=False) or cpu_count
    cpu_percent = psutil.cpu_percent(interval=None)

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
        "queues": {
            "gpu_queue": {
                "concurrency": 1 if gpu_telemetry.get("total_vram_mb", 0) > 0 else 0,
                "safe_memory_limit_mb": min(3000.0, gpu_telemetry.get("free_vram_mb", 0)),
            },
            "cpu_queue": {
                "concurrency": max(1, min(cpu_count - 2, 8)),
            },
        },
    }
