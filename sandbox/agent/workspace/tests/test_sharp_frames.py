"""Tests for sharp frames functionality."""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.sharp_frames import (  # noqa: E402
    FrameAnalysis,
    SharpFramesResult,
    process_sharp_frames,
    validate_frame_map,
    _check_pil_available,
    _calculate_image_hash,
    _calculate_sharpness,
    _calculate_brightness,
    _calculate_contrast,
    _analyze_frame,
    _remove_duplicates,
    _select_keyframes,
    _save_keyframes,
    _create_sidecar,
)
from project.logging_util import read_logs  # noqa: E402


class TestSharpFrames(TestCase):
    """Test cases for sharp frames functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_check_pil_available(self):
        """Test PIL availability check."""
        # This test depends on system having PIL/Pillow
        # We'll test the function exists and returns a boolean
        result = _check_pil_available()
        self.assertIsInstance(result, bool)
    
    def test_calculate_image_hash(self):
        """Test image hash calculation."""
        # Create a dummy image file
        test_image = self.tmp_dir / "test.png"
        test_image.touch()
        
        hash_value = _calculate_image_hash(test_image)
        self.assertIsInstance(hash_value, str)
        self.assertTrue(len(hash_value) > 0)
    
    def test_calculate_sharpness(self):
        """Test sharpness calculation."""
        test_image = self.tmp_dir / "test.png"
        test_image.touch()
        
        sharpness = _calculate_sharpness(test_image)
        self.assertIsInstance(sharpness, float)
        self.assertGreaterEqual(sharpness, 0.0)
    
    def test_calculate_brightness(self):
        """Test brightness calculation."""
        test_image = self.tmp_dir / "test.png"
        test_image.touch()
        
        brightness = _calculate_brightness(test_image)
        self.assertIsInstance(brightness, float)
        self.assertGreaterEqual(brightness, 0.0)
        self.assertLessEqual(brightness, 255.0)
    
    def test_calculate_contrast(self):
        """Test contrast calculation."""
        test_image = self.tmp_dir / "test.png"
        test_image.touch()
        
        contrast = _calculate_contrast(test_image)
        self.assertIsInstance(contrast, float)
        self.assertGreaterEqual(contrast, 0.0)
    
    def test_analyze_frame(self):
        """Test frame analysis."""
        test_image = self.tmp_dir / "test.png"
        test_image.touch()
        
        analysis = _analyze_frame(test_image, 1.5, 10)
        
        self.assertIsInstance(analysis, FrameAnalysis)
        self.assertEqual(analysis.path, test_image)
        self.assertEqual(analysis.timestamp, 1.5)
        self.assertEqual(analysis.frame_number, 10)
        self.assertIsInstance(analysis.sharpness, float)
        self.assertIsInstance(analysis.brightness, float)
        self.assertIsInstance(analysis.contrast, float)
        self.assertIsInstance(analysis.hash_value, str)
    
    def test_remove_duplicates_empty_list(self):
        """Test duplicate removal with empty list."""
        result = _remove_duplicates([])
        self.assertEqual(len(result), 0)
    
    def test_remove_duplicates_no_duplicates(self):
        """Test duplicate removal with no duplicates."""
        frames = [
            FrameAnalysis(Path("frame1.png"), 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(Path("frame2.png"), 2.0, 1, 0.9, 130.0, 65.0, "hash2"),
            FrameAnalysis(Path("frame3.png"), 3.0, 2, 0.7, 126.0, 63.0, "hash3")
        ]
        
        result = _remove_duplicates(frames)
        self.assertEqual(len(result), 3)
    
    def test_remove_duplicates_with_duplicates(self):
        """Test duplicate removal with duplicates."""
        frames = [
            FrameAnalysis(Path("frame1.png"), 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(Path("frame2.png"), 2.0, 1, 0.9, 130.0, 65.0, "hash1"),  # Duplicate hash
            FrameAnalysis(Path("frame3.png"), 3.0, 2, 0.7, 126.0, 63.0, "hash2")
        ]
        
        result = _remove_duplicates(frames, threshold=0.01)
        # Should keep the sharpest version of duplicates
        self.assertEqual(len(result), 2)
        # The sharpest frame (0.9) should be kept
        sharpness_values = [f.sharpness for f in result]
        self.assertIn(0.9, sharpness_values)
    
    def test_select_keyframes_empty_list(self):
        """Test keyframe selection with empty list."""
        result = _select_keyframes([])
        self.assertEqual(len(result), 0)
    
    def test_select_keyframes_no_limit(self):
        """Test keyframe selection without limit."""
        frames = [
            FrameAnalysis(Path("frame1.png"), 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(Path("frame2.png"), 2.0, 1, 0.9, 130.0, 65.0, "hash2"),
            FrameAnalysis(Path("frame3.png"), 3.0, 2, 0.7, 126.0, 63.0, "hash3")
        ]
        
        result = _select_keyframes(frames)
        self.assertEqual(len(result), 3)
        # Should be sorted by sharpness (highest first)
        self.assertEqual(result[0].sharpness, 0.9)
        self.assertEqual(result[1].sharpness, 0.8)
        self.assertEqual(result[2].sharpness, 0.7)
    
    def test_select_keyframes_with_limit(self):
        """Test keyframe selection with limit."""
        frames = [
            FrameAnalysis(Path("frame1.png"), 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(Path("frame2.png"), 2.0, 1, 0.9, 130.0, 65.0, "hash2"),
            FrameAnalysis(Path("frame3.png"), 3.0, 2, 0.7, 126.0, 63.0, "hash3")
        ]
        
        result = _select_keyframes(frames, max_frames=2)
        self.assertEqual(len(result), 2)
        # Should keep the 2 sharpest frames
        self.assertEqual(result[0].sharpness, 0.9)
        self.assertEqual(result[1].sharpness, 0.8)
    
    def test_save_keyframes(self):
        """Test saving keyframes."""
        # Create test frames
        frame1 = self.tmp_dir / "frame1.png"
        frame2 = self.tmp_dir / "frame2.png"
        frame1.touch()
        frame2.touch()
        
        frames = [
            FrameAnalysis(frame1, 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(frame2, 2.0, 1, 0.9, 130.0, 65.0, "hash2")
        ]
        
        output_dir = self.tmp_dir / "output"
        result_path = _save_keyframes(frames, output_dir)
        
        self.assertTrue(result_path.exists())
        self.assertTrue((result_path / "keyframe_000000.png").exists())
        self.assertTrue((result_path / "keyframe_000001.png").exists())
    
    def test_create_sidecar(self):
        """Test creating sidecar file."""
        frames = [
            FrameAnalysis(Path("frame1.png"), 1.0, 0, 0.8, 128.0, 64.0, "hash1"),
            FrameAnalysis(Path("frame2.png"), 2.0, 1, 0.9, 130.0, 65.0, "hash2")
        ]
        
        sidecar_path = self.tmp_dir / "sidecar.json"
        _create_sidecar(frames, sidecar_path)
        
        self.assertTrue(sidecar_path.exists())
        
        with sidecar_path.open('r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.assertIn("keyframes", data)
        self.assertIn("metadata", data)
        self.assertEqual(len(data["keyframes"]), 2)
        self.assertEqual(data["keyframes"][0]["timestamp"], 1.0)
        self.assertEqual(data["keyframes"][1]["timestamp"], 2.0)
    
    def test_validate_frame_map_nonexistent(self):
        """Test validation of non-existent frame map."""
        frame_map_path = self.tmp_dir / "nonexistent.json"
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertFalse(is_valid)
        self.assertIn("does not exist", message)
    
    def test_validate_frame_map_invalid_json(self):
        """Test validation of invalid JSON."""
        frame_map_path = self.tmp_dir / "invalid.json"
        frame_map_path.write_text("invalid json")
        
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertFalse(is_valid)
        self.assertIn("Failed to read frame map", message)
    
    def test_validate_frame_map_empty_list(self):
        """Test validation of empty frame map."""
        frame_map_path = self.tmp_dir / "empty.json"
        frame_map_path.write_text("[]")
        
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertFalse(is_valid)
        self.assertIn("empty", message)
    
    def test_validate_frame_map_invalid_structure(self):
        """Test validation of invalid structure."""
        frame_map_path = self.tmp_dir / "invalid.json"
        frame_map_path.write_text('{"not": "a list"}')
        
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertFalse(is_valid)
        self.assertIn("must be a list", message)
    
    def test_validate_frame_map_missing_fields(self):
        """Test validation with missing required fields."""
        frame_map_path = self.tmp_dir / "missing.json"
        frame_map_path.write_text('[{"path": "frame1.png"}]')  # Missing timestamp and frame_number
        
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertFalse(is_valid)
        self.assertIn("missing required field", message)
    
    def test_validate_frame_map_valid(self):
        """Test validation of valid frame map."""
        frame_map_path = self.tmp_dir / "valid.json"
        frame_data = [
            {
                "path": "frame1.png",
                "timestamp": 1.0,
                "frame_number": 0
            },
            {
                "path": "frame2.png",
                "timestamp": 2.0,
                "frame_number": 1
            }
        ]
        frame_map_path.write_text(json.dumps(frame_data))
        
        is_valid, message = validate_frame_map(frame_map_path)
        self.assertTrue(is_valid)
        self.assertEqual(message, "Valid frame map file.")
    
    def test_process_sharp_frames_no_pil(self):
        """Test processing without PIL available."""
        frame_map_path = self.tmp_dir / "frames.json"
        frame_map_path.write_text('[]')
        
        with mock.patch('project.sharp_frames._check_pil_available', return_value=False):
            result = process_sharp_frames(frame_map_path, self.tmp_dir / "output")
            
            self.assertFalse(result.success)
            self.assertIn("PIL/Pillow not available", result.message)
    
    def test_process_sharp_frames_nonexistent_map(self):
        """Test processing with non-existent frame map."""
        frame_map_path = self.tmp_dir / "nonexistent.json"
        
        result = process_sharp_frames(frame_map_path, self.tmp_dir / "output")
        
        self.assertFalse(result.success)
        self.assertIn("does not exist", result.message)
    
    def test_process_sharp_frames_success(self):
        """Test successful processing."""
        # Create frame map
        frame_map_path = self.tmp_dir / "frames.json"
        frame_data = [
            {
                "path": str(self.tmp_dir / "frame1.png"),
                "timestamp": 1.0,
                "frame_number": 0
            },
            {
                "path": str(self.tmp_dir / "frame2.png"),
                "timestamp": 2.0,
                "frame_number": 1
            }
        ]
        frame_map_path.write_text(json.dumps(frame_data))
        
        # Create dummy frame files
        (self.tmp_dir / "frame1.png").touch()
        (self.tmp_dir / "frame2.png").touch()
        
        with mock.patch('project.sharp_frames._check_pil_available', return_value=True):
            result = process_sharp_frames(frame_map_path, self.tmp_dir / "output")
            
            self.assertTrue(result.success)
            self.assertEqual(result.input_frames, 2)
            self.assertGreaterEqual(result.output_frames, 0)
            self.assertTrue(result.keyframes_path.exists())
            self.assertTrue(result.sidecar_path.exists())
    
    def test_process_sharp_frames_logging(self):
        """Test that processing operations are properly logged."""
        frame_map_path = self.tmp_dir / "frames.json"
        frame_data = [
            {
                "path": str(self.tmp_dir / "frame1.png"),
                "timestamp": 1.0,
                "frame_number": 0
            }
        ]
        frame_map_path.write_text(json.dumps(frame_data))
        (self.tmp_dir / "frame1.png").touch()
        
        with mock.patch('project.sharp_frames._check_pil_available', return_value=True):
            process_sharp_frames(frame_map_path, self.tmp_dir / "output")
            
            # Check that logging occurred
            logs = read_logs()
            sharp_logs = [log for log in logs if log.get("event") == "sharp_frames_completed"]
            self.assertTrue(len(sharp_logs) > 0)
    
    def test_frame_analysis_creation(self):
        """Test FrameAnalysis dataclass creation."""
        analysis = FrameAnalysis(
            path=Path("test.png"),
            timestamp=1.5,
            frame_number=10,
            sharpness=0.8,
            brightness=128.0,
            contrast=64.0,
            hash_value="hash123"
        )
        
        self.assertEqual(analysis.path, Path("test.png"))
        self.assertEqual(analysis.timestamp, 1.5)
        self.assertEqual(analysis.frame_number, 10)
        self.assertEqual(analysis.sharpness, 0.8)
        self.assertEqual(analysis.brightness, 128.0)
        self.assertEqual(analysis.contrast, 64.0)
        self.assertEqual(analysis.hash_value, "hash123")
    
    def test_sharp_frames_result_creation(self):
        """Test SharpFramesResult dataclass creation."""
        result = SharpFramesResult(
            input_frames=100,
            output_frames=50,
            duplicates_removed=50,
            keyframes_path=Path("keyframes"),
            sidecar_path=Path("sidecar.json"),
            success=True,
            message="Success"
        )
        
        self.assertEqual(result.input_frames, 100)
        self.assertEqual(result.output_frames, 50)
        self.assertEqual(result.duplicates_removed, 50)
        self.assertEqual(result.keyframes_path, Path("keyframes"))
        self.assertEqual(result.sidecar_path, Path("sidecar.json"))
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Success")

