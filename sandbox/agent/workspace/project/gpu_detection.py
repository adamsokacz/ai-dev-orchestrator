"""GPU and CUDA detection functionality."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .logging_util import log_event


@dataclass
class GPUInfo:
    """GPU information."""
    name: str
    memory_total: int  # in MB
    memory_free: int  # in MB
    memory_used: int  # in MB
    driver_version: str
    cuda_version: Optional[str]
    compute_capability: str
    is_available: bool


@dataclass
class GPUDetectionResult:
    """Result of GPU detection operation."""
    gpus: List[GPUInfo]
    cuda_available: bool
    cuda_version: Optional[str]
    fallback_to_cpu: bool
    success: bool
    message: str


def _check_nvidia_smi_available() -> bool:
    """Check if nvidia-smi is available in the system."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def _get_nvidia_smi_info() -> Optional[Dict]:
    """Get NVIDIA GPU information using nvidia-smi."""
    try:
        # Get GPU information in JSON format
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,memory.used,driver_version,compute_cap", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            return None
        
        lines = result.stdout.strip().split('\n')
        gpus = []
        
        for line in lines:
            if line.strip():
                parts = [part.strip() for part in line.split(',')]
                if len(parts) >= 6:
                    gpus.append({
                        'name': parts[0],
                        'memory_total': int(parts[1]) if parts[1].isdigit() else 0,
                        'memory_free': int(parts[2]) if parts[2].isdigit() else 0,
                        'memory_used': int(parts[3]) if parts[3].isdigit() else 0,
                        'driver_version': parts[4],
                        'compute_capability': parts[5]
                    })
        
        return {'gpus': gpus}
    
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError, ValueError):
        return None


