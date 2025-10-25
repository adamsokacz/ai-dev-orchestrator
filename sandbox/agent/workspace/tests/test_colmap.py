"""Tests for COLMAP functionality."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.colmap import (  # noqa: E402
    ColmapResult,
    run_colmap_reconstruction,
    validate_colmap_installation,
    get_supported_qualities,
    _check_colmap_available,
    _run_colmap_automatic_reconstructor,
    _export_model_text,
    _export_model_binary,
    _count_images,
    _validate_image_directory,
)
from project.logging_util import read_logs  # noqa: E402


class TestColmap(TestCase):
    """Test cases for COLMAP functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_get_supported_qualities(self):
        """Test getting supported quality settings."""
        qualities = get_supported_qualities()
        self.assertIn("low", qualities)
        self.assertIn("medium", qualities)
        self.assertIn("high", qualities)
        self.assertIn("extreme", qualities)
        self.assertIsInstance(qualities, list)
    
    def test_check_colmap_available(self):
        """Test COLMAP availability check."""
        # This test depends on system having COLMAP
        # We'll mock it to test both cases
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            self.assertTrue(_check_colmap_available())
            
            mock_run.return_value.returncode = 1
            self.assertFalse(_check_colmap_available())
    
    def test_count_images_empty_directory(self):
        """Test counting images in empty directory."""
        empty_dir = self.tmp_dir / "empty"
        empty_dir.mkdir()
        
        count = _count_images(empty_dir)
        self.assertEqual(count, 0)
    
    def test_count_images_with_images(self):
        """Test counting images in directory with images."""
        image_dir = self.tmp_dir / "images"
        image_dir.mkdir()
        
        # Create test image files
        (image_dir / "image1.jpg").touch()
        (image_dir / "image2.png").touch()
        (image_dir / "image3.bmp").touch()
        (image_dir / "not_image.txt").touch()  # Should not be counted
        
        count = _count_images(image_dir)
        self.assertEqual(count, 3)
    
    def test_count_images_nonexistent_directory(self):
        """Test counting images in non-existent directory."""
        nonexistent_dir = self.tmp_dir / "nonexistent"
        
        count = _count_images(nonexistent_dir)
        self.assertEqual(count, 0)
    
    def test_validate_image_directory_nonexistent(self):
        """Test validation of non-existent directory."""
        nonexistent_dir = self.tmp_dir / "nonexistent"
        
        is_valid, message = _validate_image_directory(nonexistent_dir)
        self.assertFalse(is_valid)
        self.assertIn("does not exist", message)
    
    def test_validate_image_directory_not_directory(self):
        """Test validation of file instead of directory."""
        test_file = self.tmp_dir / "test.txt"
        test_file.touch()
        
        is_valid, message = _validate_image_directory(test_file)
        self.assertFalse(is_valid)
        self.assertIn("not a directory", message)
    
    def test_validate_image_directory_empty(self):
        """Test validation of empty directory."""
        empty_dir = self.tmp_dir / "empty"
        empty_dir.mkdir()
        
        is_valid, message = _validate_image_directory(empty_dir)
        self.assertFalse(is_valid)
        self.assertIn("No images found", message)
    
    def test_validate_image_directory_insufficient_images(self):
        """Test validation with insufficient images."""
        image_dir = self.tmp_dir / "images"
        image_dir.mkdir()
        (image_dir / "image1.jpg").touch()  # Only 1 image
        
        is_valid, message = _validate_image_directory(image_dir)
        self.assertFalse(is_valid)
        self.assertIn("At least 2 images", message)
    
    def test_validate_image_directory_valid(self):
        """Test validation of valid image directory."""
        image_dir = self.tmp_dir / "images"
        image_dir.mkdir()
        (image_dir / "image1.jpg").touch()
        (image_dir / "image2.png").touch()
        
        is_valid, message = _validate_image_directory(image_dir)
        self.assertTrue(is_valid)
        self.assertIn("Valid image directory", message)
    
    def test_run_colmap_automatic_reconstructor_success(self):
        """Test successful automatic reconstructor run."""
        workspace_path = self.tmp_dir / "workspace"
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "Success"
            mock_run.return_value.stderr = ""
            
            success, message, processing_time = _run_colmap_automatic_reconstructor(
                workspace_path, image_path, output_path, "medium"
            )
            
            self.assertTrue(success)
            self.assertIn("completed successfully", message)
            self.assertGreater(processing_time, 0)
    
    def test_run_colmap_automatic_reconstructor_failure(self):
        """Test failed automatic reconstructor run."""
        workspace_path = self.tmp_dir / "workspace"
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Error message"
            
            success, message, processing_time = _run_colmap_automatic_reconstructor(
                workspace_path, image_path, output_path, "medium"
            )
            
            self.assertFalse(success)
            self.assertIn("failed with return code 1", message)
            self.assertGreater(processing_time, 0)
    
    def test_export_model_text_success(self):
        """Test successful text model export."""
        workspace_path = self.tmp_dir / "workspace"
        output_path = self.tmp_dir / "output"
        
        # Create sparse directory structure
        (workspace_path / "sparse" / "0").mkdir(parents=True)
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            
            success, message = _export_model_text(workspace_path, output_path)
            
            self.assertTrue(success)
            self.assertIn("exported successfully", message)
    
    def test_export_model_text_failure(self):
        """Test failed text model export."""
        workspace_path = self.tmp_dir / "workspace"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Export error"
            
            success, message = _export_model_text(workspace_path, output_path)
            
            self.assertFalse(success)
            self.assertIn("failed with return code 1", message)
    
    def test_export_model_binary_success(self):
        """Test successful binary model export."""
        workspace_path = self.tmp_dir / "workspace"
        output_path = self.tmp_dir / "output"
        
        # Create sparse directory structure
        (workspace_path / "sparse" / "0").mkdir(parents=True)
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            
            success, message = _export_model_binary(workspace_path, output_path)
            
            self.assertTrue(success)
            self.assertIn("exported successfully", message)
    
    def test_export_model_binary_failure(self):
        """Test failed binary model export."""
        workspace_path = self.tmp_dir / "workspace"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Export error"
            
            success, message = _export_model_binary(workspace_path, output_path)
            
            self.assertFalse(success)
            self.assertIn("failed with return code 1", message)
    
    def test_validate_colmap_installation_not_available(self):
        """Test validation when COLMAP is not available."""
        with mock.patch('project.colmap._check_colmap_available', return_value=False):
            is_valid, message = validate_colmap_installation()
            self.assertFalse(is_valid)
            self.assertIn("not found", message)
    
    def test_validate_colmap_installation_available(self):
        """Test validation when COLMAP is available."""
        with mock.patch('project.colmap._check_colmap_available', return_value=True), \
             mock.patch('subprocess.run') as mock_run:
            
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "COLMAP 3.8"
            
            is_valid, message = validate_colmap_installation()
            self.assertTrue(is_valid)
            self.assertIn("COLMAP available", message)
    
    def test_run_colmap_reconstruction_no_colmap(self):
        """Test reconstruction without COLMAP available."""
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('project.colmap._check_colmap_available', return_value=False):
            result = run_colmap_reconstruction(image_path, output_path)
            
            self.assertFalse(result.success)
            self.assertIn("not available", result.message)
            self.assertEqual(result.input_images, 0)
    
    def test_run_colmap_reconstruction_invalid_images(self):
        """Test reconstruction with invalid image directory."""
        image_path = self.tmp_dir / "nonexistent"
        output_path = self.tmp_dir / "output"
        
        with mock.patch('project.colmap._check_colmap_available', return_value=True):
            result = run_colmap_reconstruction(image_path, output_path)
            
            self.assertFalse(result.success)
            self.assertIn("does not exist", result.message)
            self.assertEqual(result.input_images, 0)
    
    def test_run_colmap_reconstruction_success(self):
        """Test successful reconstruction."""
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        # Create test images
        image_path.mkdir()
        (image_path / "image1.jpg").touch()
        (image_path / "image2.png").touch()
        
        with mock.patch('project.colmap._check_colmap_available', return_value=True), \
             mock.patch('project.colmap._run_colmap_automatic_reconstructor') as mock_reconstructor, \
             mock.patch('project.colmap._export_model_text') as mock_text, \
             mock.patch('project.colmap._export_model_binary') as mock_binary:
            
            mock_reconstructor.return_value = (True, "Success", 10.5)
            mock_text.return_value = (True, "Text export success")
            mock_binary.return_value = (True, "Binary export success")
            
            result = run_colmap_reconstruction(image_path, output_path, "medium")
            
            self.assertTrue(result.success)
            self.assertEqual(result.input_images, 2)
            self.assertIn("completed successfully", result.message)
            self.assertEqual(result.processing_time, 10.5)
    
    def test_run_colmap_reconstruction_export_failure(self):
        """Test reconstruction with export failure."""
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        # Create test images
        image_path.mkdir()
        (image_path / "image1.jpg").touch()
        (image_path / "image2.png").touch()
        
        with mock.patch('project.colmap._check_colmap_available', return_value=True), \
             mock.patch('project.colmap._run_colmap_automatic_reconstructor') as mock_reconstructor, \
             mock.patch('project.colmap._export_model_text') as mock_text, \
             mock.patch('project.colmap._export_model_binary') as mock_binary:
            
            mock_reconstructor.return_value = (True, "Success", 10.5)
            mock_text.return_value = (False, "Text export failed")
            mock_binary.return_value = (True, "Binary export success")
            
            result = run_colmap_reconstruction(image_path, output_path, "medium")
            
            self.assertFalse(result.success)
            self.assertIn("export failed", result.message)
            self.assertEqual(result.input_images, 2)
    
    def test_run_colmap_reconstruction_logging(self):
        """Test that reconstruction operations are properly logged."""
        image_path = self.tmp_dir / "images"
        output_path = self.tmp_dir / "output"
        
        # Create test images
        image_path.mkdir()
        (image_path / "image1.jpg").touch()
        (image_path / "image2.png").touch()
        
        with mock.patch('project.colmap._check_colmap_available', return_value=True), \
             mock.patch('project.colmap._run_colmap_automatic_reconstructor') as mock_reconstructor, \
             mock.patch('project.colmap._export_model_text') as mock_text, \
             mock.patch('project.colmap._export_model_binary') as mock_binary:
            
            mock_reconstructor.return_value = (True, "Success", 10.5)
            mock_text.return_value = (True, "Text export success")
            mock_binary.return_value = (True, "Binary export success")
            
            run_colmap_reconstruction(image_path, output_path)
            
            # Check that logging occurred
            logs = read_logs()
            colmap_logs = [log for log in logs if log.get("event") == "colmap_reconstruction_completed"]
            self.assertTrue(len(colmap_logs) > 0)
    
    def test_colmap_result_creation(self):
        """Test ColmapResult dataclass creation."""
        result = ColmapResult(
            input_images=10,
            output_model_path=Path("workspace"),
            text_model_path=Path("model.txt"),
            binary_model_path=Path("model.bin"),
            success=True,
            message="Success",
            processing_time=15.5
        )
        
        self.assertEqual(result.input_images, 10)
        self.assertEqual(result.output_model_path, Path("workspace"))
        self.assertEqual(result.text_model_path, Path("model.txt"))
        self.assertEqual(result.binary_model_path, Path("model.bin"))
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Success")
        self.assertEqual(result.processing_time, 15.5)

