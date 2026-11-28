"""
apps/worker/memory_manager.py

Production-grade, thread-safe memory manager for ObjectForge AI Celery workers.
Provides:
- Real-time system RAM and GPU VRAM monitoring via psutil and pynvml (plus PyTorch CUDA).
- Pre-flight backpressure enforcement (RAM > 85% or VRAM > 90%).
- Graceful resource cleanup on task completion/failure (temporary directories & GPU cache).
- Controlled Out-Of-Memory (OOM) recovery with exponential backoff.
- SIGTERM / SIGINT signal handling for graceful worker shutdown and drain.
- Per-task memory high-water mark tracking for job telemetry.
"""

from __future__ import annotations

import gc
import logging
import os
import random
import shutil
import signal
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple, Union

import psutil

try:
    import pynvml

    _PYNVML_AVAILABLE = True
except ImportError:
    pynvml = None  # type: ignore[assignment]
    _PYNVML_AVAILABLE = False

logger = logging.getLogger("ObjectForge.Worker.MemoryManager")


class MemoryBackpressureError(RuntimeError):
    """Raised when worker system RAM or GPU VRAM exceeds safe operational thresholds."""


class OOMRecoveryError(RuntimeError):
    """Raised when controlled OOM recovery retries are exhausted."""


class TaskTimeoutError(TimeoutError):
    """Raised when a worker task exceeds its configured execution deadline."""


class WorkerShutdownError(RuntimeError):
    """Raised when a worker receives a graceful shutdown signal (SIGTERM/SIGINT)."""


def _default_ram_threshold() -> float:
    try:
        return float(os.getenv("WORKER_MAX_RAM_PERCENT", "85.0"))
    except ValueError:
        return 85.0


def _default_vram_threshold() -> float:
    try:
        return float(os.getenv("WORKER_MAX_VRAM_PERCENT", "90.0"))
    except ValueError:
        return 90.0