def _get_cuda_version() -> Optional[str]:
    """Get CUDA version information."""
    try:
        # Try nvcc first
        result = subprocess.run(
            ["nvcc", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            # Parse CUDA version from nvcc output
            for line in result.stdout.split('\n'):
                if 'release' in line.lower():
                    parts = line.split()
                    for i, part in enumerate(parts):
                        if part.lower() == 'release':
                            if i + 1 < len(parts):
                                version = parts[i + 1].rstrip(',')
                                return version
            return "unknown"
        
        # Try nvidia-smi as fallback
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            return "driver_detected"
        
        return None
    
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def _detect_gpus() -> List[GPUInfo]:
    """Detect available GPUs."""
    gpus = []
    
    # Check if nvidia-smi is available
    if not _check_nvidia_smi_available():
        log_event("gpu_detection_no_nvidia_smi", {
            "message": "nvidia-smi not available"
        })
        return gpus
    
    # Get GPU information
    nvidia_info = _get_nvidia_smi_info()
    if not nvidia_info:
        log_event("gpu_detection_nvidia_smi_failed", {
            "message": "Failed to get GPU information from nvidia-smi"
        })
        return gpus
    
    # Get CUDA version
    cuda_version = _get_cuda_version()
    
    # Process GPU information
    for gpu_data in nvidia_info.get('gpus', []):
        gpu = GPUInfo(
            name=gpu_data['name'],
            memory_total=gpu_data['memory_total'],
            memory_free=gpu_data['memory_free'],
            memory_used=gpu_data['memory_used'],
            driver_version=gpu_data['driver_version'],
            cuda_version=cuda_version,
            compute_capability=gpu_data['compute_capability'],
            is_available=True
        )
        gpus.append(gpu)
        
        log_event("gpu_detected", {
            "name": gpu.name,
            "memory_total": gpu.memory_total,
            "memory_free": gpu.memory_free,
            "driver_version": gpu.driver_version,
            "cuda_version": gpu.cuda_version,
            "compute_capability": gpu.compute_capability
        })
    
    return gpus


def _check_cpu_fallback() -> Tuple[bool, str]:
    """Check if CPU fallback is available."""
    try:
        import multiprocessing
        cpu_count = multiprocessing.cpu_count()
        
        log_event("cpu_fallback_available", {
            "cpu_count": cpu_count,
            "platform": platform.system()
        })
        
        return True, f"CPU fallback available with {cpu_count} cores"
    
    except Exception as e:
        log_event("cpu_fallback_error", {
            "error": str(e)
        })
        return False, f"CPU fallback error: {str(e)}"


def detect_gpu_capabilities() -> GPUDetectionResult:
    """Detect GPU capabilities and CUDA availability."""
    
    log_event("gpu_detection_started", {
        "platform": platform.system(),
        "python_version": sys.version
    })
    
    # Detect GPUs
    gpus = _detect_gpus()
    
    # Check CUDA availability
    cuda_available = len(gpus) > 0 and any(gpu.cuda_version for gpu in gpus)
    cuda_version = gpus[0].cuda_version if gpus and gpus[0].cuda_version else None
    
    # Check CPU fallback
    cpu_fallback_available, cpu_message = _check_cpu_fallback()
    fallback_to_cpu = len(gpus) == 0 or not cuda_available
    
    # Determine success and message
    if gpus:
        if cuda_available:
            success = True
            message = f"GPU detection successful: {len(gpus)} GPU(s) found with CUDA support"
        else:
            success = True
            message = f"GPU detection successful: {len(gpus)} GPU(s) found but no CUDA support. {cpu_message}"
    else:
        if cpu_fallback_available:
            success = True
            message = f"No GPUs detected. {cpu_message}"
        else:
            success = False
            message = "No GPUs detected and CPU fallback not available"
    
    result = GPUDetectionResult(
        gpus=gpus,
        cuda_available=cuda_available,
        cuda_version=cuda_version,
        fallback_to_cpu=fallback_to_cpu,
        success=success,
        message=message
    )
    
    log_event("gpu_detection_completed", {
        "gpu_count": len(gpus),
        "cuda_available": cuda_available,
        "cuda_version": cuda_version,
        "fallback_to_cpu": fallback_to_cpu,
        "success": success
    })
    
    return result


def get_gpu_summary() -> Dict:
    """Get a summary of GPU capabilities."""
    result = detect_gpu_capabilities()
    
    summary = {
        "gpu_count": len(result.gpus),
        "cuda_available": result.cuda_available,
        "cuda_version": result.cuda_version,
        "fallback_to_cpu": result.fallback_to_cpu,
        "success": result.success,
        "message": result.message
    }
    
    if result.gpus:
        gpu_info = []
        for gpu in result.gpus:
            gpu_info.append({
                "name": gpu.name,
                "memory_total_mb": gpu.memory_total,
                "memory_free_mb": gpu.memory_free,
                "memory_used_mb": gpu.memory_used,
                "driver_version": gpu.driver_version,
                "cuda_version": gpu.cuda_version,
                "compute_capability": gpu.compute_capability
            })
        summary["gpus"] = gpu_info
    
    return summary


def validate_gpu_requirements() -> Tuple[bool, str]:
    """Validate if GPU requirements are met for processing."""
    result = detect_gpu_capabilities()
    
    if not result.success:
        return False, result.message
    
    if result.gpus:
        # Check if any GPU has sufficient memory (at least 2GB)
        sufficient_memory = any(gpu.memory_total >= 2048 for gpu in result.gpus)
        if not sufficient_memory:
            return False, "No GPU with sufficient memory (>=2GB) found"
        
        return True, f"GPU requirements met: {len(result.gpus)} GPU(s) available"
    
    if result.fallback_to_cpu:
        return True, "No GPU available, using CPU fallback"
    
    return False, "No processing capability available"


def get_recommended_settings() -> Dict:
    """Get recommended processing settings based on GPU capabilities."""
    result = detect_gpu_capabilities()
    
    settings = {
        "use_gpu": False,
        "batch_size": 1,
        "quality": "medium",
        "max_memory_mb": 1024
    }
    
    if result.gpus and result.cuda_available:
        # Find the GPU with the most memory
        best_gpu = max(result.gpus, key=lambda gpu: gpu.memory_total)
        
        settings["use_gpu"] = True
        settings["max_memory_mb"] = best_gpu.memory_total
        
        # Adjust batch size based on GPU memory
        if best_gpu.memory_total >= 8192:  # 8GB+
            settings["batch_size"] = 4
            settings["quality"] = "high"
        elif best_gpu.memory_total >= 4096:  # 4GB+
            settings["batch_size"] = 2
            settings["quality"] = "medium"
        else:  # <4GB
            settings["batch_size"] = 1
            settings["quality"] = "low"
    
    return settings
