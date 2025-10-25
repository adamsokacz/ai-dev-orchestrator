"""Tests for GPU detection functionality."""

import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.gpu_detection import (  # noqa: E402
    GPUInfo,
    GPUDetectionResult,
    detect_gpu_capabilities,
    get_gpu_summary,
    validate_gpu_requirements,
    get_recommended_settings,
    _check_nvidia_smi_available,
    _get_nvidia_smi_info,
    _get_cuda_version,
    _detect_gpus,
    _check_cpu_fallback,
)
from project.logging_util import read_logs  # noqa: E402


class TestGPUDetection(TestCase):
    """Test cases for GPU detection functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
    
    def test_gpu_info_creation(self):
        """Test GPUInfo dataclass creation."""
        gpu = GPUInfo(
            name="NVIDIA GeForce RTX 3080",
            memory_total=10240,
            memory_free=8192,
            memory_used=2048,
            driver_version="470.86",
            cuda_version="11.4",
            compute_capability="8.6",
            is_available=True
        )
        
        self.assertEqual(gpu.name, "NVIDIA GeForce RTX 3080")
        self.assertEqual(gpu.memory_total, 10240)
        self.assertEqual(gpu.memory_free, 8192)
        self.assertEqual(gpu.memory_used, 2048)
        self.assertEqual(gpu.driver_version, "470.86")
        self.assertEqual(gpu.cuda_version, "11.4")
        self.assertEqual(gpu.compute_capability, "8.6")
        self.assertTrue(gpu.is_available)
    
    def test_gpu_detection_result_creation(self):
        """Test GPUDetectionResult dataclass creation."""
        gpu = GPUInfo("RTX 3080", 10240, 8192, 2048, "470.86", "11.4", "8.6", True)
        
        result = GPUDetectionResult(
            gpus=[gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="GPU detection successful"
        )
        
        self.assertEqual(len(result.gpus), 1)
        self.assertTrue(result.cuda_available)
        self.assertEqual(result.cuda_version, "11.4")
        self.assertFalse(result.fallback_to_cpu)
        self.assertTrue(result.success)
        self.assertEqual(result.message, "GPU detection successful")
    
    def test_check_nvidia_smi_available_success(self):
        """Test nvidia-smi availability check when available."""
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "NVIDIA-SMI 470.86"
            
            self.assertTrue(_check_nvidia_smi_available())
    
    def test_check_nvidia_smi_available_failure(self):
        """Test nvidia-smi availability check when not available."""
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "nvidia-smi: command not found"
            
            self.assertFalse(_check_nvidia_smi_available())
    
    def test_get_nvidia_smi_info_success(self):
        """Test successful nvidia-smi info retrieval."""
        mock_output = "NVIDIA GeForce RTX 3080, 10240, 8192, 2048, 470.86, 8.6"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = mock_output
            
            info = _get_nvidia_smi_info()
            
            self.assertIsNotNone(info)
            self.assertIn('gpus', info)
            self.assertEqual(len(info['gpus']), 1)
            
            gpu = info['gpus'][0]
            self.assertEqual(gpu['name'], "NVIDIA GeForce RTX 3080")
            self.assertEqual(gpu['memory_total'], 10240)
            self.assertEqual(gpu['memory_free'], 8192)
            self.assertEqual(gpu['memory_used'], 2048)
            self.assertEqual(gpu['driver_version'], "470.86")
            self.assertEqual(gpu['compute_capability'], "8.6")
    
    def test_get_nvidia_smi_info_failure(self):
        """Test nvidia-smi info retrieval failure."""
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Error"
            
            info = _get_nvidia_smi_info()
            self.assertIsNone(info)
    
    def test_get_cuda_version_nvcc(self):
        """Test CUDA version detection via nvcc."""
        mock_output = "Cuda compilation tools, release 11.4, V11.4.120"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = mock_output
            
            version = _get_cuda_version()
            self.assertEqual(version, "11.4")
    
    def test_get_cuda_version_nvidia_smi(self):
        """Test CUDA version detection via nvidia-smi fallback."""
        with mock.patch('subprocess.run') as mock_run:
            # First call (nvcc) fails
            mock_run.side_effect = [
                mock.Mock(returncode=1, stdout="", stderr="nvcc not found"),
                mock.Mock(returncode=0, stdout="470.86", stderr="")
            ]
            
            version = _get_cuda_version()
            self.assertEqual(version, "driver_detected")
    
    def test_get_cuda_version_not_available(self):
        """Test CUDA version detection when not available."""
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Command not found"
            
            version = _get_cuda_version()
            self.assertIsNone(version)
    
    def test_detect_gpus_no_nvidia_smi(self):
        """Test GPU detection when nvidia-smi is not available."""
        with mock.patch('project.gpu_detection._check_nvidia_smi_available', return_value=False):
            gpus = _detect_gpus()
            self.assertEqual(len(gpus), 0)
    
    def test_detect_gpus_success(self):
        """Test successful GPU detection."""
        mock_nvidia_info = {
            'gpus': [{
                'name': 'NVIDIA GeForce RTX 3080',
                'memory_total': 10240,
                'memory_free': 8192,
                'memory_used': 2048,
                'driver_version': '470.86',
                'compute_capability': '8.6'
            }]
        }
        
        with mock.patch('project.gpu_detection._check_nvidia_smi_available', return_value=True), \
             mock.patch('project.gpu_detection._get_nvidia_smi_info', return_value=mock_nvidia_info), \
             mock.patch('project.gpu_detection._get_cuda_version', return_value="11.4"):
            
            gpus = _detect_gpus()
            
            self.assertEqual(len(gpus), 1)
            gpu = gpus[0]
            self.assertEqual(gpu.name, "NVIDIA GeForce RTX 3080")
            self.assertEqual(gpu.memory_total, 10240)
            self.assertEqual(gpu.cuda_version, "11.4")
            self.assertTrue(gpu.is_available)
    
    def test_check_cpu_fallback_success(self):
        """Test CPU fallback availability check."""
        with mock.patch('multiprocessing.cpu_count', return_value=8):
            available, message = _check_cpu_fallback()
            
            self.assertTrue(available)
            self.assertIn("8 cores", message)
    
    def test_check_cpu_fallback_failure(self):
        """Test CPU fallback when multiprocessing fails."""
        with mock.patch('multiprocessing.cpu_count', side_effect=Exception("CPU count failed")):
            available, message = _check_cpu_fallback()
            
            self.assertFalse(available)
            self.assertIn("CPU fallback error", message)
    
    def test_detect_gpu_capabilities_with_gpu(self):
        """Test GPU capabilities detection with GPU available."""
        mock_gpu = GPUInfo("RTX 3080", 10240, 8192, 2048, "470.86", "11.4", "8.6", True)
        
        with mock.patch('project.gpu_detection._detect_gpus', return_value=[mock_gpu]), \
             mock.patch('project.gpu_detection._check_cpu_fallback', return_value=(True, "CPU available")):
            
            result = detect_gpu_capabilities()
            
            self.assertEqual(len(result.gpus), 1)
            self.assertTrue(result.cuda_available)
            self.assertEqual(result.cuda_version, "11.4")
            self.assertFalse(result.fallback_to_cpu)
            self.assertTrue(result.success)
    
    def test_detect_gpu_capabilities_no_gpu(self):
        """Test GPU capabilities detection without GPU."""
        with mock.patch('project.gpu_detection._detect_gpus', return_value=[]), \
             mock.patch('project.gpu_detection._check_cpu_fallback', return_value=(True, "CPU available")):
            
            result = detect_gpu_capabilities()
            
            self.assertEqual(len(result.gpus), 0)
            self.assertFalse(result.cuda_available)
            self.assertIsNone(result.cuda_version)
            self.assertTrue(result.fallback_to_cpu)
            self.assertTrue(result.success)
    
    def test_detect_gpu_capabilities_no_fallback(self):
        """Test GPU capabilities detection without GPU or CPU fallback."""
        with mock.patch('project.gpu_detection._detect_gpus', return_value=[]), \
             mock.patch('project.gpu_detection._check_cpu_fallback', return_value=(False, "CPU not available")):
            
            result = detect_gpu_capabilities()
            
            self.assertEqual(len(result.gpus), 0)
            self.assertFalse(result.cuda_available)
            self.assertTrue(result.fallback_to_cpu)
            self.assertFalse(result.success)
    
    def test_get_gpu_summary_with_gpu(self):
        """Test GPU summary with GPU available."""
        mock_gpu = GPUInfo("RTX 3080", 10240, 8192, 2048, "470.86", "11.4", "8.6", True)
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            summary = get_gpu_summary()
            
            self.assertEqual(summary['gpu_count'], 1)
            self.assertTrue(summary['cuda_available'])
            self.assertEqual(summary['cuda_version'], "11.4")
            self.assertFalse(summary['fallback_to_cpu'])
            self.assertTrue(summary['success'])
            self.assertIn('gpus', summary)
            self.assertEqual(len(summary['gpus']), 1)
    
    def test_get_gpu_summary_no_gpu(self):
        """Test GPU summary without GPU."""
        mock_result = GPUDetectionResult(
            gpus=[],
            cuda_available=False,
            cuda_version=None,
            fallback_to_cpu=True,
            success=True,
            message="No GPU, using CPU"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            summary = get_gpu_summary()
            
            self.assertEqual(summary['gpu_count'], 0)
            self.assertFalse(summary['cuda_available'])
            self.assertIsNone(summary['cuda_version'])
            self.assertTrue(summary['fallback_to_cpu'])
            self.assertTrue(summary['success'])
            self.assertNotIn('gpus', summary)
    
    def test_validate_gpu_requirements_with_gpu(self):
        """Test GPU requirements validation with sufficient GPU."""
        mock_gpu = GPUInfo("RTX 3080", 10240, 8192, 2048, "470.86", "11.4", "8.6", True)
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            valid, message = validate_gpu_requirements()
            
            self.assertTrue(valid)
            self.assertIn("GPU requirements met", message)
    
    def test_validate_gpu_requirements_insufficient_memory(self):
        """Test GPU requirements validation with insufficient GPU memory."""
        mock_gpu = GPUInfo("GTX 1050", 1024, 512, 512, "470.86", "11.4", "6.1", True)
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            valid, message = validate_gpu_requirements()
            
            self.assertFalse(valid)
            self.assertIn("sufficient memory", message)
    
    def test_validate_gpu_requirements_cpu_fallback(self):
        """Test GPU requirements validation with CPU fallback."""
        mock_result = GPUDetectionResult(
            gpus=[],
            cuda_available=False,
            cuda_version=None,
            fallback_to_cpu=True,
            success=True,
            message="No GPU, using CPU"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            valid, message = validate_gpu_requirements()
            
            self.assertTrue(valid)
            self.assertIn("CPU fallback", message)
    
    def test_get_recommended_settings_high_end_gpu(self):
        """Test recommended settings for high-end GPU."""
        mock_gpu = GPUInfo("RTX 4090", 24576, 20480, 4096, "470.86", "11.4", "8.9", True)
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            settings = get_recommended_settings()
            
            self.assertTrue(settings['use_gpu'])
            self.assertEqual(settings['batch_size'], 4)
            self.assertEqual(settings['quality'], "high")
            self.assertEqual(settings['max_memory_mb'], 24576)
    
    def test_get_recommended_settings_mid_range_gpu(self):
        """Test recommended settings for mid-range GPU."""
        mock_gpu = GPUInfo("RTX 3070", 8192, 6144, 2048, "470.86", "11.4", "8.6", True)
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            settings = get_recommended_settings()
            
            self.assertTrue(settings['use_gpu'])
            self.assertEqual(settings['batch_size'], 4)  # 8192MB >= 8192MB, so high-end settings
            self.assertEqual(settings['quality'], "high")
            self.assertEqual(settings['max_memory_mb'], 8192)
    
    def test_get_recommended_settings_low_end_gpu(self):
        """Test recommended settings for low-end GPU."""
        mock_gpu = GPUInfo("GTX 1660", 3072, 2048, 1024, "470.86", "11.4", "7.5", True)  # 3GB GPU
        mock_result = GPUDetectionResult(
            gpus=[mock_gpu],
            cuda_available=True,
            cuda_version="11.4",
            fallback_to_cpu=False,
            success=True,
            message="Success"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            settings = get_recommended_settings()
            
            self.assertTrue(settings['use_gpu'])
            self.assertEqual(settings['batch_size'], 1)  # 3072MB < 4096MB, so low-end settings
            self.assertEqual(settings['quality'], "low")
            self.assertEqual(settings['max_memory_mb'], 3072)
    
    def test_get_recommended_settings_no_gpu(self):
        """Test recommended settings without GPU."""
        mock_result = GPUDetectionResult(
            gpus=[],
            cuda_available=False,
            cuda_version=None,
            fallback_to_cpu=True,
            success=True,
            message="No GPU, using CPU"
        )
        
        with mock.patch('project.gpu_detection.detect_gpu_capabilities', return_value=mock_result):
            settings = get_recommended_settings()
            
            self.assertFalse(settings['use_gpu'])
            self.assertEqual(settings['batch_size'], 1)
            self.assertEqual(settings['quality'], "medium")
            self.assertEqual(settings['max_memory_mb'], 1024)
    
    def test_detect_gpu_capabilities_logging(self):
        """Test that GPU detection operations are properly logged."""
        mock_gpu = GPUInfo("RTX 3080", 10240, 8192, 2048, "470.86", "11.4", "8.6", True)
        
        with mock.patch('project.gpu_detection._detect_gpus', return_value=[mock_gpu]), \
             mock.patch('project.gpu_detection._check_cpu_fallback', return_value=(True, "CPU available")):
            
            detect_gpu_capabilities()
            
            # Check that logging occurred
            logs = read_logs()
            detection_logs = [log for log in logs if log.get("event") == "gpu_detection_completed"]
            self.assertTrue(len(detection_logs) > 0)
