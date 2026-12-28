# compute

## Overview

Where and in which floating-point type a model runs: `ComputeDevice` and `ComputePrecision` map onto the settings of each library, `DeviceAvailability` reports what this machine can run, `DeviceMemoryError` tells that the GPU ran out of memory, and `AppleGpuMemoryLimiter` makes an Apple Silicon GPU report it instead of swapping.

## Components

| Component | Description |
| --- | --- |
| [apple_gpu_memory_limiter.py](./apple_gpu_memory_limiter.py) | `AppleGpuMemoryLimiter` caps the memory of the MPS backend at the working set Metal recommends, so a batch too large raises the out-of-memory error instead of swapping out the system. |
| [device.py](./device.py) | `ComputeDevice` enumerates the devices a model runs on, mapped onto each library's device type. |
| [device_availability.py](./device_availability.py) | `DeviceAvailability` reports the GPU backends present on this machine and which settings can run. |
| [device_memory_error.py](./device_memory_error.py) | `DeviceMemoryError` is raised when the GPU runs out of memory recognizing pictures, recognizing CUDA's and the MPS backend's own errors. |
| [precision.py](./precision.py) | `ComputePrecision` enumerates the floating-point types a model runs in (float32, float16, bfloat16). |
