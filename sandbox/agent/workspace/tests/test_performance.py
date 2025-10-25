"""Unit tests for performance optimization functionality."""

import gc
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from project.performance import (
    PerformanceMonitor,
    PerformanceMetrics,
    SystemResources,
    PerformanceProfile,
    OptimizedVideoProcessor,
    OptimizedImageProcessor,
    OptimizedPLYGenerator,
    get_performance_recommendations,
    optimize_system_performance,
    get_global_monitor,
    log_performance_metrics
)


class TestPerformanceMonitor(unittest.TestCase):
    """Test performance monitoring functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.monitor = PerformanceMonitor(max_metrics=10)
    
    def test_start_operation(self):
        """Test starting an operation."""
        operation_id = self.monitor.start_operation("test_operation", {"param": "value"})
        
        self.assertIsInstance(operation_id, str)
        self.assertIn("test_operation", operation_id)
        self.assertEqual(len(self.monitor.metrics), 1)
        
        metric = self.monitor.metrics[0]
        self.assertEqual(metric.operation, "test_operation")
        self.assertFalse(metric.success)
        self.assertEqual(metric.metadata, {"param": "value"})
    
    def test_end_operation(self):
        """Test ending an operation."""
        operation_id = self.monitor.start_operation("test_operation")
        
        # Wait a bit to ensure duration > 0
        time.sleep(0.01)
        
        metric = self.monitor.end_operation(operation_id, success=True)
        
        self.assertTrue(metric.success)
        self.assertGreater(metric.duration, 0)
        self.assertGreater(metric.memory_usage_mb, 0)
    
    def test_end_operation_with_error(self):
        """Test ending an operation with error."""
        operation_id = self.monitor.start_operation("test_operation")
        
        metric = self.monitor.end_operation(operation_id, success=False, error_message="Test error")
        
        self.assertFalse(metric.success)
        self.assertEqual(metric.error_message, "Test error")
    
    def test_get_system_resources(self):
        """Test getting system resources."""
        resources = self.monitor.get_system_resources()
        
        self.assertIsInstance(resources, SystemResources)
        self.assertGreater(resources.total_memory_mb, 0)
        self.assertGreaterEqual(resources.memory_percent, 0)
        self.assertGreater(resources.cpu_count, 0)
        self.assertGreaterEqual(resources.cpu_percent, 0)
    
    def test_get_performance_profile(self):
        """Test getting performance profile."""
        # Add some test metrics
        self.monitor.start_operation("test_op")
        time.sleep(0.01)
        self.monitor.end_operation("test_op", success=True)
        
        profile = self.monitor.get_performance_profile("test_op")
        
        self.assertIsInstance(profile, PerformanceProfile)
        self.assertEqual(profile.operation, "test_op")
        self.assertGreater(profile.total_duration, 0)
        self.assertGreater(profile.memory_peak_mb, 0)
        self.assertEqual(profile.success_rate, 1.0)
    
    def test_optimize_memory_usage(self):
        """Test memory optimization."""
        result = self.monitor.optimize_memory_usage()
        
        self.assertIn("memory_before_mb", result)
        self.assertIn("memory_after_mb", result)
        self.assertIn("memory_freed_mb", result)
        self.assertIn("garbage_collected", result)
    
    def test_max_metrics_limit(self):
        """Test that metrics are limited to max_metrics."""
        # Add more metrics than max_metrics
        for i in range(15):
            self.monitor.start_operation(f"operation_{i}")
            self.monitor.end_operation(f"operation_{i}", success=True)
        
        self.assertEqual(len(self.monitor.metrics), 10)  # Should be limited to max_metrics


class TestOptimizedVideoProcessor(unittest.TestCase):
    """Test optimized video processing."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.processor = OptimizedVideoProcessor(max_workers=2)
        self.tmp_dir = Path(tempfile.mkdtemp())
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.tmp_dir)
    
    @patch('subprocess.run')
    def test_extract_frames_parallel(self, mock_run):
        """Test parallel frame extraction."""
        # Mock ffprobe result
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = json.dumps({
            "format": {"duration": "10.0"}
        })
        
        # Mock ffmpeg result
        def mock_ffmpeg(*args, **kwargs):
            # Create some dummy frame files
            for i in range(3):
                frame_file = self.tmp_dir / f"chunk_0" / f"frame_{i:06d}.png"
                frame_file.parent.mkdir(exist_ok=True)
                frame_file.write_text("dummy frame")
            return MagicMock(returncode=0)
        
        mock_run.side_effect = mock_ffmpeg
        
        video_path = Path("test_video.mp4")
        frame_paths = self.processor.extract_frames_parallel(
            video_path, self.tmp_dir, frame_interval=1.0, chunk_size=5
        )
        
        self.assertGreater(len(frame_paths), 0)
        mock_run.assert_called()


