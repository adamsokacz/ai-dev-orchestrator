"""Tests for video ingest functionality."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.video_ingest import (  # noqa: E402
    VideoMetadata,
    FrameInfo,
    IngestResult,
    ingest_video,
    validate_video_file,
    get_supported_formats,
    _check_ffmpeg_available,
    _get_video_metadata,
    _extract_frames,
    _save_frame_map,
)
from project.logging_util import read_logs  # noqa: E402


class TestVideoIngest(TestCase):
    """Test cases for video ingest functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_get_supported_formats(self):
        """Test getting supported video formats."""
        formats = get_supported_formats()
        self.assertIn(".mp4", formats)
        self.assertIn(".mov", formats)
        self.assertIn(".mkv", formats)
        self.assertIsInstance(formats, set)
    
    def test_check_ffmpeg_available(self):
        """Test ffmpeg availability check."""
        # This test depends on system having ffmpeg
        # We'll mock it to test both cases
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            self.assertTrue(_check_ffmpeg_available())
            
            mock_run.return_value.returncode = 1
            self.assertFalse(_check_ffmpeg_available())
    
    def test_validate_video_file_nonexistent(self):
        """Test validation of non-existent video file."""
        video_path = self.tmp_dir / "nonexistent.mp4"
        is_valid, message = validate_video_file(video_path)
        self.assertFalse(is_valid)
        self.assertIn("does not exist", message)
    
    def test_validate_video_file_unsupported_format(self):
        """Test validation of unsupported format."""
        video_path = self.tmp_dir / "test.avi"
        video_path.touch()
        
        is_valid, message = validate_video_file(video_path)
        self.assertFalse(is_valid)
        self.assertIn("Unsupported format", message)
    
    def test_validate_video_file_valid(self):
        """Test validation of valid video file."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=True):
            is_valid, message = validate_video_file(video_path)
            self.assertTrue(is_valid)
            self.assertEqual(message, "Valid video file.")
    
    def test_get_video_metadata_success(self):
        """Test successful metadata extraction."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        
        mock_ffprobe_output = {
            "format": {
                "duration": "10.5",
                "format_name": "mp4"
            },
            "streams": [{
                "codec_type": "video",
                "r_frame_rate": "30/1",
                "width": 1920,
                "height": 1080,
                "codec_name": "h264"
            }]
        }
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = json.dumps(mock_ffprobe_output)
            
            metadata = _get_video_metadata(video_path)
            self.assertIsNotNone(metadata)
            self.assertEqual(metadata.duration, 10.5)
            self.assertEqual(metadata.fps, 30.0)
            self.assertEqual(metadata.width, 1920)
            self.assertEqual(metadata.height, 1080)
            self.assertEqual(metadata.format, "mp4")
            self.assertEqual(metadata.codec, "h264")
    
    def test_get_video_metadata_failure(self):
        """Test metadata extraction failure."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stdout = ""
            
            metadata = _get_video_metadata(video_path)
            self.assertIsNone(metadata)
    
    def test_extract_frames_success(self):
        """Test successful frame extraction."""
        video_path = self.tmp_dir / "test.mp4"
        output_dir = self.tmp_dir / "frames"
        
        # Create mock frame files
        frame_files = [
            output_dir / "frame_000001.png",
            output_dir / "frame_000002.png",
            output_dir / "frame_000003.png"
        ]
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = ""
            mock_run.return_value.stderr = ""
            
            # Mock glob to return our test files
            with mock.patch.object(Path, 'glob', return_value=frame_files):
                frames = _extract_frames(video_path, output_dir, 1.0)
                
                self.assertEqual(len(frames), 3)
                self.assertEqual(frames[0].frame_number, 0)
                self.assertEqual(frames[0].timestamp, 0.0)
                self.assertEqual(frames[1].frame_number, 1)
                self.assertEqual(frames[1].timestamp, 1.0)
    
    def test_extract_frames_failure(self):
        """Test frame extraction failure."""
        video_path = self.tmp_dir / "test.mp4"
        output_dir = self.tmp_dir / "frames"
        
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stderr = "Error message"
            
            frames = _extract_frames(video_path, output_dir, 1.0)
            self.assertEqual(len(frames), 0)
    
    def test_save_frame_map(self):
        """Test saving frame map to JSON."""
        frames = [
            FrameInfo(0, 0.0, Path("frame_000001.png")),
            FrameInfo(1, 1.0, Path("frame_000002.png"))
        ]
        
        output_path = self.tmp_dir / "frame_map.json"
        _save_frame_map(frames, output_path)
        
        self.assertTrue(output_path.exists())
        
        with output_path.open('r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["frame_number"], 0)
        self.assertEqual(data[0]["timestamp"], 0.0)
        self.assertEqual(data[1]["frame_number"], 1)
        self.assertEqual(data[1]["timestamp"], 1.0)
    
    def test_ingest_video_nonexistent_file(self):
        """Test video ingest with non-existent file."""
        video_path = self.tmp_dir / "nonexistent.mp4"
        output_dir = self.tmp_dir / "output"
        
        result = ingest_video(video_path, output_dir, use_optimization=False)
        
        self.assertFalse(result.success)
        self.assertIn("does not exist", result.message)
        self.assertEqual(result.frames_extracted, 0)
    
    def test_ingest_video_unsupported_format(self):
        """Test video ingest with unsupported format."""
        video_path = self.tmp_dir / "test.avi"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        result = ingest_video(video_path, output_dir, use_optimization=False)
        
        self.assertFalse(result.success)
        self.assertIn("Unsupported format", result.message)
        self.assertEqual(result.frames_extracted, 0)
    
    def test_ingest_video_no_ffmpeg(self):
        """Test video ingest without ffmpeg."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=False):
            result = ingest_video(video_path, output_dir, use_optimization=False)
            
            self.assertFalse(result.success)
            self.assertIn("ffmpeg not available", result.message)
            self.assertEqual(result.frames_extracted, 0)
    
    def test_ingest_video_success(self):
        """Test successful video ingest."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        mock_metadata = VideoMetadata(
            path=video_path,
            duration=10.0,
            fps=30.0,
            width=1920,
            height=1080,
            format="mp4",
            codec="h264"
        )
        
        mock_frames = [
            FrameInfo(0, 0.0, output_dir / "frame_000001.png"),
            FrameInfo(1, 1.0, output_dir / "frame_000002.png")
        ]
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=True), \
             mock.patch('project.video_ingest._get_video_metadata', return_value=mock_metadata), \
             mock.patch('project.video_ingest._extract_frames', return_value=mock_frames):
            
            result = ingest_video(video_path, output_dir, 1.0, use_optimization=False)
            
            self.assertTrue(result.success)
            self.assertEqual(result.frames_extracted, 2)
            self.assertEqual(result.metadata.duration, 10.0)
            self.assertEqual(result.metadata.fps, 30.0)
            self.assertIn("Successfully extracted 2 frames", result.message)
    
    def test_ingest_video_metadata_failure(self):
        """Test video ingest with metadata extraction failure."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=True), \
             mock.patch('project.video_ingest._get_video_metadata', return_value=None):
            
            result = ingest_video(video_path, output_dir, use_optimization=False)
            
            self.assertFalse(result.success)
            self.assertIn("Failed to extract video metadata", result.message)
            self.assertEqual(result.frames_extracted, 0)
    
    def test_ingest_video_no_frames_extracted(self):
        """Test video ingest with no frames extracted."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        mock_metadata = VideoMetadata(
            path=video_path,
            duration=10.0,
            fps=30.0,
            width=1920,
            height=1080,
            format="mp4",
            codec="h264"
        )
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=True), \
             mock.patch('project.video_ingest._get_video_metadata', return_value=mock_metadata), \
             mock.patch('project.video_ingest._extract_frames', return_value=[]):
            
            result = ingest_video(video_path, output_dir, use_optimization=False)
            
            self.assertFalse(result.success)
            self.assertIn("No frames extracted", result.message)
            self.assertEqual(result.frames_extracted, 0)
    
    def test_ingest_video_logging(self):
        """Test that video ingest operations are properly logged."""
        video_path = self.tmp_dir / "test.mp4"
        video_path.touch()
        output_dir = self.tmp_dir / "output"
        
        mock_metadata = VideoMetadata(
            path=video_path,
            duration=10.0,
            fps=30.0,
            width=1920,
            height=1080,
            format="mp4",
            codec="h264"
        )
        
        mock_frames = [FrameInfo(0, 0.0, output_dir / "frame_000001.png")]
        
        with mock.patch('project.video_ingest._check_ffmpeg_available', return_value=True), \
             mock.patch('project.video_ingest._get_video_metadata', return_value=mock_metadata), \
             mock.patch('project.video_ingest._extract_frames', return_value=mock_frames):
            
            ingest_video(video_path, output_dir, use_optimization=False)
            
            # Check that logging occurred
            logs = read_logs()
            ingest_logs = [log for log in logs if log.get("event") == "video_ingest_completed"]
            self.assertTrue(len(ingest_logs) > 0)
    
    def test_frame_info_creation(self):
        """Test FrameInfo dataclass creation."""
        frame = FrameInfo(
            frame_number=5,
            timestamp=5.0,
            path=Path("test_frame.png")
        )
        
        self.assertEqual(frame.frame_number, 5)
        self.assertEqual(frame.timestamp, 5.0)
        self.assertEqual(frame.path, Path("test_frame.png"))
    
    def test_video_metadata_creation(self):
        """Test VideoMetadata dataclass creation."""
        metadata = VideoMetadata(
            path=Path("test.mp4"),
            duration=15.5,
            fps=24.0,
            width=1280,
            height=720,
            format="mp4",
            codec="h264"
        )
        
        self.assertEqual(metadata.path, Path("test.mp4"))
        self.assertEqual(metadata.duration, 15.5)
        self.assertEqual(metadata.fps, 24.0)
        self.assertEqual(metadata.width, 1280)
        self.assertEqual(metadata.height, 720)
        self.assertEqual(metadata.format, "mp4")
        self.assertEqual(metadata.codec, "h264")
    
    def test_ingest_result_creation(self):
        """Test IngestResult dataclass creation."""
        result = IngestResult(
            video_path=Path("test.mp4"),
            frames_extracted=10,
            frame_map_path=Path("frame_map.json"),
            metadata=VideoMetadata(Path("test.mp4"), 10.0, 30.0, 1920, 1080, "mp4", "h264"),
            success=True,
            message="Success"
        )
        
        self.assertEqual(result.video_path, Path("test.mp4"))
        self.assertEqual(result.frames_extracted, 10)
        self.assertEqual(result.frame_map_path, Path("frame_map.json"))
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Success")

