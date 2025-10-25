"""Tests for comparison engine functionality."""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.comparison_engine import (  # noqa: E402
    ComparisonMetrics,
    ParameterComparison,
    ComparisonResult,
    compare_models,
    validate_ply_file,
    _check_numpy_available,
    _parse_ply_header,
    _calculate_psnr,
    _calculate_ssim_simple,
    _calculate_mse,
    _calculate_correlation,
    _extract_ply_vertices,
    _calculate_volume_estimate,
    _calculate_surface_area_estimate,
    _compare_parameters,
    _generate_html_report,
)
from project.logging_util import read_logs  # noqa: E402


class TestComparisonEngine(TestCase):
    """Test cases for comparison engine functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_check_numpy_available(self):
        """Test numpy availability check."""
        result = _check_numpy_available()
        self.assertIsInstance(result, bool)
    
    def test_parse_ply_header(self):
        """Test PLY header parsing."""
        # Create a test PLY file
        ply_content = """ply
format ascii 1.0
element vertex 100
property float x
property float y
property float z
element face 50
property list uchar int vertex_indices
end_header
"""
        ply_file = self.tmp_dir / "test.ply"
        ply_file.write_text(ply_content)
        
        header = _parse_ply_header(ply_file)
        
        self.assertEqual(header['vertex_count'], 100)
        self.assertEqual(header['face_count'], 50)
        self.assertEqual(header['format'], 'ascii')
        self.assertIn('property float x', header['properties'])
    
    def test_calculate_psnr(self):
        """Test PSNR calculation."""
        # Test with perfect match (MSE = 0)
        psnr_inf = _calculate_psnr(0.0)
        self.assertEqual(psnr_inf, float('inf'))
        
        # Test with non-zero MSE
        psnr = _calculate_psnr(0.01)
        self.assertGreater(psnr, 0)
        self.assertIsInstance(psnr, float)
    
    def test_calculate_ssim_simple(self):
        """Test SSIM calculation."""
        data_a = [1.0, 2.0, 3.0, 4.0, 5.0]
        data_b = [1.1, 2.1, 3.1, 4.1, 5.1]
        
        ssim = _calculate_ssim_simple(data_a, data_b)
        self.assertIsInstance(ssim, float)
        self.assertGreaterEqual(ssim, 0.0)
        self.assertLessEqual(ssim, 1.0)
    
    def test_calculate_mse(self):
        """Test MSE calculation."""
        data_a = [1.0, 2.0, 3.0]
        data_b = [1.1, 2.1, 3.1]
        
        mse = _calculate_mse(data_a, data_b)
        self.assertIsInstance(mse, float)
        self.assertGreaterEqual(mse, 0.0)
    
    def test_calculate_correlation(self):
        """Test correlation calculation."""
        data_a = [1.0, 2.0, 3.0, 4.0, 5.0]
        data_b = [2.0, 4.0, 6.0, 8.0, 10.0]  # Perfect positive correlation
        
        correlation = _calculate_correlation(data_a, data_b)
        self.assertIsInstance(correlation, float)
        self.assertGreaterEqual(correlation, -1.0)
        self.assertLessEqual(correlation, 1.0)
    
    def test_extract_ply_vertices(self):
        """Test vertex extraction from PLY file."""
        # Create a test PLY file with vertices
        ply_content = """ply