class MemoryManager:
    """
    Thread-safe resource, memory backpressure, OOM recovery, and shutdown coordinator
    for reconstruction worker processes.
    """

    def __init__(
        self,
        ram_threshold_pct: Optional[float] = None,
        vram_threshold_pct: Optional[float] = None,
        oom_max_retries: int = 3,
        oom_backoff_base_s: float = 2.0,
        oom_backoff_max_s: float = 60.0,
    ) -> None:
        self._lock = threading.RLock()
        self.ram_threshold_pct = (
            float(ram_threshold_pct)
            if ram_threshold_pct is not None
            else _default_ram_threshold()
        )
        self.vram_threshold_pct = (
            float(vram_threshold_pct)
            if vram_threshold_pct is not None
            else _default_vram_threshold()
        )
        self.oom_max_retries = max(0, int(oom_max_retries))
        self.oom_backoff_base_s = max(0.05, float(oom_backoff_base_s))
        self.oom_backoff_max_s = max(self.oom_backoff_base_s, float(oom_backoff_max_s))

        self._nvml_initialized = False
        self._nvml_init_attempted = False

        # Shutdown / signal state (atomic flags safe for OS signal frames)
        self._shutdown_requested = False
        self._shutdown_signal: Optional[int] = None
        self._shutdown_timestamp: Optional[str] = None
        self._shutdown_event = threading.Event()
        self._signals_registered = False
        self._previous_handlers: Dict[int, Any] = {}
        self._shutdown_callbacks: List[Callable[[], None]] = []

        # Per-task high-water marks and resource tracking
        self._active_tasks: Dict[str, Dict[str, Any]] = {}
        self._tracked_temp_dirs: Set[Path] = set()

    def _ensure_nvml(self) -> bool:
        """Safely initializes NVML once if pynvml is available."""
        with self._lock:
            if not _PYNVML_AVAILABLE or pynvml is None:
                return False
            if self._nvml_initialized:
                return True
            if self._nvml_init_attempted:
                # Re-try initialization cleanly in case driver became ready
                try:
                    pynvml.nvmlInit()
                    self._nvml_initialized = True
                    return True
                except Exception:
                    return False
            self._nvml_init_attempted = True
            try:
                pynvml.nvmlInit()
                self._nvml_initialized = True
                return True
            except Exception:
                self._nvml_initialized = False
                return False

    def shutdown_nvml(self) -> None:
        """Cleanly shuts down NVML handle if initialized."""
        with self._lock:
            if self._nvml_initialized and _PYNVML_AVAILABLE and pynvml is not None:
                try:
                    pynvml.nvmlShutdown()
                except Exception:
                    pass
                finally:
                    self._nvml_initialized = False

    def get_memory_snapshot(self, device_index: int = 0) -> Dict[str, Any]:
        """
        Collects a live, honest snapshot of host RAM, process RSS, and GPU VRAM
        using psutil, pynvml (when available), and PyTorch CUDA (when available).
        """
        with self._lock:
            vm = psutil.virtual_memory()
            try:
                proc_rss_mb = round(
                    psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2
                )
            except Exception:
                proc_rss_mb = 0.0

            ram_total_mb = round(vm.total / (1024 * 1024), 2)
            ram_used_mb = round(vm.used / (1024 * 1024), 2)
            ram_available_mb = round(vm.available / (1024 * 1024), 2)
            ram_percent = round(float(vm.percent), 2)

            vram_available = False
            vram_total_mb = 0.0
            vram_used_mb = 0.0
            vram_free_mb = 0.0
            vram_percent = 0.0
            gpu_name: Optional[str] = None

            if self._ensure_nvml() and pynvml is not None:
                try:
                    count = pynvml.nvmlDeviceGetCount()
                    if count > device_index:
                        handle = pynvml.nvmlDeviceGetHandleByIndex(device_index)
                        raw_name = pynvml.nvmlDeviceGetName(handle)
                        gpu_name = (
                            raw_name.decode("utf-8")
                            if isinstance(raw_name, bytes)
                            else str(raw_name)
                        )
                        mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                        vram_total_mb = round(mem_info.total / (1024 * 1024), 2)
                        vram_used_mb = round(mem_info.used / (1024 * 1024), 2)
                        vram_free_mb = round(mem_info.free / (1024 * 1024), 2)
                        if mem_info.total > 0:
                            vram_percent = round(
                                (mem_info.used / mem_info.total) * 100.0, 2
                            )
                        vram_available = vram_total_mb > 0.0
                except Exception as exc:
                    logger.debug("NVML memory query failed: %s", exc)

            torch_cuda_available = False
            torch_allocated_mb = 0.0
            torch_reserved_mb = 0.0
            torch_max_allocated_mb = 0.0

            try:
                import torch

                if torch.cuda.is_available() and torch.cuda.device_count() > device_index:
                    torch_cuda_available = True
                    torch_allocated_mb = round(
                        torch.cuda.memory_allocated(device_index) / (1024 * 1024), 2
                    )
                    torch_reserved_mb = round(
                        torch.cuda.memory_reserved(device_index) / (1024 * 1024), 2
                    )
                    torch_max_allocated_mb = round(
                        torch.cuda.max_memory_allocated(device_index) / (1024 * 1024), 2
                    )
                    if not vram_available:
                        try:
                            free_b, total_b = torch.cuda.mem_get_info(device_index)
                            used_b = max(0, total_b - free_b)
                            vram_total_mb = round(total_b / (1024 * 1024), 2)
                            vram_used_mb = round(used_b / (1024 * 1024), 2)
                            vram_free_mb = round(free_b / (1024 * 1024), 2)
                            if total_b > 0:
                                vram_percent = round((used_b / total_b) * 100.0, 2)
                            vram_available = vram_total_mb > 0.0
                            gpu_name = gpu_name or torch.cuda.get_device_name(device_index)
                        except Exception:
                            pass
            except Exception:
                pass

            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ram_percent": ram_percent,
                "ram_total_mb": ram_total_mb,
                "ram_used_mb": ram_used_mb,
                "ram_available_mb": ram_available_mb,
                "process_rss_mb": proc_rss_mb,
                "vram_available": vram_available,
                "gpu_name": gpu_name,
                "vram_percent": vram_percent,
                "vram_total_mb": vram_total_mb,
                "vram_used_mb": vram_used_mb,
                "vram_free_mb": vram_free_mb,
                "torch_cuda_available": torch_cuda_available,
                "torch_allocated_mb": torch_allocated_mb,
                "torch_reserved_mb": torch_reserved_mb,
                "torch_max_allocated_mb": torch_max_allocated_mb,
            }

    def check_backpressure(
        self,
        check_vram: bool = True,
        ram_threshold_pct: Optional[float] = None,
        vram_threshold_pct: Optional[float] = None,
        device_index: int = 0,
    ) -> Dict[str, Any]:
        """
        Evaluates whether system RAM (> 85% default) or GPU VRAM (> 90% default)
        exceeds safe capacity, or whether worker shutdown is in progress.
        """
        with self._lock:
            ram_limit = (
                float(ram_threshold_pct)
                if ram_threshold_pct is not None
                else self.ram_threshold_pct
            )
            vram_limit = (
                float(vram_threshold_pct)
                if vram_threshold_pct is not None
                else self.vram_threshold_pct
            )
            snapshot = self.get_memory_snapshot(device_index=device_index)
            shutting_down = self.is_shutting_down()

            reasons: List[str] = []
            if shutting_down:
                reasons.append("WORKER_SHUTDOWN_IN_PROGRESS")

            if snapshot["ram_percent"] > ram_limit:
                reasons.append(
                    f"RAM_USAGE_HIGH ({snapshot['ram_percent']:.1f}% > {ram_limit:.1f}%)"
                )

            if check_vram and snapshot["vram_available"] and snapshot["vram_percent"] > vram_limit:
                reasons.append(
                    f"VRAM_USAGE_HIGH ({snapshot['vram_percent']:.1f}% > {vram_limit:.1f}%)"
                )

            under_pressure = len(reasons) > 0
            return {
                "accepted": not under_pressure,
                "under_pressure": under_pressure,
                "shutting_down": shutting_down,
                "reason": "; ".join(reasons) if reasons else None,
                "ram_threshold_pct": ram_limit,
                "vram_threshold_pct": vram_limit,
                "snapshot": snapshot,
            }

    def can_accept_task(
        self,
        check_vram: bool = True,
        ram_threshold_pct: Optional[float] = None,
        vram_threshold_pct: Optional[float] = None,
        device_index: int = 0,
    ) -> Tuple[bool, Optional[str], Dict[str, Any]]:
        """
        Checks backpressure thresholds before accepting a task.
        Returns (accepted, rejection_reason, memory_snapshot).
        """
        status = self.check_backpressure(
            check_vram=check_vram,
            ram_threshold_pct=ram_threshold_pct,
            vram_threshold_pct=vram_threshold_pct,
            device_index=device_index,
        )
        return status["accepted"], status["reason"], status["snapshot"]

    def assert_can_accept_task(
        self,
        check_vram: bool = True,
        ram_threshold_pct: Optional[float] = None,
        vram_threshold_pct: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Asserts the worker can accept a task, raising WorkerShutdownError or
        MemoryBackpressureError if thresholds are violated.
        """
        status = self.check_backpressure(
            check_vram=check_vram,
            ram_threshold_pct=ram_threshold_pct,
            vram_threshold_pct=vram_threshold_pct,
        )
        if status["shutting_down"]:
            raise WorkerShutdownError(status["reason"] or "Worker shutdown requested")
        if not status["accepted"]:
            raise MemoryBackpressureError(status["reason"] or "Memory backpressure triggered")
        return status["snapshot"]

    def register_temp_dir(
        self, temp_dir: Union[str, Path], task_id: Optional[str] = None
    ) -> Path:
        """Registers a temporary directory for guaranteed cleanup."""
        resolved = Path(temp_dir)
        with self._lock:
            self._tracked_temp_dirs.add(resolved)
            if task_id and task_id in self._active_tasks:
                dirs: List[Path] = self._active_tasks[task_id]["temp_dirs"]
                if resolved not in dirs:
                    dirs.append(resolved)
        return resolved

    def cleanup_gpu_cache(self) -> bool:
        """Runs Python garbage collection and clears PyTorch CUDA cache if available."""
        with self._lock:
            gc.collect()
            cleared_cuda = False
            try:
                import torch

                if torch.cuda.is_available():
                    try:
                        torch.cuda.synchronize()
                    except Exception:
                        pass
                    torch.cuda.empty_cache()
                    if hasattr(torch.cuda, "ipc_collect"):
                        try:
                            torch.cuda.ipc_collect()
                        except Exception:
                            pass
                    cleared_cuda = True
            except Exception:
                pass
            return cleared_cuda

    def cleanup_resources(
        self,
        task_id: Optional[str] = None,
        temp_dirs: Optional[Iterable[Union[str, Path]]] = None,
        clear_gpu_cache: bool = True,
    ) -> Dict[str, Any]:
        """
        Performs graceful cleanup of temporary directories, Python garbage collection,
        and GPU VRAM cache on task completion, failure, or shutdown.
        """
        with self._lock:
            targets: List[Path] = []
            if temp_dirs:
                for td in temp_dirs:
                    p = Path(td)
                    if p not in targets:
                        targets.append(p)

            if task_id and task_id in self._active_tasks:
                for p in list(self._active_tasks[task_id]["temp_dirs"]):
                    if p not in targets:
                        targets.append(p)
                self._active_tasks[task_id]["temp_dirs"].clear()

            removed_dirs: List[str] = []
            for p in targets:
                try:
                    if p.exists():
                        shutil.rmtree(p, ignore_errors=True)
                    removed_dirs.append(str(p))
                except Exception as exc:
                    logger.warning("Failed to remove temp dir %s: %s", p, exc)
                finally:
                    self._tracked_temp_dirs.discard(p)

            gpu_cache_cleared = self.cleanup_gpu_cache() if clear_gpu_cache else (gc.collect() >= 0 and False)
            post_snapshot = self.get_memory_snapshot()

            return {
                "removed_dirs": removed_dirs,
                "gpu_cache_cleared": gpu_cache_cleared,
                "post_cleanup_snapshot": post_snapshot,
            }

    def start_task_tracking(
        self,
        task_id: str,
        temp_dir: Optional[Union[str, Path]] = None,
        device_index: int = 0,
    ) -> Dict[str, Any]:
        """Begins tracking per-task memory high-water marks and temporary resources."""
        with self._lock:
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.reset_peak_memory_stats(device_index)
            except Exception:
                pass

            snap = self.get_memory_snapshot(device_index=device_index)
            temp_list: List[Path] = []
            if temp_dir is not None:
                p = Path(temp_dir)
                temp_list.append(p)
                self._tracked_temp_dirs.add(p)

            record: Dict[str, Any] = {
                "task_id": task_id,
                "started_at": snap["timestamp"],
                "baseline": snap,
                "temp_dirs": temp_list,
                "peak_ram_percent": snap["ram_percent"],
                "peak_ram_used_mb": snap["ram_used_mb"],
                "peak_process_rss_mb": snap["process_rss_mb"],
                "peak_vram_used_mb": snap["vram_used_mb"],
                "peak_vram_percent": snap["vram_percent"],
                "peak_torch_allocated_mb": snap["torch_allocated_mb"],
                "peak_torch_reserved_mb": snap["torch_reserved_mb"],
                "checkpoints": [
                    {
                        "stage": "task_started",
                        "timestamp": snap["timestamp"],
                        "ram_percent": snap["ram_percent"],
                        "process_rss_mb": snap["process_rss_mb"],
                        "vram_used_mb": snap["vram_used_mb"],
                        "vram_percent": snap["vram_percent"],
                    }
                ],
                "oom_events": [],
            }
            self._active_tasks[task_id] = record
            return self.get_task_high_water_marks(task_id) or {}

    def record_checkpoint(
        self, task_id: str, stage: str = "checkpoint", device_index: int = 0
    ) -> Dict[str, Any]:
        """
        Samples current RAM/VRAM metrics at a pipeline stage checkpoint and updates
        the task's memory high-water marks.
        """
        with self._lock:
            if task_id not in self._active_tasks:
                self.start_task_tracking(task_id, device_index=device_index)

            record = self._active_tasks[task_id]
            snap = self.get_memory_snapshot(device_index=device_index)

            record["peak_ram_percent"] = max(record["peak_ram_percent"], snap["ram_percent"])
            record["peak_ram_used_mb"] = max(record["peak_ram_used_mb"], snap["ram_used_mb"])
            record["peak_process_rss_mb"] = max(
                record["peak_process_rss_mb"], snap["process_rss_mb"]
            )
            record["peak_vram_used_mb"] = max(record["peak_vram_used_mb"], snap["vram_used_mb"])
            record["peak_vram_percent"] = max(record["peak_vram_percent"], snap["vram_percent"])
            record["peak_torch_allocated_mb"] = max(
                record["peak_torch_allocated_mb"],
                snap["torch_allocated_mb"],
                snap["torch_max_allocated_mb"],
            )
            record["peak_torch_reserved_mb"] = max(
                record["peak_torch_reserved_mb"], snap["torch_reserved_mb"]
            )

            record["checkpoints"].append(
                {
                    "stage": stage,
                    "timestamp": snap["timestamp"],
                    "ram_percent": snap["ram_percent"],
                    "process_rss_mb": snap["process_rss_mb"],
                    "vram_used_mb": snap["vram_used_mb"],
                    "vram_percent": snap["vram_percent"],
                }
            )
            return self._build_hwm_summary(record)

    def _build_hwm_summary(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a serializable telemetry dictionary from an internal task record."""
        return {
            "task_id": record["task_id"],
            "started_at": record["started_at"],
            "peak_ram_percent": round(float(record["peak_ram_percent"]), 2),
            "peak_ram_used_mb": round(float(record["peak_ram_used_mb"]), 2),
            "peak_process_rss_mb": round(float(record["peak_process_rss_mb"]), 2),
            "peak_vram_used_mb": round(float(record["peak_vram_used_mb"]), 2),
            "peak_vram_percent": round(float(record["peak_vram_percent"]), 2),
            "peak_torch_allocated_mb": round(float(record["peak_torch_allocated_mb"]), 2),
            "peak_torch_reserved_mb": round(float(record["peak_torch_reserved_mb"]), 2),
            "checkpoints_count": len(record["checkpoints"]),
            "checkpoints": [dict(cp) for cp in record["checkpoints"]],
            "oom_recovery_events": [dict(ev) for ev in record["oom_events"]],
        }

    def get_task_high_water_marks(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Returns current memory high-water marks for an active task."""
        with self._lock:
            record = self._active_tasks.get(task_id)
            if record is None:
                return None
            return self._build_hwm_summary(record)

    def finish_task_tracking(
        self, task_id: str, cleanup: bool = True, device_index: int = 0
    ) -> Dict[str, Any]:
        """
        Records a final checkpoint, optionally cleans up tracked temp dirs and GPU cache,
        and removes the task record to prevent unbounded memory growth.
        """
        with self._lock:
            if task_id in self._active_tasks:
                summary = self.record_checkpoint(
                    task_id, stage="task_finished", device_index=device_index
                )
            else:
                snap = self.get_memory_snapshot(device_index=device_index)
                summary = {
                    "task_id": task_id,
                    "started_at": snap["timestamp"],
                    "peak_ram_percent": snap["ram_percent"],
                    "peak_ram_used_mb": snap["ram_used_mb"],
                    "peak_process_rss_mb": snap["process_rss_mb"],
                    "peak_vram_used_mb": snap["vram_used_mb"],
                    "peak_vram_percent": snap["vram_percent"],
                    "peak_torch_allocated_mb": snap["torch_allocated_mb"],
                    "peak_torch_reserved_mb": snap["torch_reserved_mb"],
                    "checkpoints_count": 0,
                    "checkpoints": [],
                    "oom_recovery_events": [],
                }

            if cleanup:
                cleanup_summary = self.cleanup_resources(
                    task_id=task_id, clear_gpu_cache=True
                )
                summary["cleanup"] = {
                    "removed_dirs_count": len(cleanup_summary["removed_dirs"]),
                    "gpu_cache_cleared": cleanup_summary["gpu_cache_cleared"],
                }

            self._active_tasks.pop(task_id, None)
            return summary

    @staticmethod
    def is_oom_exception(exc: BaseException) -> bool:
        """Identifies host RAM or GPU CUDA Out-Of-Memory exceptions."""
        if isinstance(exc, MemoryError):
            return True
        try:
            import torch

            cuda_oom_cls = getattr(torch.cuda, "OutOfMemoryError", None)
            if cuda_oom_cls is not None and isinstance(exc, cuda_oom_cls):
                return True
        except Exception:
            pass

        msg = str(exc).lower()
        oom_signatures = (
            "out of memory",
            "cuda out of memory",
            "cublas_status_alloc_failed",
            "cannot allocate memory",
            "hip out of memory",
            "oom",
        )
        return any(sig in msg for sig in oom_signatures)

    def calculate_backoff_delay(
        self,
        attempt: int,
        base_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        jitter: bool = False,
    ) -> float:
        """Computes controlled exponential backoff delay in seconds."""
        base = self.oom_backoff_base_s if base_delay is None else max(0.01, float(base_delay))
        cap = self.oom_backoff_max_s if max_delay is None else max(base, float(max_delay))
        exponent = max(0, int(attempt))
        delay = min(cap, base * (2 ** exponent))
        if jitter:
            delay = min(cap, delay + random.uniform(0.0, min(0.5, base * 0.25)))
        return round(float(delay), 4)

    def _interruptible_sleep(
        self,
        delay_seconds: float,
        sleep_fn: Optional[Callable[[float], None]] = None,
    ) -> None:
        """Sleeps for delay_seconds while aborting promptly on worker shutdown."""
        if delay_seconds <= 0:
            return
        if sleep_fn is not None:
            sleep_fn(delay_seconds)
            return
        deadline = time.monotonic() + delay_seconds
        while True:
            if self.is_shutting_down():
                raise WorkerShutdownError("Shutdown requested during OOM backoff wait")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(0.25, remaining))

    def handle_oom_recovery(
        self,
        task_id: str,
        exc: BaseException,
        attempt: int = 0,
        sleep_before_retry: bool = True,
        base_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
    ) -> Dict[str, Any]:
        """
        Executes controlled OOM recovery: clears GPU cache + runs GC (preserving active temp dirs),
        logs telemetry, and waits for an exponential backoff interval before retry/fallback.
        """
        delay = self.calculate_backoff_delay(
            attempt=attempt, base_delay=base_delay, max_delay=max_delay
        )
        logger.warning(
            "Controlled OOM recovery for task %s (attempt %d/%d): %s | clearing caches & backing off %.2fs",
            task_id,
            attempt + 1,
            max(1, self.oom_max_retries),
            exc,
            delay,
        )
        cleanup_res = self.cleanup_resources(task_id=None, clear_gpu_cache=True)

        with self._lock:
            if task_id in self._active_tasks:
                self._active_tasks[task_id]["oom_events"].append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "attempt": attempt + 1,
                        "error": str(exc),
                        "backoff_seconds": delay,
                        "gpu_cache_cleared": cleanup_res["gpu_cache_cleared"],
                    }
                )

        can_retry = attempt < self.oom_max_retries
        if sleep_before_retry and delay > 0:
            self._interruptible_sleep(delay, sleep_fn=sleep_fn)

        return {
            "task_id": task_id,
            "attempt": attempt + 1,
            "can_retry": can_retry,
            "backoff_seconds": delay,
            "gpu_cache_cleared": cleanup_res["gpu_cache_cleared"],
            "post_cleanup_snapshot": self.get_memory_snapshot(),
        }

    def execute_with_oom_recovery(
        self,
        task_id: str,
        fn: Callable[..., Any],
        *args: Any,
        max_retries: Optional[int] = None,
        base_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
        **kwargs: Any,
    ) -> Any:
        """
        Executes a callable with automatic OOM detection, resource cleanup, and
        exponential backoff retries up to max_retries.
        """
        retries_allowed = self.oom_max_retries if max_retries is None else max(0, int(max_retries))
        last_exc: Optional[BaseException] = None

        for attempt in range(retries_allowed + 1):
            if self.is_shutting_down():
                raise WorkerShutdownError("Worker shutting down before task execution")
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                if not self.is_oom_exception(exc):
                    raise
                last_exc = exc
                if attempt >= retries_allowed:
                    # Final cleanup without sleeping further
                    self.handle_oom_recovery(
                        task_id=task_id,
                        exc=exc,
                        attempt=attempt,
                        sleep_before_retry=False,
                        base_delay=base_delay,
                        max_delay=max_delay,
                        sleep_fn=sleep_fn,
                    )
                    break
                self.handle_oom_recovery(
                    task_id=task_id,
                    exc=exc,
                    attempt=attempt,
                    sleep_before_retry=True,
                    base_delay=base_delay,
                    max_delay=max_delay,
                    sleep_fn=sleep_fn,
                )

        raise OOMRecoveryError(
            f"Task {task_id} exhausted {retries_allowed} OOM recovery retries: {last_exc}"
        ) from last_exc

    # ------------------------------------------------------------------
    # Graceful Worker Shutdown & Signal Handling (SIGTERM / SIGINT)
    # ------------------------------------------------------------------

    def register_shutdown_callback(self, callback: Callable[[], None]) -> None:
        """Registers a callback invoked during graceful worker shutdown."""
        with self._lock:
            if callback not in self._shutdown_callbacks:
                self._shutdown_callbacks.append(callback)

    def _signal_handler(self, signum: int, frame: Any) -> None:
        """
        OS signal handler for SIGTERM / SIGINT.
        Updates atomic flags without acquiring blocking locks to remain async-signal safe.
        """
        self._shutdown_requested = True
        self._shutdown_signal = signum
        self._shutdown_timestamp = datetime.now(timezone.utc).isoformat()
        try:
            self._shutdown_event.set()
        except Exception:
            pass
        logger.warning("Received signal %s; initiating graceful worker shutdown.", signum)

        prev = self._previous_handlers.get(signum)
        if callable(prev) and prev is not signal.default_int_handler:
            try:
                prev(signum, frame)
            except Exception as exc:
                logger.debug("Chained signal handler error: %s", exc)

    def register_signal_handlers(
        self, signals_to_handle: Optional[Tuple[int, ...]] = None
    ) -> bool:
        """
        Installs SIGTERM and SIGINT handlers when executed on the main thread.
        Returns True if handlers were registered, False otherwise.
        """
        if threading.current_thread() is not threading.main_thread():
            logger.debug("Skipping signal registration outside main thread.")
            return False

        candidates: List[int] = []
        if signals_to_handle is not None:
            candidates = list(signals_to_handle)
        else:
            for name in ("SIGTERM", "SIGINT"):
                sig = getattr(signal, name, None)
                if sig is not None:
                    candidates.append(int(sig))

        with self._lock:
            for sig in candidates:
                if sig not in self._previous_handlers:
                    self._previous_handlers[sig] = signal.getsignal(sig)
                signal.signal(sig, self._signal_handler)
            self._signals_registered = True
            return True

    def unregister_signal_handlers(self) -> None:
        """Restores previously registered OS signal handlers (if on main thread)."""
        if threading.current_thread() is not threading.main_thread():
            return
        with self._lock:
            for sig, prev in list(self._previous_handlers.items()):
                try:
                    signal.signal(sig, prev)
                except Exception:
                    pass
            self._previous_handlers.clear()
            self._signals_registered = False

    def is_shutting_down(self) -> bool:
        """Returns True if SIGTERM/SIGINT or programmatic shutdown has been requested."""
        return bool(self._shutdown_requested or self._shutdown_event.is_set())

    def get_shutdown_status(self) -> Dict[str, Any]:
        """Returns current graceful shutdown status and active task count."""
        with self._lock:
            return {
                "shutdown_requested": self.is_shutting_down(),
                "signal": self._shutdown_signal,
                "timestamp": self._shutdown_timestamp,
                "signals_registered": self._signals_registered,
                "active_tasks_count": len(self._active_tasks),
                "tracked_temp_dirs_count": len(self._tracked_temp_dirs),
            }

    def request_shutdown(self, signum: Optional[int] = None) -> None:
        """Programmatically marks the worker as shutting down."""
        with self._lock:
            self._shutdown_requested = True
            self._shutdown_signal = signum
            if self._shutdown_timestamp is None:
                self._shutdown_timestamp = datetime.now(timezone.utc).isoformat()
            self._shutdown_event.set()

    def reset_shutdown_state(self) -> None:
        """Clears shutdown state (intended for controlled lifecycle resets/tests)."""
        with self._lock:
            self._shutdown_requested = False
            self._shutdown_signal = None
            self._shutdown_timestamp = None
            self._shutdown_event.clear()

    def wait_for_active_tasks(
        self, timeout_s: float = 30.0, poll_interval_s: float = 0.05
    ) -> bool:
        """Waits up to timeout_s for active tasks to finish and deregister."""
        deadline = time.monotonic() + max(0.0, float(timeout_s))
        while True:
            with self._lock:
                if not self._active_tasks:
                    return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(max(0.01, float(poll_interval_s)))

    def shutdown_gracefully(self, timeout_s: float = 30.0) -> Dict[str, Any]:
        """
        Triggers graceful worker shutdown: stops accepting new tasks, waits for active
        tasks to drain, runs shutdown callbacks, removes any remaining temp dirs, clears GPU cache,
        and releases NVML resources.
        """
        self.request_shutdown()
        drained = self.wait_for_active_tasks(timeout_s=timeout_s)

        with self._lock:
            callbacks = list(self._shutdown_callbacks)
            remaining_dirs = list(self._tracked_temp_dirs)

        for cb in callbacks:
            try:
                cb()
            except Exception as exc:
                logger.warning("Shutdown callback failed: %s", exc)

        cleanup_res = self.cleanup_resources(
            task_id=None, temp_dirs=remaining_dirs, clear_gpu_cache=True
        )
        self.shutdown_nvml()

        return {
            "drained_cleanly": drained,
            "removed_dirs": cleanup_res["removed_dirs"],
            "gpu_cache_cleared": cleanup_res["gpu_cache_cleared"],
            "status": self.get_shutdown_status(),
        }


# Process-wide singleton coordinator for Celery worker tasks
memory_manager = MemoryManager()