class TestOptimizedImageProcessor(unittest.TestCase):
    """Test optimized image processing."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.processor = OptimizedImageProcessor(batch_size=5)
        self.tmp_dir = Path(tempfile.mkdtemp())
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.tmp_dir)
    
    def test_process_images_batch(self):
        """Test batch image processing."""
        # Create dummy image files
        image_paths = []
        for i in range(3):
            img_path = self.tmp_dir / f"image_{i}.png"
            img_path.write_bytes(b"dummy image data")
            image_paths.append(img_path)
        
        results = self.processor.process_images_batch(
            image_paths, self.tmp_dir, operation="analyze"
        )
        
        self.assertEqual(len(results), 3)
        for result in results:
            self.assertIn("path", result)
            self.assertIn("success", result)
    
    @patch('PIL.Image.open')
    def test_analyze_image(self, mock_open):
        """Test image analysis."""
        # Mock PIL Image
        mock_img = MagicMock()
        mock_img.convert.return_value = mock_img
        mock_img.tobytes.return_value = b"dummy pixel data"
        mock_open.return_value.__enter__.return_value = mock_img
        
        # Mock ImageStat
        with patch('PIL.ImageStat.new') as mock_stat:
            mock_stat.return_value.mean = [128.0]
            mock_stat.return_value.stddev = [64.0]
            
            img_path = self.tmp_dir / "test.png"
            img_path.write_bytes(b"dummy")
            
            result = self.processor._analyze_image(img_path)
            
            self.assertIn("sharpness", result)
            self.assertIn("brightness", result)
            self.assertIn("contrast", result)
            self.assertTrue(result["success"])


class TestOptimizedPLYGenerator(unittest.TestCase):
    """Test optimized PLY generation."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.generator = OptimizedPLYGenerator()
        self.tmp_dir = Path(tempfile.mkdtemp())
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.tmp_dir)
    
    def test_generate_ply_streaming(self):
        """Test streaming PLY generation."""
        # Create mock COLMAP model files
        model_path = self.tmp_dir / "model"
        model_path.mkdir()
        
        # Create mock points3D.bin file
        points3d_file = model_path / "points3D.bin"
        with points3d_file.open('wb') as f:
            # Write header: 1 point
            f.write(b'\x01\x00\x00\x00\x00\x00\x00\x00')  # num_points3d = 1
            # Write point data
            f.write(b'\x01\x00\x00\x00')  # point_id = 1
            f.write(b'\x00\x00\x00\x00\x00\x00\xf0\x3f')  # x = 1.0
            f.write(b'\x00\x00\x00\x00\x00\x00\x00\x40')  # y = 2.0
            f.write(b'\x00\x00\x00\x00\x00\x00\x08\x40')  # z = 3.0
            f.write(b'\xff\x00\x00')  # rgb = (255, 0, 0)
            f.write(b'\x00\x00\x00\x00\x00\x00\x00\x00')  # error = 0.0
            f.write(b'\x00\x00\x00\x00\x00\x00\x00\x00')  # track_length = 0
        
        output_path = self.tmp_dir / "output.ply"
        
        result = self.generator.generate_ply_streaming(
            model_path, output_path, max_size_mb=10.0
        )
        
        self.assertTrue(result["success"])
        self.assertEqual(result["vertex_count"], 1)
        self.assertGreater(result["file_size_bytes"], 0)
        self.assertTrue(output_path.exists())


