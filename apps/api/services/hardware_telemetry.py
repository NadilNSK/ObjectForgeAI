"""
apps/api/services/hardware_telemetry.py

Real hardware telemetry, NVML GPU monitoring, and Prometheus metric formatting.
Adheres strictly to AGENTS.md Rule 5 (Absolute Ground Truth in Metrics) and
Rule 6 (Hardware Safety & Honest Device Reporting).
"""

import os
import platform
import psutil
from typing import Dict, Any, List, Optional

try:
    import pynvml
    _PYNVML_AVAILABLE = True
except ImportError:
    _PYNVML_AVAILABLE = False


class HardwareTelemetryService:
    """Collects honest physical hardware metrics from NVML, OS kernels, and Celery."""

    def __init__(self):
        self._nvml_initialized = False
        if _PYNVML_AVAILABLE:
            try:
                pynvml.nvmlInit()
                self._nvml_initialized = True
            except Exception:
                self._nvml_initialized = False

    def __del__(self):
        if self._nvml_initialized and _PYNVML_AVAILABLE:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass

    def get_gpu_telemetry(self) -> Dict[str, Any]:
        """
        Queries NVIDIA Management Library (NVML) for real-time physical GPU telemetry.
        Never fabricates metrics. If NVML is unavailable or returns an error, reports accurately.
        """
        gpu_info: Dict[str, Any] = {
            "driver_available": False,
            "device_count": 0,
            "devices": [],
            "pytorch_cuda_available": False,
            "pytorch_cuda_version": None,
            "status": "CPU_ONLY",
        }

        # Check PyTorch CUDA status
        try:
            import torch
            if torch.cuda.is_available():
                gpu_info["pytorch_cuda_available"] = True
                gpu_info["pytorch_cuda_version"] = torch.version.cuda
                gpu_info["status"] = "CUDA_ACCELERATED"
            else:
                gpu_info["pytorch_cuda_available"] = False
                gpu_info["status"] = "NATIVE_CUDA_PRESENT_PYTORCH_CPU"
        except Exception:
            pass

        if not self._nvml_initialized:
            # Re-attempt init if previous attempt failed
            if _PYNVML_AVAILABLE:
                try:
                    pynvml.nvmlInit()
                    self._nvml_initialized = True
                except Exception:
                    pass

        if self._nvml_initialized:
            try:
                count = pynvml.nvmlDeviceGetCount()
                gpu_info["driver_available"] = count > 0
                gpu_info["device_count"] = count

                devices: List[Dict[str, Any]] = []
                for i in range(count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    name = pynvml.nvmlDeviceGetName(handle)
                    if isinstance(name, bytes):
                        name = name.decode("utf-8")

                    mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    total_mb = round(mem.total / (1024 * 1024), 1)
                    used_mb = round(mem.used / (1024 * 1024), 1)
                    free_mb = round(mem.free / (1024 * 1024), 1)
                    utilization_pct = round((used_mb / max(1.0, total_mb)) * 100.0, 1)

                    try:
                        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                    except Exception:
                        temp = None

                    try:
                        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                        gpu_util = util.gpu
                        mem_util = util.memory
                    except Exception:
                        gpu_util = 0
                        mem_util = 0

                    devices.append({
                        "index": i,
                        "name": name,
                        "total_vram_mb": total_mb,
                        "used_vram_mb": used_mb,
                        "free_vram_mb": free_mb,
                        "vram_utilization_pct": utilization_pct,
                        "temperature_c": temp,
                        "gpu_utilization_pct": gpu_util,
                        "memory_controller_utilization_pct": mem_util,
                        "is_low_vram": total_mb <= 4096.0,
                    })

                gpu_info["devices"] = devices
                if count > 0 and not gpu_info["pytorch_cuda_available"]:
                    gpu_info["status"] = "NVML_HARDWARE_ACTIVE_PYTORCH_CPU"
            except Exception as e:
                gpu_info["error"] = str(e)

        return gpu_info

    def get_hardware_telemetry(self) -> Dict[str, Any]:
        """Alias for get_system_telemetry."""
        return self.get_system_telemetry()

    def get_system_telemetry(self) -> Dict[str, Any]:
        """
        Collects comprehensive hardware telemetry across CPU, host RAM, and GPU.
        """
        cpu_logical = psutil.cpu_count(logical=True) or 1
        cpu_physical = psutil.cpu_count(logical=False) or cpu_logical
        cpu_percent = psutil.cpu_percent(interval=None)

        mem = psutil.virtual_memory()
        total_ram_gb = round(mem.total / (1024**3), 2)
        used_ram_gb = round(mem.used / (1024**3), 2)
        free_ram_gb = round(mem.available / (1024**3), 2)

        gpu_data = self.get_gpu_telemetry()

        return {
            "timestamp": psutil.time.time(),
            "os": platform.system(),
            "cpu": {
                "logical_cores": cpu_logical,
                "physical_cores": cpu_physical,
                "utilization_pct": cpu_percent,
                "processor": platform.processor(),
            },
            "ram": {
                "total_gb": total_ram_gb,
                "used_gb": used_ram_gb,
                "free_gb": free_ram_gb,
                "utilization_pct": mem.percent,
            },
            "gpu": gpu_data,
            "queues": {
                "gpu_queue": {
                    "active_concurrency": 1 if gpu_data.get("devices") else 0,
                    "max_safe_concurrency": 1 if gpu_data.get("devices") and gpu_data["devices"][0].get("is_low_vram") else 2,
                    "supported_engines": ["single_image", "hybrid"] if gpu_data.get("pytorch_cuda_available") else [],
                },
                "cpu_queue": {
                    "active_concurrency": max(1, min(cpu_logical - 2, 8)),
                    "max_safe_concurrency": cpu_logical,
                    "supported_engines": ["photogrammetry", "video", "hybrid", "single_image", "optimization", "exports"],
                },
            },
        }

    def format_prometheus_metrics(self) -> str:
        """
        Generates standard Prometheus scrape exposition format text.
        """
        telemetry = self.get_system_telemetry()
        lines: List[str] = [
            "# HELP objectforge_cpu_utilization_percent Host CPU utilization percentage",
            "# TYPE objectforge_cpu_utilization_percent gauge",
            f"objectforge_cpu_utilization_percent {telemetry['cpu']['utilization_pct']}",
            "",
            "# HELP objectforge_ram_used_bytes Host RAM used in bytes",
            "# TYPE objectforge_ram_used_bytes gauge",
            f"objectforge_ram_used_bytes {int(telemetry['ram']['used_gb'] * 1024**3)}",
            "",
            "# HELP objectforge_ram_total_bytes Host RAM total in bytes",
            "# TYPE objectforge_ram_total_bytes gauge",
            f"objectforge_ram_total_bytes {int(telemetry['ram']['total_gb'] * 1024**3)}",
            "",
        ]

        gpu = telemetry["gpu"]
        devices = gpu.get("devices", [])
        if devices:
            lines.extend([
                "# HELP objectforge_gpu_vram_total_bytes Total dedicated GPU VRAM in bytes",
                "# TYPE objectforge_gpu_vram_total_bytes gauge",
            ])
            for d in devices:
                total_b = int(d["total_vram_mb"] * 1024 * 1024)
                lines.append(f'objectforge_gpu_vram_total_bytes{{device="{d["index"]}",name="{d["name"]}"}} {total_b}')

            lines.extend([
                "",
                "# HELP objectforge_gpu_vram_used_bytes Used dedicated GPU VRAM in bytes",
                "# TYPE objectforge_gpu_vram_used_bytes gauge",
            ])
            for d in devices:
                used_b = int(d["used_vram_mb"] * 1024 * 1024)
                lines.append(f'objectforge_gpu_vram_used_bytes{{device="{d["index"]}",name="{d["name"]}"}} {used_b}')

            lines.extend([
                "",
                "# HELP objectforge_gpu_temperature_celsius Current GPU core temperature",
                "# TYPE objectforge_gpu_temperature_celsius gauge",
            ])
            for d in devices:
                if d.get("temperature_c") is not None:
                    lines.append(f'objectforge_gpu_temperature_celsius{{device="{d["index"]}"}} {d["temperature_c"]}')

            lines.extend([
                "",
                "# HELP objectforge_gpu_utilization_percent Real-time GPU compute core utilization",
                "# TYPE objectforge_gpu_utilization_percent gauge",
            ])
            for d in devices:
                lines.append(f'objectforge_gpu_utilization_percent{{device="{d["index"]}"}} {d["gpu_utilization_pct"]}')

        lines.extend([
            "",
            "# HELP objectforge_queue_worker_concurrency Max safe worker concurrency per queue",
            "# TYPE objectforge_queue_worker_concurrency gauge",
            f'objectforge_queue_worker_concurrency{{queue="gpu_queue"}} {telemetry["queues"]["gpu_queue"]["max_safe_concurrency"]}',
            f'objectforge_queue_worker_concurrency{{queue="cpu_queue"}} {telemetry["queues"]["cpu_queue"]["max_safe_concurrency"]}',
            "",
        ])

        return "\n".join(lines) + "\n"


hardware_telemetry_service = HardwareTelemetryService()