format ascii 1.0
element vertex 3
property float x
property float y
property float z
element face 0
end_header
1.0 2.0 3.0
4.0 5.0 6.0
7.0 8.0 9.0
"""
        ply_file = self.tmp_dir / "test.ply"
        ply_file.write_text(ply_content)
        
        vertices = _extract_ply_vertices(ply_file)
        
        self.assertEqual(len(vertices), 3)
        self.assertEqual(vertices[0], (1.0, 2.0, 3.0))
        self.assertEqual(vertices[1], (4.0, 5.0, 6.0))
        self.assertEqual(vertices[2], (7.0, 8.0, 9.0))
    
    def test_calculate_volume_estimate(self):
        """Test volume estimation."""
        vertices = [
            (0.0, 0.0, 0.0),
            (1.0, 1.0, 1.0),
            (2.0, 2.0, 2.0)
        ]
        
        volume = _calculate_volume_estimate(vertices)
        self.assertIsInstance(volume, float)
        self.assertGreaterEqual(volume, 0.0)
    
    def test_calculate_surface_area_estimate(self):
        """Test surface area estimation."""
        vertices = [
            (0.0, 0.0, 0.0),
            (1.0, 1.0, 1.0),
            (2.0, 2.0, 2.0)
        ]
        
        surface_area = _calculate_surface_area_estimate(vertices)
        self.assertIsInstance(surface_area, float)
        self.assertGreaterEqual(surface_area, 0.0)
    
    def test_compare_parameters(self):
        """Test parameter comparison."""
        params_a = {
            'threshold': 0.01,
            'max_frames': 100,
            'quality': 'high'
        }
        params_b = {
            'threshold': 0.02,
            'max_frames': 150,
            'quality': 'medium'
        }
        
        comparisons = _compare_parameters(params_a, params_b)
        
        self.assertEqual(len(comparisons), 2)  # Only numeric parameters
        
        # Check threshold comparison
        threshold_comp = next(c for c in comparisons if c.parameter_name == 'threshold')
        self.assertEqual(threshold_comp.value_a, 0.01)
        self.assertEqual(threshold_comp.value_b, 0.02)
        self.assertEqual(threshold_comp.difference, 0.01)
        self.assertEqual(threshold_comp.percentage_diff, 100.0)
    
    def test_validate_ply_file_nonexistent(self):
        """Test validation of non-existent PLY file."""
        ply_path = self.tmp_dir / "nonexistent.ply"
        is_valid, message = validate_ply_file(ply_path)
        self.assertFalse(is_valid)
        self.assertIn("does not exist", message)
    
    def test_validate_ply_file_invalid_format(self):
        """Test validation of invalid PLY format."""
        ply_path = self.tmp_dir / "invalid.ply"
        ply_path.write_text("not a ply file")
        
        is_valid, message = validate_ply_file(ply_path)
        self.assertFalse(is_valid)
        self.assertIn("does not start with 'ply'", message)
    
    def test_validate_ply_file_valid(self):
        """Test validation of valid PLY file."""
        ply_content = """ply
format ascii 1.0
element vertex 3
property float x
property float y
property float z
element face 1
property list uchar int vertex_indices
end_header
1.0 2.0 3.0
4.0 5.0 6.0
7.0 8.0 9.0
3 0 1 2
"""
        ply_path = self.tmp_dir / "valid.ply"
        ply_path.write_text(ply_content)
        
        is_valid, message = validate_ply_file(ply_path)
        self.assertTrue(is_valid)
        self.assertEqual(message, "Valid PLY file.")
    
    def test_compare_models_nonexistent_a(self):
        """Test comparison with non-existent model A."""
        model_a = self.tmp_dir / "nonexistent_a.ply"
        model_b = self.tmp_dir / "model_b.ply"
        model_b.touch()
        
        result = compare_models(model_a, model_b)
        
        self.assertFalse(result.success)
        self.assertIn("does not exist", result.message)
    
    def test_compare_models_nonexistent_b(self):
        """Test comparison with non-existent model B."""
        model_a = self.tmp_dir / "model_a.ply"
        model_b = self.tmp_dir / "nonexistent_b.ply"
        model_a.touch()
        
        result = compare_models(model_a, model_b)
        
        self.assertFalse(result.success)
        self.assertIn("does not exist", result.message)
    
    def test_compare_models_no_numpy(self):
        """Test comparison without numpy available."""
        model_a = self.tmp_dir / "model_a.ply"
        model_b = self.tmp_dir / "model_b.ply"
        model_a.touch()
        model_b.touch()
        
        with mock.patch('project.comparison_engine._check_numpy_available', return_value=False):
            result = compare_models(model_a, model_b)
            
            self.assertFalse(result.success)
            self.assertIn("NumPy not available", result.message)
    
    def test_compare_models_success(self):
        """Test successful model comparison."""
        # Create test PLY files
        ply_content_a = """ply
format ascii 1.0
element vertex 3
property float x
property float y
property float z
element face 0
end_header
1.0 2.0 3.0
4.0 5.0 6.0
7.0 8.0 9.0
"""
        ply_content_b = """ply
