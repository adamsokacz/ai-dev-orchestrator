#!/usr/bin/env python3
"""
Unit tests for parameter_sweeps module.
"""

import json
import shutil
import tempfile
from pathlib import Path
from unittest import TestCase, mock

from project.parameter_sweeps import (
    ParameterSet,
    ParameterSweepResult,
    SweepResult,
    load_sweep_results,
    run_parameter_sweep,
    validate_parameter_ranges,
)


class TestParameterSweeps(TestCase):
    """Test parameter sweep functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir))

    def test_validate_parameter_ranges_valid(self):
        """Test validation of valid parameter ranges."""
        is_valid, message = validate_parameter_ranges(
            video_intervals=[1.0, 2.0],
            sharp_thresholds=[0.01, 0.05],
            colmap_qualities=["medium", "high"],
            ply_max_sizes=[50.0, 100.0]
        )
        self.assertTrue(is_valid)
        self.assertEqual(message, "All parameter ranges are valid")

    def test_validate_parameter_ranges_invalid_video_intervals(self):
        """Test validation with invalid video intervals."""
        is_valid, message = validate_parameter_ranges(
            video_intervals=[-1.0, 0.0],
            sharp_thresholds=[0.01],
            colmap_qualities=["medium"],
            ply_max_sizes=[50.0]
        )
        self.assertFalse(is_valid)
        self.assertIn("Video intervals must be positive", message)

    def test_validate_parameter_ranges_invalid_sharp_thresholds(self):
        """Test validation with invalid sharp thresholds."""
        is_valid, message = validate_parameter_ranges(
            video_intervals=[1.0],
            sharp_thresholds=[-0.01],
            colmap_qualities=["medium"],
            ply_max_sizes=[50.0]
        )
        self.assertFalse(is_valid)
        self.assertIn("Sharp thresholds must be non-negative", message)

    def test_validate_parameter_ranges_invalid_colmap_qualities(self):
        """Test validation with invalid COLMAP qualities."""
        is_valid, message = validate_parameter_ranges(
            video_intervals=[1.0],
            sharp_thresholds=[0.01],
            colmap_qualities=["invalid"],
            ply_max_sizes=[50.0]
        )
        self.assertFalse(is_valid)
        self.assertIn("COLMAP qualities must be one of", message)

    def test_validate_parameter_ranges_invalid_ply_max_sizes(self):
        """Test validation with invalid PLY max sizes."""
        is_valid, message = validate_parameter_ranges(
            video_intervals=[1.0],
            sharp_thresholds=[0.01],
            colmap_qualities=["medium"],
            ply_max_sizes=[-50.0, 0.0]
        )
        self.assertFalse(is_valid)
        self.assertIn("PLY max sizes must be positive", message)

    def test_parameter_set_creation(self):
        """Test ParameterSet dataclass creation."""
        param_set = ParameterSet(
            run_id="test_run_001",
            video_interval=1.0,
            sharp_threshold=0.01,
            colmap_quality="medium",
            ply_max_size_mb=100.0,
            metadata={"test": "value"}
        )
        
        self.assertEqual(param_set.run_id, "test_run_001")
        self.assertEqual(param_set.video_interval, 1.0)
        self.assertEqual(param_set.sharp_threshold, 0.01)
        self.assertEqual(param_set.colmap_quality, "medium")
        self.assertEqual(param_set.ply_max_size_mb, 100.0)
        self.assertEqual(param_set.metadata, {"test": "value"})

    def test_sweep_result_creation(self):
        """Test SweepResult dataclass creation."""
        result = SweepResult(
            run_id="test_run_001",
            success=True,
            output_path=Path("/test/output.ply"),
            processing_time=10.5,
            error_message=None,
            metadata={"test": "value"}
        )
        
        self.assertEqual(result.run_id, "test_run_001")
        self.assertTrue(result.success)
        self.assertEqual(result.output_path, Path("/test/output.ply"))
        self.assertEqual(result.processing_time, 10.5)
        self.assertIsNone(result.error_message)
        self.assertEqual(result.metadata, {"test": "value"})

    def test_parameter_sweep_result_creation(self):
        """Test ParameterSweepResult dataclass creation."""
        result = ParameterSweepResult(
            sweep_id="test_sweep",
            total_runs=10,
            successful_runs=8,
            failed_runs=2,
            results=[],
            sweep_config={"test": "config"},
            output_directory=Path("/test/output"),
            success=True,
            message="Test completed"
        )
        
        self.assertEqual(result.sweep_id, "test_sweep")
        self.assertEqual(result.total_runs, 10)
        self.assertEqual(result.successful_runs, 8)
        self.assertEqual(result.failed_runs, 2)
        self.assertEqual(result.sweep_config, {"test": "config"})
        self.assertEqual(result.output_directory, Path("/test/output"))
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Test completed")

    def test_run_parameter_sweep_missing_video(self):
        """Test parameter sweep with missing input video."""
        result = run_parameter_sweep(
            input_video=Path("missing_video.mp4"),
            output_directory=self.tmp_dir / "output",
            video_intervals=[1.0],
            sharp_thresholds=[0.01],
            colmap_qualities=["medium"],
            ply_max_sizes=[50.0]
        )
        
        self.assertFalse(result.success)
        self.assertIn("Input video not found", result.message)

    def test_run_parameter_sweep_success(self):
        """Test successful parameter sweep."""
        # Create a dummy video file
        video_path = self.tmp_dir / "test_video.mp4"
        video_path.write_bytes(b"dummy video content")
        
        result = run_parameter_sweep(
            input_video=video_path,
            output_directory=self.tmp_dir / "output",
            video_intervals=[1.0, 2.0],
            sharp_thresholds=[0.01, 0.05],
            colmap_qualities=["medium"],
            ply_max_sizes=[50.0],
            sweep_id="test_sweep"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.sweep_id, "test_sweep")
        self.assertEqual(result.total_runs, 4)  # 2 * 2 * 1 * 1
        self.assertEqual(result.successful_runs, 4)
        self.assertEqual(result.failed_runs, 0)
        self.assertEqual(len(result.results), 4)
        
        # Check that results file was created
        results_file = result.output_directory / f"{result.sweep_id}_results.json"
        self.assertTrue(results_file.exists())

    def test_run_parameter_sweep_with_resume(self):
        """Test parameter sweep with resume functionality."""
        # Create a dummy video file
        video_path = self.tmp_dir / "test_video.mp4"
        video_path.write_bytes(b"dummy video content")
        
        result = run_parameter_sweep(
            input_video=video_path,
            output_directory=self.tmp_dir / "output",
            video_intervals=[1.0, 2.0],
            sharp_thresholds=[0.01, 0.05],
            colmap_qualities=["medium"],
            ply_max_sizes=[50.0],
            sweep_id="test_sweep",
            resume_from=2
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.total_runs, 4)
        self.assertEqual(len(result.results), 2)  # Only 2 runs from resume point

    def test_load_sweep_results(self):
        """Test loading sweep results from JSON file."""
        # Create a dummy results file
        results_data = {
            "sweep_id": "test_sweep",
            "total_runs": 2,
            "successful_runs": 2,
            "failed_runs": 0,
            "success": True,
            "message": "Test completed",
            "sweep_config": {"test": "config"},
            "results": [
                {
                    "run_id": "test_run_001",
                    "success": True,
                    "output_path": "/test/output1.ply",
                    "processing_time": 10.0,
                    "error_message": None,
                    "metadata": {"test": "value1"}
                },
                {
                    "run_id": "test_run_002",
                    "success": True,
                    "output_path": "/test/output2.ply",
                    "processing_time": 15.0,
                    "error_message": None,
                    "metadata": {"test": "value2"}
                }
            ]
        }
        
        results_file = self.tmp_dir / "test_results.json"
        results_file.write_text(json.dumps(results_data), encoding="utf-8")
        
        loaded_result = load_sweep_results(results_file)
        
        self.assertEqual(loaded_result.sweep_id, "test_sweep")
        self.assertEqual(loaded_result.total_runs, 2)
        self.assertEqual(loaded_result.successful_runs, 2)
        self.assertEqual(loaded_result.failed_runs, 0)
        self.assertTrue(loaded_result.success)
        self.assertEqual(len(loaded_result.results), 2)
        
        # Check first result
        first_result = loaded_result.results[0]
        self.assertEqual(first_result.run_id, "test_run_001")
        self.assertTrue(first_result.success)
        self.assertEqual(first_result.output_path, Path("/test/output1.ply"))
        self.assertEqual(first_result.processing_time, 10.0)
        self.assertIsNone(first_result.error_message)

    def test_load_sweep_results_missing_file(self):
        """Test loading sweep results from missing file."""
        missing_file = self.tmp_dir / "missing_results.json"
        
        with self.assertRaises(FileNotFoundError):
            load_sweep_results(missing_file)

    def test_parameter_sweep_logging(self):
        """Test that parameter sweep operations are properly logged."""
        # Create a dummy video file
        video_path = self.tmp_dir / "test_video.mp4"
        video_path.write_bytes(b"dummy video content")
        
        with mock.patch("project.parameter_sweeps.log_event") as mock_log:
            run_parameter_sweep(
                input_video=video_path,
                output_directory=self.tmp_dir / "output",
                video_intervals=[1.0],
                sharp_thresholds=[0.01],
                colmap_qualities=["medium"],
                ply_max_sizes=[50.0],
                sweep_id="test_sweep"
            )
            
            # Check that logging events were called
            self.assertTrue(mock_log.called)
            
            # Check for specific log events
            log_calls = [call[0][0] for call in mock_log.call_args_list]
            self.assertIn("parameter_sweep_started", log_calls)
            self.assertIn("parameter_sweep_completed", log_calls)