class TestPerformanceUtilities(unittest.TestCase):
    """Test performance utility functions."""
    
    def test_get_performance_recommendations(self):
        """Test getting performance recommendations."""
        recommendations = get_performance_recommendations()
        
        self.assertIsInstance(recommendations, list)
        # Should return some recommendations based on system state
        self.assertGreaterEqual(len(recommendations), 0)
    
    def test_optimize_system_performance(self):
        """Test system performance optimization."""
        optimizations = optimize_system_performance()
        
        self.assertIsInstance(optimizations, dict)
        self.assertIn("garbage_collection", optimizations)
    
    def test_get_global_monitor(self):
        """Test getting global monitor."""
        monitor = get_global_monitor()
        
        self.assertIsInstance(monitor, PerformanceMonitor)
    
    def test_log_performance_metrics(self):
        """Test logging performance metrics."""
        # This should not raise an exception
        log_performance_metrics("test_op", 1.0, 100.0, True)


class TestPerformanceIntegration(unittest.TestCase):
    """Test performance integration with other modules."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.tmp_dir = Path(tempfile.mkdtemp())
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.tmp_dir)
    
    @patch('project.video_ingest._check_ffmpeg_available')
    @patch('project.video_ingest._get_video_metadata')
    @patch('project.video_ingest.OptimizedVideoProcessor')
    def test_video_ingest_with_optimization(self, mock_processor, mock_metadata, mock_ffmpeg):
        """Test video ingest with performance optimization."""
        from project.video_ingest import ingest_video
        
        # Mock dependencies
        mock_ffmpeg.return_value = True
        mock_metadata.return_value = MagicMock(
            duration=10.0, fps=30.0, width=1920, height=1080,
            format="mp4", codec="h264"
        )
        
        # Mock optimized processor
        mock_processor.return_value.extract_frames_parallel.return_value = [
            self.tmp_dir / "frame_000001.png",
            self.tmp_dir / "frame_000002.png"
        ]
        
        # Create dummy video file
        video_path = self.tmp_dir / "test.mp4"
        video_path.write_bytes(b"dummy video")
        
        result = ingest_video(video_path, self.tmp_dir, use_optimization=True)
        
        self.assertTrue(result.success)
        self.assertEqual(result.frames_extracted, 2)
        mock_processor.assert_called_once()
    
    @patch('project.sharp_frames._check_pil_available')
    @patch('project.sharp_frames.OptimizedImageProcessor')
    def test_sharp_frames_with_optimization(self, mock_processor, mock_pil):
        """Test sharp frames processing with optimization."""
        from project.sharp_frames import process_sharp_frames
        
        # Mock dependencies
        mock_pil.return_value = True
        mock_processor.return_value.process_images_batch.return_value = [
            {"path": str(self.tmp_dir / "frame1.png"), "sharpness": 0.5, 
             "brightness": 128.0, "contrast": 64.0, "success": True},
            {"path": str(self.tmp_dir / "frame2.png"), "sharpness": 0.3,
             "brightness": 100.0, "contrast": 50.0, "success": True}
        ]
        
        # Create frame map
        frame_map_path = self.tmp_dir / "frame_map.json"
        frame_map_data = [
            {"path": str(self.tmp_dir / "frame1.png"), "timestamp": 0.0, "frame_number": 0},
            {"path": str(self.tmp_dir / "frame2.png"), "timestamp": 1.0, "frame_number": 1}
        ]
        frame_map_path.write_text(json.dumps(frame_map_data))
        
        result = process_sharp_frames(
            frame_map_path, self.tmp_dir, use_optimization=True
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.output_frames, 2)
        mock_processor.assert_called_once()


if __name__ == "__main__":
    unittest.main()