format ascii 1.0
element vertex 3
property float x
property float y
property float z
element face 0
end_header
1.1 2.1 3.1
4.1 5.1 6.1
7.1 8.1 9.1
"""
        
        model_a = self.tmp_dir / "model_a.ply"
        model_b = self.tmp_dir / "model_b.ply"
        model_a.write_text(ply_content_a)
        model_b.write_text(ply_content_b)
        
        # Test parameters
        params_a = {'threshold': 0.01, 'quality': 'high'}
        params_b = {'threshold': 0.02, 'quality': 'medium'}
        
        result = compare_models(model_a, model_b, params_a, params_b, self.tmp_dir / "output")
        
        self.assertTrue(result.success)
        self.assertIsInstance(result.metrics, ComparisonMetrics)
        self.assertGreater(len(result.parameter_comparisons), 0)
        self.assertTrue(result.html_report_path.exists())
    
    def test_compare_models_logging(self):
        """Test that comparison operations are properly logged."""
        ply_content = """ply
format ascii 1.0
element vertex 2
property float x
property float y
property float z
element face 0
end_header
1.0 2.0 3.0
4.0 5.0 6.0
"""
        
        model_a = self.tmp_dir / "model_a.ply"
        model_b = self.tmp_dir / "model_b.ply"
        model_a.write_text(ply_content)
        model_b.write_text(ply_content)
        
        compare_models(model_a, model_b, output_dir=self.tmp_dir / "output")
        
        # Check that logging occurred
        logs = read_logs()
        comparison_logs = [log for log in logs if log.get("event") == "model_comparison_completed"]
        self.assertTrue(len(comparison_logs) > 0)
    
    def test_generate_html_report(self):
        """Test HTML report generation."""
        # Create a mock result
        result = ComparisonResult(
            model_a_path=Path("model_a.ply"),
            model_b_path=Path("model_b.ply"),
            metrics=ComparisonMetrics(
                psnr=30.5,
                ssim=0.95,
                mse=0.001,
                correlation=0.98,
                vertex_count_diff=10,
                face_count_diff=5,
                volume_diff=1.5,
                surface_area_diff=2.0
            ),
            parameter_comparisons=[
                ParameterComparison(
                    parameter_name="threshold",
                    value_a=0.01,
                    value_b=0.02,
                    difference=0.01,
                    percentage_diff=100.0,
                    impact_score=0.8
                )
            ],
            html_report_path=Path(),
            success=True,
            message="Test"
        )
        
        output_path = self.tmp_dir / "test_report.html"
        _generate_html_report(result, output_path)
        
        self.assertTrue(output_path.exists())
        
        # Check HTML content
        html_content = output_path.read_text()
        self.assertIn("PLY Model Comparison Report", html_content)
        self.assertIn("30.5", html_content)  # PSNR value
        self.assertIn("0.95", html_content)  # SSIM value
        self.assertIn("threshold", html_content)  # Parameter name
    
    def test_comparison_metrics_creation(self):
        """Test ComparisonMetrics dataclass creation."""
        metrics = ComparisonMetrics(
            psnr=25.5,
            ssim=0.85,
            mse=0.01,
            correlation=0.9,
            vertex_count_diff=100,
            face_count_diff=50,
            volume_diff=2.5,
            surface_area_diff=1.8
        )
        
        self.assertEqual(metrics.psnr, 25.5)
        self.assertEqual(metrics.ssim, 0.85)
        self.assertEqual(metrics.mse, 0.01)
        self.assertEqual(metrics.correlation, 0.9)
        self.assertEqual(metrics.vertex_count_diff, 100)
        self.assertEqual(metrics.face_count_diff, 50)
        self.assertEqual(metrics.volume_diff, 2.5)
        self.assertEqual(metrics.surface_area_diff, 1.8)
    
    def test_parameter_comparison_creation(self):
        """Test ParameterComparison dataclass creation."""
        param = ParameterComparison(
            parameter_name="threshold",
            value_a=0.01,
            value_b=0.02,
            difference=0.01,
            percentage_diff=100.0,
            impact_score=0.8
        )
        
        self.assertEqual(param.parameter_name, "threshold")
        self.assertEqual(param.value_a, 0.01)
        self.assertEqual(param.value_b, 0.02)
        self.assertEqual(param.difference, 0.01)
        self.assertEqual(param.percentage_diff, 100.0)
        self.assertEqual(param.impact_score, 0.8)
    
    def test_comparison_result_creation(self):
        """Test ComparisonResult dataclass creation."""
        result = ComparisonResult(
            model_a_path=Path("model_a.ply"),
            model_b_path=Path("model_b.ply"),
            metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
            parameter_comparisons=[],
            html_report_path=Path("report.html"),
            success=True,
            message="Success"
        )
        
        self.assertEqual(result.model_a_path, Path("model_a.ply"))
        self.assertEqual(result.model_b_path, Path("model_b.ply"))
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Success")

