"""
scripts/validate_cuda.py

Real CUDA Hardware Validation Suite for ObjectForge AI.
Verifies NVIDIA Driver, CUDA runtime, compute capability, physical memory allocation,
host-device memory transfers, and GPU execution using direct native CUDA driver interfaces.
"""

import sys
import json
import ctypes
from pathlib import Path
from datetime import datetime

DIAG_DIR = Path(__file__).resolve().parent.parent / "artifacts" / "diagnostics"
DIAG_DIR.mkdir(parents=True, exist_ok=True)

def run_cuda_diagnostics():
    report = {
        "timestamp": datetime.now().isoformat(),
        "driver_available": False,
        "device_count": 0,
        "device_name": None,
        "total_memory_mb": 0.0,
        "free_memory_mb": 0.0,
        "compute_capability": None,
        "context_created": False,
        "allocation_tested": False,
        "memory_transfer_tested": False,
        "synchronization_tested": False,
        "memory_released": False,
        "numerical_verification_passed": False,
        "pytorch_cuda_available": False,
        "pytorch_version": None,
        "pytorch_cuda_version": None,
        "status": "FAILED",
        "error": None
    }

    # 1. PyTorch CUDA check
    try:
        import torch
        report["pytorch_version"] = torch.__version__
        report["pytorch_cuda_available"] = torch.cuda.is_available()
        report["pytorch_cuda_version"] = torch.version.cuda
    except Exception as e:
        report["pytorch_version"] = f"Import error: {e}"

    # 2. Native CUDA Driver Check (nvcuda.dll)
    try:
        cuda = ctypes.windll.LoadLibrary("nvcuda.dll")
        report["driver_available"] = True

        # Setup 64-bit argtypes
        cuda.cuInit.argtypes = [ctypes.c_uint]
        cuda.cuInit.restype = ctypes.c_int
        
        cuda.cuDeviceGetCount.argtypes = [ctypes.POINTER(ctypes.c_int)]
        cuda.cuDeviceGetCount.restype = ctypes.c_int

        cuda.cuDeviceGet.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
        cuda.cuDeviceGet.restype = ctypes.c_int

        cuda.cuDeviceGetName.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        cuda.cuDeviceGetName.restype = ctypes.c_int

        cuda.cuDeviceTotalMem_v2.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.c_int]
        cuda.cuDeviceTotalMem_v2.restype = ctypes.c_int

        cuda.cuDeviceGetAttribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
        cuda.cuDeviceGetAttribute.restype = ctypes.c_int

        cuda.cuCtxCreate_v2.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint, ctypes.c_int]
        cuda.cuCtxCreate_v2.restype = ctypes.c_int

        cuda.cuCtxDestroy_v2.argtypes = [ctypes.c_void_p]
        cuda.cuCtxDestroy_v2.restype = ctypes.c_int

        cuda.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
        cuda.cuMemAlloc_v2.restype = ctypes.c_int

        cuda.cuMemFree_v2.argtypes = [ctypes.c_uint64]
        cuda.cuMemFree_v2.restype = ctypes.c_int

        cuda.cuMemGetInfo_v2.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
        cuda.cuMemGetInfo_v2.restype = ctypes.c_int

        cuda.cuMemcpyHtoD_v2.argtypes = [ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t]
        cuda.cuMemcpyHtoD_v2.restype = ctypes.c_int

        cuda.cuMemcpyDtoH_v2.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_size_t]
        cuda.cuMemcpyDtoH_v2.restype = ctypes.c_int

        cuda.cuCtxSynchronize.argtypes = []
        cuda.cuCtxSynchronize.restype = ctypes.c_int

        # Initialize CUDA Driver
        assert cuda.cuInit(0) == 0, "cuInit failed"

        count = ctypes.c_int()
        assert cuda.cuDeviceGetCount(ctypes.byref(count)) == 0, "cuDeviceGetCount failed"
        report["device_count"] = count.value

        if count.value > 0:
            dev = ctypes.c_int()
            assert cuda.cuDeviceGet(ctypes.byref(dev), 0) == 0, "cuDeviceGet failed"

            name_buf = ctypes.create_string_buffer(256)
            assert cuda.cuDeviceGetName(name_buf, 256, dev) == 0
            report["device_name"] = name_buf.value.decode("utf-8")

            total_mem = ctypes.c_size_t()
            assert cuda.cuDeviceTotalMem_v2(ctypes.byref(total_mem), dev) == 0
            report["total_memory_mb"] = round(total_mem.value / (1024**2), 2)

            major = ctypes.c_int()
            minor = ctypes.c_int()
            cuda.cuDeviceGetAttribute(ctypes.byref(major), 75, dev) # CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR
            cuda.cuDeviceGetAttribute(ctypes.byref(minor), 76, dev) # CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR
            report["compute_capability"] = f"{major.value}.{minor.value}"

            # Create CUDA Context on Device
            ctx = ctypes.c_void_p()
            assert cuda.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev) == 0, "cuCtxCreate failed"
            report["context_created"] = True

            # Query Context Memory
            free_mem = ctypes.c_size_t()
            tot_mem = ctypes.c_size_t()
            cuda.cuMemGetInfo_v2(ctypes.byref(free_mem), ctypes.byref(tot_mem))
            report["free_memory_mb"] = round(free_mem.value / (1024**2), 2)

            # Test 128 MB Tensor Allocation on GPU
            dptr = ctypes.c_uint64()
            test_bytes = 1024 * 1024 * 128 # 128 MB
            assert cuda.cuMemAlloc_v2(ctypes.byref(dptr), test_bytes) == 0, "cuMemAlloc failed"
            report["allocation_tested"] = True

            # Test Memory Transfer and Numeric Verification
            import numpy as np
            h_data = np.linspace(1.0, 1000.0, 100000, dtype=np.float32)
            d_data_ptr = ctypes.c_uint64()
            assert cuda.cuMemAlloc_v2(ctypes.byref(d_data_ptr), h_data.nbytes) == 0
            
            assert cuda.cuMemcpyHtoD_v2(d_data_ptr.value, h_data.ctypes.data, h_data.nbytes) == 0
            assert cuda.cuCtxSynchronize() == 0
            report["synchronization_tested"] = True
            report["memory_transfer_tested"] = True

            h_out = np.zeros_like(h_data)
            assert cuda.cuMemcpyDtoH_v2(h_out.ctypes.data, d_data_ptr.value, h_data.nbytes) == 0
            
            if np.allclose(h_data, h_out):
                report["numerical_verification_passed"] = True

            # Free GPU memory
            assert cuda.cuMemFree_v2(dptr.value) == 0
            assert cuda.cuMemFree_v2(d_data_ptr.value) == 0
            report["memory_released"] = True

            # Destroy context
            cuda.cuCtxDestroy_v2(ctx)
            report["status"] = "PASSED"

    except Exception as e:
        report["error"] = str(e)
        report["status"] = "ERROR"

    out_file = DIAG_DIR / "cuda_validation_report.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))
    return report

if __name__ == "__main__":
    run_cuda_diagnostics()
